"""Consolida el componente institucional del Tesoro con insumos locales."""

import argparse
from functools import cache
from hashlib import sha256
from math import isclose, isfinite
from pathlib import Path
import unicodedata

import pandas as pd
from openpyxl.utils import get_column_letter


RAIZ = Path(__file__).resolve().parent.parent
PERIODOS = pd.period_range("2019-01", "2025-12", freq="M").astype(str).tolist()
UNIDAD = "millones de pesos corrientes"
TOLERANCIA = 0.000002
CONCEPTOS = {
    "ingresos despues de figurat.": "ingresos",
    "gastos primarios despues de figurat.": "gastos_primarios",
    "gastos despues de figurat.": "gastos_totales_control",
    "intereses (2)": "intereses_netos",
    "intereses netos (2)": "intereses_netos",
    "resultado primario (xi-xii)": "resultado_primario",
    "superavit primario (xi-xii)": "resultado_primario",
    "resultado financiero (xi-xiii)": "resultado_financiero",
}


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto).casefold())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


@cache
def abrir_aif(ruta, hoja):
    tabla = pd.read_excel(ruta, sheet_name=hoja, header=None, dtype=object)
    encabezados = [
        (i, j) for i, fila in tabla.head(16).iterrows()
        for j, valor in enumerate(fila)
        if normalizar(valor) in {"tesoro", "tesoro nacional"}
    ]
    if len(encabezados) != 1:
        raise ValueError(f"Encabezado institucional ambiguo en {ruta.name}, {hoja}")
    fila, columna = encabezados[0]
    cabeza = normalizar(tabla.iat[fila, columna])
    if cabeza == "tesoro" and normalizar(tabla.iat[fila + 1, columna]) != "nacional":
        raise ValueError(f"Encabezado institucional incompleto en {ruta.name}, {hoja}")
    if not any(UNIDAD.removesuffix(" corrientes") in normalizar(v) for v in tabla.head(10).to_numpy().flat):
        raise ValueError(f"No se encontró la unidad monetaria en {ruta.name}, {hoja}")
    return tabla, fila, columna, sha256(ruta.read_bytes()).hexdigest()


def comprobar_origen(renglones, control):
    auditoria = []
    for dato in renglones.itertuples(index=False):
        referencia = control.loc[dato.archivo_origen]
        if referencia.mes_publicacion != dato.periodo:
            raise ValueError(f"El mes de la fila no es el del informe {dato.archivo_origen}")
        ruta = RAIZ / referencia.ruta
        tabla, fila, columna, huella = abrir_aif(ruta, dato.hoja_origen)
        valor = tabla.iat[dato.fila_origen - 1, columna]
        if not isfinite(float(valor)) or not isclose(float(valor), dato.importe_millones, rel_tol=0, abs_tol=TOLERANCIA / 2):
            raise ValueError(f"Importe Excel distinto: {dato.archivo_origen}, fila {dato.fila_origen}")
        rotulo = str(tabla.iat[dato.fila_origen - 1, columna - 1]).strip()
        if not rotulo.endswith(dato.concepto):
            raise ValueError(f"Rótulo Excel distinto: {dato.archivo_origen}, fila {dato.fila_origen}")
        letra = get_column_letter(columna + 1)
        auditoria.append({
            "periodo": dato.periodo, "indicador": dato.indicador,
            "concepto_exportado": dato.concepto, "concepto_excel": rotulo,
            "valor": dato.importe_millones, "valor_excel": valor, "unidad": UNIDAD,
            "archivo_excel": dato.archivo_origen, "hoja": dato.hoja_origen,
            "celda_dato": f"{letra}{dato.fila_origen}",
            "celda_encabezado_tesoro": f"{letra}{fila + 1}",
            "columnas_con_datos_en_hoja": tabla.shape[1],
            "periodo_informe": referencia.mes_publicacion, "sha256_excel": huella,
        })
    return pd.DataFrame(auditoria)


