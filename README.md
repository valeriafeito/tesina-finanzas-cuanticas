# tesina-finanzas-cuanticas
Tesina de curso de posgrado: inferencia bayesiana cuántica para anticipar tensiones financieras del Tesoro Nacional (Argentina, 2019–2026). Notebooks, insumos y datos originales.


RESPALDO COMPUTACIONAL DE LA TESINA

## **"Inferencia bayesiana cuántica para anticipar tensiones financieras del Tesoro Nacional"**

## Autora: Valeria Feito

Contenido (ver Anexo B de la tesina):

**1_Notebooks**
- ETL_Recaudacion.ipynb, ETL_Base_Caja.ipynb: Etapa II (ETL)
- 01_Integracion_Mensual.ipynb, 02_Auditoria_Temporal.ipynb: Etapa III
- 03_Modelo_Bayesiano_Tesoro.ipynb, 04_Monte_Carlo_Tesoro.ipynb: Etapa V
- 05_Experimento_Cuantico_Tesoro.ipynb: Etapa VI (simulación)
- 06_IBM_Quantum_Hardware_Tesoro.ipynb: Etapa VI (IBM Kingston, Google Colab)
- 07_Evaluacion_Fiscal_Tesoro_2026.ipynb: evaluación ene–oct 2026 (Google Colab)

**2_Insumos_Colab**
- entrada_ibm_quantum_tesoro.zip: se sube al ejecutar el notebook 06
- 07_Insumos_Colab_2026.zip: se sube al ejecutar el notebook 07

**3_Datos_originales**
   Excel oficiales descargados (Base caja y Recaudación 2019-2025 y 2026, enero 2026).

**4_Resultados**
   Corridas citadas en la tesina:
   - resultados_modelo_bayesiano/20261124_144210_5fd16610 (idéntica por SHA-256 a 20261124_140809_d2b16c6e)
   - resultados_monte_carlo/20261124_151226_7521a75f
   - resultados_experimento_cuantico/20261124_154308_87644c0b
   - tesina_tesoro_ibm (trabajo dc6emo6q4uuc73abg6i0, ibm_kingston, 30/11/2026)
   - resultados_cierre_experimental (umbrales, bandas, control)
   - resultados_evaluacion_fiscal_2026/20261203_194548_979e69a0
   - ETL, integración, auditoría de fuentes y serie institucional v2

Para volver a ejecutar en Visual Studio Code: copiar en una misma carpeta los
notebooks de 1_Notebooks junto con el contenido de 3_Datos_originales y 4_Resultados,
porque los notebooks leen las rutas relativas a esa carpeta (por ejemplo,
"Base caja 19-25/" o "serie_tesoro_2019_2025/v2/").

Las salidas visibles del notebook 07 corresponden a una ejecución en Colab
(20261206_214811_60d01c8f) con las mismas cifras que la corrida archivada
20261203_194548_979e69a0.

Los archivos no contienen credenciales: la clave de IBM Quantum se lee de los
secretos de Google Colab y no está incluida.
