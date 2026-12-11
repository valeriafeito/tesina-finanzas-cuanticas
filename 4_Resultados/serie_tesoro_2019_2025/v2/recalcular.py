"""Reconstruye la serie institucional con la transcripción verificada del AIF."""

import argparse
from pathlib import Path
import runpy

import pandas as pd


VERSION = Path(__file__).resolve().parent
ANTERIOR = VERSION.parent
OCTUBRE = "2019-10"
URL_AIF = "https://www.economia.gob.ar/onp/documentos/resultado/caja/c2019/oct19.pdf"
CAMPOS = ["ingresos", "gastos_primarios", "gastos_totales_control",
          "intereses_netos", "resultado_primario", "resultado_financiero"]


def resumir(datos, estadisticas):
    resumen = estadisticas(datos)
    resumen["frecuencia_superavit_pct"] = 100 * resumen.meses_superavit / resumen.meses_observados
    grupos = {"2019-2025": datos, **dict(iter(datos.groupby(datos.index.str[:4])))}
    for i, fila in resumen.iterrows():
        medida = grupos[fila.tramo][f"desequilibrio_{fila.resultado}_pct_ingresos"].dropna()
        resumen.loc[i, "mediana_meses_deficit_pct_ingresos"] = medida[medida.gt(0)].median()
        resumen.loc[i, "mes_min_pct_ingresos"] = medida.idxmin()
        resumen.loc[i, "mes_max_pct_ingresos"] = medida.idxmax()
    return resumen


