"""Contrasta las salidas vigentes con los Excel sin ejecutar los ETL."""

import argparse
from datetime import date
from functools import cache
from hashlib import sha256
from math import isclose, isfinite
from pathlib import Path
import re
import unicodedata

import pandas as pd
from openpyxl.utils import get_column_letter


RAIZ = Path(__file__).resolve().parent.parent
PERIODOS = pd.period_range("2019-01", "2025-12", freq="M").astype(str).tolist()
INDICADORES = {
    "recaudacion": "total recursos tributarios",
    "ingresos_spn": "ingresos totales",
    "gastos_primarios": "gastos primarios",
    "resultado_primario": "resultado primario",
    "intereses_netos": "intereses netos",
    "resultado_financiero": "resultado financiero",
}
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
PORTAL = "https://www.argentina.gob.ar/"


def normalizar(valor):
    sin_acentos = unicodedata.normalize("NFKD", str(valor).casefold())
    return " ".join("".join(c for c in sin_acentos if not unicodedata.combining(c)).split())


@cache
def leer_hoja(ruta, hoja):
    return pd.read_excel(ruta, sheet_name=hoja, header=None, dtype=object)


@cache
def huella(ruta):
    return sha256(ruta.read_bytes()).hexdigest()


def coordenada(fila, columna):
    return f"{get_column_letter(columna + 1)}{fila + 1}"


def fecha_excel(valor):
    if pd.notna(valor) and isinstance(valor, date):
        return valor.strftime("%Y-%m")
    return None


def ubicar_caja(tabla, periodo, informe, hoja):
    encabezados = [
        (fila, columna, valor)
        for fila, linea in tabla.head(12).iterrows()
        for columna, valor in enumerate(linea)
        if fecha_excel(valor) == periodo
    ]
    if len(encabezados) != 1:
        raise ValueError(f"{len(encabezados)} fechas Excel inequívocas para {periodo}")
    fila, columna, valor = encabezados[0]
    if not any(fecha_excel(v) == informe for v in tabla.iloc[fila]):
        raise ValueError("La fila de fechas no contiene el período del informe")
    if fila and "acumulad" in normalizar(tabla.iat[fila - 1, columna]):
        raise ValueError("La fecha figura bajo un encabezado de acumulado")
    formato = "Caja | Mensualización" if "mensualiz" in normalizar(hoja) else (
        "Caja | IMIG" if "imig" in normalizar(hoja) else "Caja | Detalle o comparativo"
    )
    return fila, columna, valor, formato


def ubicar_recaudacion(tabla, periodo):
    mes = int(periodo[-2:])
    filas = [
        fila for fila, valor in tabla.iloc[:35, 0].items()
        if normalizar(valor) == "concepto"
    ]
    if not filas:
        candidatos = [
            fila for fila in range(min(len(tabla), 20))
            if tuple(map(normalizar, tabla.iloc[fila, 2:14])) == MESES
        ]
        if len(candidatos) != 1 or not any(
            normalizar(v).startswith(f"recursos tributarios ano {periodo[:4]}")
            for v in tabla.iloc[:8, 1]
        ):
            raise ValueError("No se comprobó el año o la secuencia mensual del cuadro anual")
        fila, columna = candidatos[0], mes + 1
        return fila, columna, tabla.iat[fila, columna], "Recaudación | Cuadro anual por mes"
    if len(filas) != 1:
        raise ValueError("Encabezado Concepto ambiguo")
    fila = filas[0]
    valor = tabla.iat[fila, 1]
    encabezado = normalizar(valor)
    patron = rf"{MESES[mes - 1]}[a-z]*[. ]*['’/-]?\s*(?:{periodo[:4]}|{periodo[2:4]})"
    if not re.fullmatch(patron, encabezado):
        raise ValueError(f"Encabezado {valor!r} distinto de {periodo}")
    return fila, 1, valor, "Recaudación | Cuadro mensual"


