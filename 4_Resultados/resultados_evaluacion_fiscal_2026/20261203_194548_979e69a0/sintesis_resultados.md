# Evaluación fiscal del Tesoro Nacional en 2026

## 3.8.1 Evaluación fuera de la muestra

Se reservó enero–octubre de 2026 para evaluar modelos con especificaciones fijadas en el historial 2019–2025. La presión fiscal primaria se midió como el negativo del resultado primario institucional dividido por los ingresos después de figurativas, por cien. Los eventos se definieron como T > 0, T > 50 y T > 100. El indicador aproxima presión fiscal primaria en relación con los ingresos y carece de información sobre la disponibilidad efectiva de la Cuenta Única del Tesoro.

El esquema congelado reconstruyó las posteriores de M0, M1 y M2 una sola vez con datos hasta diciembre de 2025. La evaluación secuencial reestimó con ventanas expansivas anteriores a cada objetivo. M1 y M2 conservaron el predictor a tres meses y el indicador de diciembre. La publicación de diciembre de 2025 fue posterior al corte de enero de 2026. Los objetivos que cumplieron el corte de diciembre y la acreditación del predictor fueron 2026-02, 2026-03, 2026-04, 2026-05, 2026-07, 2026-08, 2026-09, 2026-10. El contraste principal sigue siendo retrospectivo porque falta acreditar integralmente las ediciones del archivo de entrenamiento. La actualización secuencial también usa datos consolidados. Véanse `disponibilidad_temporal.csv` y `pronosticos_antes_de_puntuar.csv`.

## 4.6 Resultados de 2026

Se validaron 10 observaciones. Los déficits primarios se registraron en 2026-04, 2026-06. La presión fiscal osciló entre -44,850 % y 32,155 %. Se registraron 0 eventos con T > 50 y 0 con T > 100. Fuente: `tesoro_2026_validado.csv` y `descripcion_regimen.csv`.

| Período | Meses | Déficits | Media de T | Mediana de T | Desvío de T |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2019–2025 | 84 | 64 | 39,542 | 35,097 | 56,902 |
| 2019–2025, mismos meses | 70 | 52 | 34,598 | 29,579 | 54,662 |
| 2020, mismos meses | 10 | 10 | 123,018 | 109,923 | 72,578 |
| 2024, mismos meses | 10 | 3 | -12,756 | -15,325 | 21,081 |
| 2025, mismos meses | 10 | 3 | -14,532 | -14,215 | 15,755 |
| 2026 | 10 | 2 | -13,608 | -15,228 | 20,940 |

T se expresa en porcentaje de los ingresos institucionales. Fuente de todas las cifras de la tabla: `descripcion_regimen.csv`.

Sobre los 8 objetivos comunes que cumplieron el corte de diciembre y la acreditación del predictor, el menor CRPS correspondió a M1 (18,279) y el menor Brier de déficit a persistencia_con_residuos (0,348). El CRPS de M1 fue 18,279 y al actualizarlo retrospectivamente sobre esos mismos objetivos pasó a 17,529. Estas diferencias describen el bloque evaluado. Fuentes de los valores: `metricas_por_mes.csv` y `comparacion_esquemas_cortes_acreditados.csv`.

En los cortes consolidados, el menor CRPS congelado correspondió a M1 (20,271 en 10 meses) y el menor Brier de déficit a persistencia_con_residuos (0,347 en 10 meses). M1 obtuvo un CRPS de 20,271 en 10 meses consolidados. El sesgo de su probabilidad de déficit, como probabilidad menos frecuencia observada, fue 0,404. Para M1, el CRPS pasó de 20,271 a 19,780 (diferencia -0,491, rango al excluir un mes -0,666 a -0,389) y el Brier de déficit de 0,386 a 0,375 (diferencia -0,012, rango al excluir un mes -0,016 a -0,008). Véanse `metricas_agregadas.csv` y `comparacion_esquemas.csv`. La comparación de métricas con los cortes de abril de 2023 a diciembre de 2025 se conserva en `comparacion_historica.csv`.

M1 registró un CRPS de 21,259 en los 33 cortes históricos. El nivel de error de 2026 debe leerse junto con el cambio en la frecuencia y magnitud de los déficits, los tamaños de muestra y el protocolo de entrenamiento de cada bloque. Fuentes: `comparacion_historica.csv` y `resultados_modelo_bayesiano/20261124_140809_d2b16c6e/comparacion_origenes_comunes.csv`.

## 4.8 Conclusiones parciales

La comparación de meses equivalentes muestra una menor frecuencia de déficit y una mediana de presión inferior en 2026 que en el conjunto 2019–2025. El cuadro incluye los contrastes con 2020, 2024 y 2025. Se detectaron 0 puntos de 2026 fuera de las cercas intercuartílicas históricas de los mismos meses. El desplazamiento observado es compatible con la hipótesis de cambio de régimen. Diez observaciones, estacionalidad incompleta y posible dependencia temporal impiden establecer su persistencia y datar una ruptura. Se mantuvo el análisis descriptivo, sin una prueba formal de cambio estructural. Fuentes: `descripcion_regimen.csv`, `estacionalidad.csv` y `atipicos.csv`.

## 4.9 Recomendaciones

Ampliar el bloque a medida que se publiquen nuevos cierres, conservar versiones por fecha y verificar la recalibración con más eventos. La ausencia de escenarios severos limita la evaluación de sus probabilidades. Los rangos al retirar un mes describen sensibilidad de las métricas a cada observación. Fuente: `metricas_agregadas.csv` y `comparacion_esquemas.csv`.

## Capítulo 5. Viabilidad

La comparación permite examinar el traslado de los modelos a un período fiscal posterior. Para una aplicación operativa se requiere reconstruir el conjunto de información conocido en cada fecha, modelar explícitamente las revisiones y validar con una muestra mayor. Si el objetivo institucional es anticipar tensiones de liquidez efectiva, se requieren datos específicos de disponibilidades de la Cuenta Única del Tesoro. Fuentes: `disponibilidad_temporal.csv` y `procedencia_fechas.csv`.

## Capítulo 6. Implicaciones para las conclusiones finales

El bloque adicional documenta un desplazamiento descriptivo en la presión primaria y permite medir la sensibilidad de los modelos a la actualización. La selección de modelo requiere evidencia adicional por magnitud de error y por evento. El contraste de 2026 aporta evidencia sobre el componente predictivo clásico. El experimento cuántico de diciembre de 2025 responde a una pregunta distinta, relativa a la estimación de las probabilidades de una predictiva fija. Fuentes: `comparacion_historica.csv`, `comparacion_esquemas.csv` y `resultados_cierre_experimental/control.json`.

Los CSV de 2026 y las figuras de esta síntesis se encuentran en `resultados_evaluacion_fiscal_2026/20261203_194548_979e69a0/`.

## Referencias de datos

Agencia de Recaudación y Control Aduanero. (2026). *Bitácora institucional 2026*. https://www.arca.gob.ar/transparencia/bitacora/2026.asp

Ministerio de Economía. (2026). *2026. Recaudación del mes y tasas de variación* [Cuadros de prensa]. https://www.argentina.gob.ar/economia/ingresospublicos/2026-recaudacion-del-mes-y-tasas-de-variacion-informacion-de-prensa

Secretaría de Hacienda. (s. f.). *Información estadística* [Sector Público Base Caja e informes mensuales]. Recuperado el 3 de diciembre de 2026, de https://www.argentina.gob.ar/economia/sechacienda/infoestadistica