def construir_serie(origen, control):
    filas = origen.loc[origen.componente.eq("tesoro_nacional")].copy()
    filas["indicador"] = filas.concepto.map(normalizar).map(CONCEPTOS)
    filas = filas.dropna(subset=["indicador"])
    datos = filas.pivot(index="periodo", columns="indicador", values="importe_millones")
    if datos.isna().any().any() or len(datos.columns) != len(set(CONCEPTOS.values())):
        raise ValueError("Hay rótulos seleccionados sin un importe único en un mes extraído")
    detalle = comprobar_origen(filas, control)
    datos = datos.reindex(PERIODOS)
    datos.index.name = "periodo"
    datos["estado_cobertura"] = datos.ingresos.notna().map({True: "completo", False: "sin_fuente_institucional_local"})
    datos["unidad"] = UNIDAD
    assert (datos.ingresos.dropna() > 0).all()
    for tipo in ("primario", "financiero"):
        saldo = datos[f"resultado_{tipo}"]
        datos[f"deficit_{tipo}"] = saldo.lt(0).astype("Int64").where(saldo.notna())
        datos[f"desequilibrio_{tipo}_pct_ingresos"] = -100 * saldo / datos.ingresos
    datos["residuo_primario_millones"] = datos.ingresos - datos.gastos_primarios - datos.resultado_primario
    datos["residuo_financiero_millones"] = datos.ingresos - datos.gastos_totales_control - datos.resultado_financiero
    datos["residuo_intereses_millones"] = datos.resultado_primario - datos.intereses_netos - datos.resultado_financiero
    residuos = datos.filter(like="residuo_")
    datos["conciliacion_aprobada"] = residuos.abs().le(TOLERANCIA).all(axis=1).astype("boolean").where(datos.ingresos.notna())
    if not datos.conciliacion_aprobada.dropna().all():
        raise ValueError("Se detectaron diferencias de conciliación")
    return datos, detalle


def ediciones_acreditadas(datos, detalle):
    evidencia = pd.read_csv(RAIZ / "auditoria_fuentes/evidencia_publicacion.csv")
    evidencia = evidencia.loc[evidencia.sha256_adjunto.notna(), ["periodo_informe", "fecha", "url", "sha256_adjunto"]].drop_duplicates()
    ediciones = detalle[["periodo", "periodo_informe", "archivo_excel", "sha256_excel"]].drop_duplicates()
    x = ediciones.merge(evidencia, left_on=["periodo_informe", "sha256_excel"],
                        right_on=["periodo_informe", "sha256_adjunto"], validate="one_to_one")
    x = x.drop(columns="sha256_adjunto").rename(columns={"fecha": "fecha_publicacion_acreditada", "url": "fuente_fecha"})
    x["primer_corte_mensual_acreditado"] = pd.to_datetime(x.fecha_publicacion_acreditada).dt.to_period("M").astype(str)
    x["corte_dentro_de_2019_2025"] = x.primer_corte_mensual_acreditado.le(PERIODOS[-1])
    columnas = [*sorted(set(CONCEPTOS.values())), "deficit_primario", "deficit_financiero",
                "desequilibrio_primario_pct_ingresos", "desequilibrio_financiero_pct_ingresos"]
    return x.join(datos[columnas], on="periodo").sort_values("periodo")


def estadisticas(datos):
    filas = []
    for etiqueta, grupo in [("2019-2025", datos), *datos.groupby(datos.index.str[:4])]:
        for tipo in ("primario", "financiero"):
            saldos = grupo[f"resultado_{tipo}"].dropna()
            medidas = grupo[f"desequilibrio_{tipo}_pct_ingresos"].dropna()
            faltantes = len(grupo) - len(saldos)
            deficit = saldos.lt(0).sum()
            filas.append({
                "tramo": etiqueta, "resultado": tipo, "meses_observados": len(saldos),
                "meses_faltantes": faltantes, "meses_deficit": deficit,
                "meses_saldo_cero": saldos.eq(0).sum(), "meses_superavit": saldos.gt(0).sum(),
                "frecuencia_deficit_pct": 100 * deficit / len(saldos),
                "desequilibrio_media_pct": medidas.mean(), "desequilibrio_q25_pct": medidas.quantile(0.25),
                "desequilibrio_mediana_pct": medidas.median(), "desequilibrio_q75_pct": medidas.quantile(0.75),
                "desequilibrio_min_pct": medidas.min(), "desequilibrio_max_pct": medidas.max(),
            })
    return pd.DataFrame(filas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=Path(__file__).resolve().parent)
    salida = parser.parse_args().salida
    nombres = ("tesoro_retrospectivo.csv", "trazabilidad_celdas.csv",
               "tesoro_publicacion_acreditada.csv", "estadisticas_deficit.csv")
    if any((salida / nombre).exists() for nombre in nombres):
        raise FileExistsError("Usá una carpeta de salida nueva")
    carpeta = RAIZ / "resultados_base_caja"
    origen = pd.read_csv(carpeta / "base_caja_tesoro_desagregado.csv")
    control = pd.read_csv(carpeta / "control_archivos.csv").set_index("archivo")
    if not control.index.is_unique:
        raise ValueError("El control de archivos tiene claves duplicadas")
    datos, detalle = construir_serie(origen, control)
    verificados = ediciones_acreditadas(datos, detalle)
    resumen = estadisticas(datos)
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, tabla in zip(nombres, (datos.reset_index(), detalle, verificados, resumen)):
        with (salida / nombre).open("x", encoding="utf-8-sig", newline="") as archivo:
            tabla.to_csv(archivo, index=False)


if __name__ == "__main__":
    main()
