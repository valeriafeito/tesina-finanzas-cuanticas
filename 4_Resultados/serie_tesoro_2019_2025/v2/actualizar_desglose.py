"""Publica el desglose institucional vigente a partir de los Excel y el AIF de octubre."""

from pathlib import Path
import re
import runpy

import numpy as np
import pandas as pd


VERSION = Path(__file__).resolve().parent
RAIZ = VERSION.parents[1]
URL = "https://www.economia.gob.ar/onp/documentos/resultado/caja/c2019/oct19.pdf"


def main():
    nombres = ("base_caja_tesoro_desagregado.csv", "control_cobertura_institucional.csv",
               "cobertura_conceptos_tesoro.csv")
    if any((VERSION / nombre).exists() for nombre in nombres):
        raise FileExistsError("Los productos de la versión 2 ya existen")
    reglas = runpy.run_path(str(VERSION.parent / "consolidar.py"))
    periodos = reglas["PERIODOS"]
    normalizar = reglas["normalizar"]
    legacy = pd.read_csv(RAIZ / "resultados_base_caja/base_caja_tesoro_desagregado.csv")
    tabla = pd.read_csv(VERSION / "fuentes/octubre_2019_aif.csv")
    if tabla.renglon_tabla.tolist() != list(range(1, 75)) or tabla.isna().any().any():
        raise ValueError("El primer cuadro AIF debe contener 74 renglones completos")
    componentes = tabla.columns[2:].tolist()
    if len(componentes) != 8 or set(componentes) != set(legacy.componente):
        raise ValueError("La apertura institucional difiere del esquema histórico")
    # Las columnas están publicadas a un decimal y pueden tener redondeos independientes.
    diferencia_admin = tabla[componentes[:5]].sum(axis=1) - tabla.total_administracion_nacional
    diferencia_spn = tabla.total_administracion_nacional + tabla.pami_fondos_fiduciarios_y_otros - tabla.total_sector_publico
    incidencias = diferencia_spn.abs().gt(0.150001)
    if diferencia_admin.abs().max() > 0.300001 or tabla.loc[incidencias, "renglon_tabla"].tolist() != [41]:
        raise ValueError("Los totales de octubre presentan diferencias adicionales")
    secciones = tabla.rotulo.str.extract(r"^([IVX]+\))\s*", expand=False)
    conceptos = tabla.rotulo.map(lambda texto: re.sub(r"^(?:[IVX]+\)\s*|[.-]+\s+)", "", texto).strip())
    octubre = tabla.assign(codigo_seccion=secciones, concepto=conceptos,
                           diferencia_total_spn_pdf=diferencia_spn.round(6),
                           incidencia_total_spn_pdf=incidencias).melt(
        id_vars=["renglon_tabla", "rotulo", "codigo_seccion", "concepto",
                 "diferencia_total_spn_pdf", "incidencia_total_spn_pdf"],
        value_vars=componentes, var_name="componente", value_name="importe_millones",
    )
    octubre = octubre.rename(columns={"renglon_tabla": "renglon_tabla_pdf", "rotulo": "rotulo_pdf"})
    octubre = octubre.assign(periodo="2019-10", ejercicio=2019, mes=10, tipo_fuente="PDF",
                              archivo_fuente="oct19.pdf", url_fuente=URL)
    combinado = pd.concat([legacy.assign(tipo_fuente="Excel", archivo_fuente=legacy.archivo_origen),
                           octubre], ignore_index=True)
    combinado = combinado.sort_values(["periodo", "fila_origen", "renglon_tabla_pdf", "componente"])
    for c in ("fila_origen", "nivel_indentacion", "renglon_tabla_pdf"):
        combinado[c] = combinado[c].astype("Int64")
    control = combinado.groupby("periodo").agg(
        filas=("importe_millones", "size"), componentes=("componente", "nunique"),
        tipo_fuente=("tipo_fuente", "first"), archivo_fuente=("archivo_fuente", "first"),
    ).reset_index()
    control["incidencias_totales_pdf"] = pd.Series(pd.NA, index=control.index, dtype="Int64")
    control.loc[control.tipo_fuente.eq("PDF"), "incidencias_totales_pdf"] = int(incidencias.sum())
    if control.periodo.tolist() != periodos or not control.componentes.eq(8).all() or len(octubre) != 592:
        raise ValueError("La base vigente debe cubrir los 84 meses y los ocho componentes")
    tesoro = combinado[combinado.componente.eq("tesoro_nacional")].copy()
    tesoro["concepto_normalizado"] = tesoro.concepto.map(normalizar)
    octubre_tesoro = tesoro[tesoro.periodo.eq("2019-10")].copy()
    octubre_tesoro["indicador"] = octubre_tesoro.concepto_normalizado.map(reglas["CONCEPTOS"])
    referencia = pd.read_csv(VERSION / "fuentes/octubre_2019_transcripcion.csv").set_index("indicador").valor_millones
    importes = octubre_tesoro.dropna(subset=["indicador"]).set_index("indicador").importe_millones
    if not importes.index.is_unique or not np.array_equal(importes.reindex(referencia.index), referencia):
        raise ValueError("Las seis variables de octubre no coinciden con la serie vigente")
    filas = []
    for etiqueta, grupo in tesoro.groupby("concepto_normalizado"):
        conteos = grupo.groupby("periodo").size()
        duplicados = conteos[conteos.gt(1)].index.tolist()
        faltantes = sorted(set(periodos).difference(conteos.index))
        filas.append({"concepto_normalizado": etiqueta, "meses_presentes": len(conteos),
                      "meses_univocos": int(conteos.eq(1).sum()),
                      "meses_faltantes": " | ".join(faltantes),
                      "meses_con_multiples_filas": " | ".join(duplicados),
                      "cobertura_homogenea_observada": not faltantes and not duplicados})
    cobertura = pd.DataFrame(filas).sort_values(["meses_univocos", "concepto_normalizado"], ascending=[False, True])
    for nombre, datos in zip(nombres, (combinado, control, cobertura)):
        with (VERSION / nombre).open("x", encoding="utf-8-sig", newline="") as archivo:
            datos.to_csv(archivo, index=False)
    print(len(combinado), len(control), len(octubre), cobertura.cobertura_homogenea_observada.sum())
    print(diferencia_admin.abs().max(), diferencia_spn.abs().max())


if __name__ == "__main__":
    main()