def comprobar_valor(registro, ruta, fila_dato, etiqueta):
    tabla = leer_hoja(ruta, registro["hoja"])
    periodo = registro["periodo_referencia"]
    if registro["indicador"] == "recaudacion":
        fila, columna, encabezado, formato = ubicar_recaudacion(tabla, periodo)
        if formato.endswith("Cuadro anual por mes"):
            if any(pd.notna(v) for v in tabla.iloc[fila_dato, columna + 1:14]):
                raise ValueError("El cuadro anual contiene meses posteriores al período asignado al informe")
            registro["version_informe"] = "cuadro anual con datos hasta el mes de referencia"
    else:
        fila, columna, encabezado, formato = ubicar_caja(
            tabla, periodo, registro["periodo_informe"], registro["hoja"]
        )
    dato = tabla.iat[fila_dato, columna]
    registro.update(
        celda_dato=coordenada(fila_dato, columna),
        celda_encabezado=coordenada(fila, columna),
        encabezado_mensual=str(encabezado).strip(),
        grupo_encabezado=str(tabla.iat[fila - 1, columna]).strip()
        if fila and pd.notna(tabla.iat[fila - 1, columna]) else "",
        formato=formato,
        valor_excel=dato,
    )
    celdas_unidad = [
        (coordenada(i, j), str(v).strip())
        for i, linea in tabla.head(min(fila_dato, 12)).iterrows()
        for j, v in enumerate(linea)
        if re.search(r"millones\s+de\s+(?:pesos|\$)", normalizar(v))
    ]
    if not celdas_unidad:
        raise ValueError("No se localizó una leyenda explícita en millones de pesos")
    registro["celda_unidad"], registro["leyenda_unidad_excel"] = celdas_unidad[0]
    etiquetas_fila = {normalizar(v) for v in tabla.iloc[fila_dato, :columna]}
    if etiqueta not in etiquetas_fila or fila_dato <= fila:
        raise ValueError("El concepto no coincide con la fila de origen")
    numero = float(dato)
    if not isfinite(numero) or not isclose(numero, registro["valor_registrado"], rel_tol=0, abs_tol=0.00000051):
        raise ValueError("El importe Excel difiere del registrado")
    registro["diferencia_excel_millones"] = numero - registro["valor_registrado"]


def cargar_evidencias():
    return pd.read_csv(Path(__file__).with_name("evidencia_publicacion.csv"), dtype=str).set_index(
        ["indicador", "periodo_informe"], verify_integrity=True
    )


def registrar_publicacion(registro, evidencias):
    clave = (registro["indicador"], registro["periodo_informe"])
    evidencia = evidencias.loc[clave] if clave in evidencias.index else None
    if evidencia is not None and registro["estado_validacion"] == "validado":
        if evidencia.get("sha256_adjunto") == registro["sha256_excel"]:
            registro["fecha_publicacion_verificada"] = evidencia["fecha"]
            registro["fecha_publicacion_excel_verificada"] = evidencia["fecha"]
            registro["alcance_fecha"] = "comunicado fechado con adjunto idéntico al Excel local"
        elif registro["periodo_referencia"] == registro["periodo_informe"] and pd.notna(evidencia["valor_redondeado"]):
            if abs(float(evidencia["valor_redondeado"]) - registro["valor_registrado"]) <= 0.51:
                registro["fecha_publicacion_verificada"] = evidencia["fecha"]
                registro["alcance_fecha"] = "importe redondeado del indicador en comunicado; Excel exacto sin verificar"
        if registro["fecha_publicacion_verificada"] != "desconocida":
            registro["evidencia_fecha"] = evidencia["url"]
    corte = pd.Period(registro["periodo_referencia"], freq="M").end_time.date().isoformat()
    fecha = registro["fecha_publicacion_verificada"]
    registro["fecha_corte"] = corte
    if registro["periodo_informe"] > registro["periodo_referencia"] or (fecha != "desconocida" and fecha > corte):
        registro["estado_al_corte"] = "posterior_al_corte"
    else:
        registro["estado_al_corte"] = "fecha_desconocida" if fecha == "desconocida" else "disponible_al_corte"


