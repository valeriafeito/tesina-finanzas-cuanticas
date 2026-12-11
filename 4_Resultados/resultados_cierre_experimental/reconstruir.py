from pathlib import Path
from zipfile import ZipFile
from collections import Counter
from hashlib import sha256
import io
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = Path(__file__).resolve().parent
ZIP = RAIZ / "tesina_tesoro_ibm/resultado_dc6emo6q4uuc73abg6i0-20261130T033042Z-1-001.zip"
ENTRADA = RAIZ / "entrada_ibm_quantum_tesoro.zip"
CONTROL_AER = RAIZ / "resultados_experimento_cuantico/20261124_154308_87644c0b/control_vector_estado.csv"

with ZipFile(ZIP) as archivo:
    assert archivo.testzip() is None
    prefijo = "resultado_dc6emo6q4uuc73abg6i0/"
    ejecucion = json.loads(archivo.read(prefijo + "ejecucion.json"))
    crudos = json.loads(archivo.read(prefijo + "mediciones_crudas.json"))
    estados_guardados = pd.read_csv(archivo.open(prefijo + "estados.csv"), dtype={"bits": str})
    comparacion = pd.read_csv(archivo.open(prefijo + "comparacion.csv"))
assert ejecucion["job_id"] == "dc6emo6q4uuc73abg6i0"
assert ejecucion["qpu"]["backend"] == "ibm_kingston"
huella = sha256(ENTRADA.read_bytes()).hexdigest()
assert huella == ejecucion["sha256_paquete"]
with ZipFile(ENTRADA) as archivo:
    manifiesto = json.loads(archivo.read("manifiesto.json"))
    vectores = archivo.read("vectores_cinco_qubits.npz")
assert sha256(vectores).hexdigest() == manifiesto["sha256"]["vectores_cinco_qubits.npz"]
with np.load(io.BytesIO(vectores), allow_pickle=False) as datos:
    estados, p, mascaras = datos["estados"], datos["probabilidades"], datos["mascaras"]
    umbrales = datos["umbrales_T"]
    assert datos["modelo"].item() == "M1" and datos["objetivo"].item() == "2025-12"

n = ejecucion["shots"]
histograma = Counter(crudos["bitstrings"])
assert n == 1000 == sum(histograma.values()) and histograma == crudos["conteos"]
assert set(histograma) <= set(estados) and estados.tolist() == estados_guardados.bits.tolist()
conteos = np.array([histograma[b] for b in estados])
np.testing.assert_array_equal(conteos, estados_guardados.conteos)
fisico = comparacion.loc[comparacion.entorno.eq("IBM Quantum físico")].set_index("umbral_T").loc[umbrales]
np.testing.assert_allclose(conteos @ mascaras / n, fisico.estimada, atol=1e-12, rtol=0)
np.testing.assert_allclose(p @ mascaras, fisico.p_exacta, atol=1e-12, rtol=0)
# Wilson marginal para un trabajo físico.
def wilson(f):
    z = norm.ppf(.975)
    den = 1 + z*z/n
    centro = (f + z*z/(2*n))/den
    radio = z*np.sqrt(f*(1-f)/n + z*z/(4*n*n))/den
    return np.maximum(0, centro-radio), np.minimum(1, centro+radio)

np.testing.assert_allclose(wilson(fisico.estimada), [fisico.ic_inf, fisico.ic_sup], atol=1e-12, rtol=0)
aer = pd.read_csv(CONTROL_AER, dtype={"estado_q4_q0": str})
assert aer.estado_q4_q0.tolist() == estados.tolist()
np.testing.assert_allclose(aer.probabilidad, p, atol=1e-12, rtol=0)
ruido = aer.p_ruido_lectura_y_compuertas.to_numpy()
grupo = mascaras.sum(axis=1)
etiquetas = ["T ≤ 0", "0 < T ≤ 50", "50 < T ≤ 100", "T > 100"]
tabla = pd.DataFrame({
    "indice": range(32), "bits": estados, "inferior_T": aer.inferior_T, "superior_T": aer.superior_T,
    "banda": [etiquetas[i] for i in grupo], "conteos_hardware": conteos,
    "p_hardware": conteos/n, "p_exacta": p, "p_aer_ruido_teorica": ruido,
})
tabla["hardware_menos_exacta_pp"] = 100*(tabla.p_hardware-tabla.p_exacta)
bandas = tabla.groupby("banda", sort=False, as_index=False)[
    ["conteos_hardware", "p_hardware", "p_exacta", "p_aer_ruido_teorica", "hardware_menos_exacta_pp"]
].sum()
bandas["wilson_inf"], bandas["wilson_sup"] = wilson(bandas.p_hardware)
for entorno, columna in [("NumPy","p_numpy_media"), ("Aer ideal","p_aer_ideal_media"),
                          ("Aer con ruido","p_aer_ruido_media")]:
    acumuladas = comparacion[comparacion.entorno.eq(entorno)].set_index("umbral_T").loc[umbrales,"estimada"]
    bandas[columna] = -np.diff(np.r_[1, acumuladas, 0])
assert bandas.conteos_hardware.sum() == n
np.testing.assert_allclose(bandas.select_dtypes("number").filter(regex="^p_").sum(), 1, atol=1e-12, rtol=0)
tabla.to_csv(SALIDA/"estados.csv", index=False)
bandas.to_csv(SALIDA/"bandas.csv", index=False)
comparacion.to_csv(SALIDA/"umbrales.csv", index=False)
control = {"job_id": ejecucion["job_id"], "shots": n, "estados_observados": len(histograma),
           "variacion_total_32": float(.5*abs(tabla.p_hardware-tabla.p_exacta).sum()),
           "variacion_total_4": float(.5*abs(bandas.p_hardware-bandas.p_exacta).sum()),
           "espera_segundos": ejecucion["espera_segundos"], "qpu_segundos": ejecucion["qpu_segundos"],
           "sha256_zip_resultados": sha256(ZIP.read_bytes()).hexdigest(), "sha256_zip_entrada": huella}
(SALIDA/"control.json").write_text(json.dumps(control,indent=2)+"\n",encoding="utf-8")
fig, ax = plt.subplots(2, 1, figsize=(11, 7), layout="constrained")
series = [("p_exacta", "M1 exacta"), ("p_aer_ruido_teorica", "Aer con ruido, referencia del canal"),
          ("p_hardware", "IBM Kingston, 1.000 shots")]
for col, nombre in series:
    ax[0].plot(tabla.indice, tabla[col]*100, marker=".", label=nombre)
for j, (col, nombre) in enumerate(series):
    ax[1].bar(np.arange(4)+(j-1)*.24, bandas[col]*100, width=.24, label=nombre)
for i in np.flatnonzero(np.diff(grupo)):
    ax[0].axvline(i+.5,color="0.8",linewidth=1)
ax[0].set(xlabel="Índice de categoría", ylabel="Masa (%)", title="Distribución sobre 32 estados")
ax[0].legend()
ax[1].set(xticks=range(4),xticklabels=etiquetas,ylabel="Masa (%)",title="Distribución sobre cuatro bandas fiscales")
fig.savefig(SALIDA/"distribucion.png",dpi=160)
print(bandas.to_string(index=False))
print(tabla.loc[tabla.hardware_menos_exacta_pp.abs().nlargest(5).index,
                ["indice","bits","hardware_menos_exacta_pp"]].to_string(index=False))