def tabla_conjunta(datos):
    grupos = {"2019-2025": datos, **dict(iter(datos.groupby(datos.index.str[:4])))}
    filas = []
    for tramo, grupo in grupos.items():
        observado = grupo.dropna(subset=["resultado_primario", "resultado_financiero"])
        primario = observado.deficit_primario.eq(1)
        financiero = observado.deficit_financiero.eq(1)
        brecha = observado.resultado_primario - observado.resultado_financiero
        relativa = 100 * brecha / observado.ingresos
        filas.append({
            "tramo": tramo, "meses_observados": len(observado),
            "deficit_ambos": (primario & financiero).sum(),
            "deficit_solo_financiero": (~primario & financiero).sum(),
            "deficit_solo_primario": (primario & ~financiero).sum(),
            "sin_deficit_en_ambos": (~primario & ~financiero).sum(),
            "brecha_mediana_millones": brecha.median(),
            "brecha_min_millones": brecha.min(), "brecha_max_millones": brecha.max(),
            "brecha_media_pct_ingresos": relativa.mean(),
            "brecha_mediana_pct_ingresos": relativa.median(),
            "brecha_q25_pct_ingresos": relativa.quantile(0.25),
            "brecha_q75_pct_ingresos": relativa.quantile(0.75),
            "brecha_min_pct_ingresos": relativa.min(), "brecha_max_pct_ingresos": relativa.max(),
        })
    return pd.DataFrame(filas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=VERSION)
    salida = parser.parse_args().salida
    nombres = ("tesoro_retrospectivo.csv", "trazabilidad_fuentes.csv", "estadisticas_deficit.csv",
               "comparacion_v1_v2.csv", "comparacion_saldos.csv", "tesoro_publicacion_acreditada.csv")
    if any((salida / nombre).exists() for nombre in nombres):
        raise FileExistsError("Elegí una carpeta nueva para evitar sobrescribir una edición")
    reglas = runpy.run_path(str(ANTERIOR / "consolidar.py"))
    vieja = pd.read_csv(ANTERIOR / "tesoro_retrospectivo.csv", index_col="periodo")
    if vieja.index.tolist() != reglas["PERIODOS"] or vieja.index[vieja.ingresos.isna()].tolist() != [OCTUBRE]:
        raise ValueError("La edición anterior difiere de la cobertura esperada")
    transcripcion = pd.read_csv(VERSION / "fuentes/octubre_2019_transcripcion.csv").set_index("indicador")
    if not transcripcion.index.is_unique or set(transcripcion.index) != set(CAMPOS):
        raise ValueError("Transcripción incompleta o ambigua")
    actual = vieja.copy()
    actual.loc[OCTUBRE, CAMPOS] = transcripcion.valor_millones.reindex(CAMPOS).to_numpy()
    actual.loc[OCTUBRE, "estado_cobertura"] = "completo"
    if not actual.ingresos.gt(0).all() or actual[CAMPOS].isna().any().any():
        raise ValueError("Faltan importes o hay denominadores inválidos")
    for tipo in ("primario", "financiero"):
        saldo = actual[f"resultado_{tipo}"]
        actual[f"deficit_{tipo}"] = saldo.lt(0).astype("Int64")
        actual[f"desequilibrio_{tipo}_pct_ingresos"] = -100 * saldo / actual.ingresos
    actual["residuo_primario_millones"] = actual.ingresos - actual.gastos_primarios - actual.resultado_primario
    actual["residuo_financiero_millones"] = actual.ingresos - actual.gastos_totales_control - actual.resultado_financiero
    actual["residuo_intereses_millones"] = actual.resultado_primario - actual.intereses_netos - actual.resultado_financiero
    actual["conciliacion_aprobada"] = actual.filter(like="residuo_").abs().le(reglas["TOLERANCIA"]).all(axis=1)
    if not actual.conciliacion_aprobada.all():
        raise ValueError("Fallaron las identidades fiscales")
    pd.testing.assert_frame_equal(actual[CAMPOS].drop(OCTUBRE), vieja[CAMPOS].drop(OCTUBRE), check_exact=True)

    anterior = resumir(vieja, reglas["estadisticas"])
    resumen = resumir(actual, reglas["estadisticas"])
    llaves = ["tramo", "resultado"]
    comparar = anterior.merge(resumen, on=llaves, suffixes=("_v1", "_v2"), validate="one_to_one")
    for nombre in ["meses_observados", "meses_deficit", "frecuencia_deficit_pct", "desequilibrio_mediana_pct"]:
        comparar[f"delta_{nombre}"] = comparar[f"{nombre}_v2"] - comparar[f"{nombre}_v1"]

    traza = pd.read_csv(ANTERIOR / "trazabilidad_celdas.csv").assign(tipo_fuente="Excel")
    traza = traza.rename(columns={"archivo_excel": "archivo_fuente", "valor_excel": "valor_fuente",
                                 "concepto_excel": "concepto_fuente",
                                 "sha256_excel": "sha256_fuente"})
    octubre = transcripcion.reset_index().rename(columns={"renglon_aif": "concepto_exportado", "valor_millones": "valor"})
    octubre = octubre.assign(
        periodo=OCTUBRE, periodo_informe=OCTUBRE, tipo_fuente="PDF",
        valor_fuente=octubre.valor, concepto_fuente=octubre.concepto_exportado,
        unidad=reglas["UNIDAD"], archivo_fuente="oct19.pdf",
        url_fuente=URL_AIF, tabla_columna="Primer cuadro AIF, columna Tesoro Nacional",
        fecha_publicacion_acreditada="desconocida",
    )
    traza = pd.concat([traza, octubre], ignore_index=True).sort_values(["periodo", "indicador"])
    if len(traza) != 504 or traza.duplicated(["periodo", "indicador"]).any():
        raise ValueError("La trazabilidad no tiene seis renglones únicos por mes")
    acreditada = pd.read_csv(ANTERIOR / "tesoro_publicacion_acreditada.csv")
    if OCTUBRE in acreditada.periodo.values:
        raise ValueError("Octubre de 2019 no tiene fecha de disponibilidad comprobada")
    salidas = (actual.reset_index(), traza, resumen, comparar, tabla_conjunta(actual), acreditada)
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, datos in zip(nombres, salidas):
        with (salida / nombre).open("x", encoding="utf-8-sig", newline="") as archivo:
            datos.to_csv(archivo, index=False)


if __name__ == "__main__":
    main()