def construir_matriz():
    integrada = pd.read_csv(RAIZ / "resultados_integracion/base_mensual_integrada.csv")
    if integrada.periodo.tolist() != PERIODOS:
        raise ValueError("La base integrada difiere de la cobertura esperada")
    control = pd.read_csv(RAIZ / "resultados_base_caja/control_archivos.csv").set_index(
        "archivo", verify_integrity=True
    )
    tributaria = pd.read_csv(RAIZ / "resultados_recaudacion/recaudacion_historica.csv")
    totales = tributaria.loc[tributaria.concepto_normalizado.eq("total recursos tributarios")].set_index(
        "periodo", verify_integrity=True
    )
    evidencias = cargar_evidencias()
    registros = []
    for fila in integrada.to_dict("records"):
        periodo = fila["periodo"]
        for indicador, etiqueta in INDICADORES.items():
            archivo, hoja, fila_excel = (fila[f"{indicador}_{campo}"] for campo in ("archivo", "hoja", "fila"))
            es_recaudacion = indicador == "recaudacion"
            if es_recaudacion:
                ruta = RAIZ / "Recaudación 19-25" / archivo
                etiqueta = normalizar(totales.at[periodo, "concepto_original"])
                informe = periodo
            else:
                ruta = RAIZ / control.at[archivo, "ruta"]
                informe = control.at[archivo, "mes_publicacion"]
            registro = {
                "periodo_referencia": periodo, "indicador": indicador,
                "valor_registrado": fila[f"{indicador}_millones_corrientes"],
                "unidad_monetaria": "millones de pesos argentinos corrientes",
                "archivo_excel": archivo, "ruta_excel": ruta.relative_to(RAIZ).as_posix(), "hoja": hoja,
                "fila_excel": fila_excel, "periodo_informe": informe,
                "version_informe": "versión local del propio mes" if informe == periodo else "dato mensual republicado",
                "numero_revision_oficial": "desconocido", "sha256_excel": huella(ruta),
                "fecha_publicacion_verificada": "desconocida", "evidencia_fecha": "",
                "fecha_publicacion_excel_verificada": "desconocida",
                "alcance_fecha": "sin evidencia vinculada al indicador y versión",
                "estado_validacion": "validado", "detalle_validacion": "",
            }
            try:
                comprobar_valor(registro, ruta, fila_excel - 1, etiqueta)
            except (ValueError, IndexError, TypeError) as error:
                registro["estado_validacion"] = "requiere_revision"
                registro["detalle_validacion"] = str(error)
            registrar_publicacion(registro, evidencias)
            registros.append(registro)
    matriz = pd.DataFrame(registros)
    if len(matriz) != 504 or matriz.duplicated(["periodo_referencia", "indicador"]).any():
        raise ValueError("Se esperaban 504 registros con clave única")
    return matriz


def cobertura_tesoro():
    esquema = pd.read_csv(RAIZ / "resultados_base_caja/base_caja_tesoro_desagregado.csv")
    tesoro = esquema.loc[esquema.componente.eq("tesoro_nacional")].copy()
    periodos_esquema = set(tesoro.periodo)
    tesoro["concepto_normalizado"] = tesoro.concepto.map(normalizar)
    filas = []
    for etiqueta, grupo in tesoro.groupby("concepto_normalizado"):
        conteos = grupo.groupby("periodo").size()
        duplicados = conteos[conteos.gt(1)].index.tolist()
        faltantes = sorted(set(PERIODOS) - set(conteos.index))
        filas.append({
            "concepto_normalizado": etiqueta,
            "etiquetas_originales": " | ".join(sorted(set(grupo.concepto))),
            "meses_presentes": len(conteos),
            "meses_univocos": int(conteos.eq(1).sum()),
            "meses_faltantes": " | ".join(faltantes),
            "meses_con_multiples_filas": " | ".join(duplicados),
            "cobertura_homogenea_observada": set(conteos.index) == periodos_esquema and not duplicados,
        })
    return pd.DataFrame(filas).sort_values(["meses_univocos", "concepto_normalizado"], ascending=[False, True])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=Path(__file__).resolve().parent)
    salida = parser.parse_args().salida
    nombres = ("matriz_validacion.csv", "fechas_publicacion_desconocidas.csv", "cobertura_conceptos_tesoro.csv")
    if any((salida / nombre).exists() for nombre in nombres):
        raise FileExistsError("Elegí un directorio de salida nuevo para conservar las auditorías existentes")
    matriz = construir_matriz()
    sin_fecha = matriz.loc[
        matriz.fecha_publicacion_excel_verificada.eq("desconocida"),
        ["periodo_referencia", "indicador", "periodo_informe", "archivo_excel", "version_informe",
         "fecha_publicacion_verificada", "fecha_publicacion_excel_verificada", "alcance_fecha", "evidencia_fecha"],
    ]
    tesoro = cobertura_tesoro()
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, tabla in zip(nombres, (matriz, sin_fecha, tesoro)):
        with (salida / nombre).open("x", encoding="utf-8-sig", newline="") as archivo:
            tabla.to_csv(archivo, index=False)
    print(matriz.groupby(["formato", "estado_validacion"], dropna=False).size().to_string())
    print(matriz.loc[matriz.estado_validacion.ne("validado"),
                     ["periodo_referencia", "indicador", "archivo_excel", "detalle_validacion"]].to_string(index=False))


if __name__ == "__main__":
    main()
