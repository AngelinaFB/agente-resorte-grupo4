# Estado actual y plan de mejora del sistema de análisis del resorte

**Actualización:** 29 de noviembre de 2026.
**Alcance de esta actualización:** exclusivamente documental. Se conserva sin cambios el análisis R2-P3 del Grupo 4 generado el 28 de noviembre de 2026 (`resultados_resorte (1).zip`). 

## 1. Estado actual del sistema

El sistema de análisis del resorte se encuentra en una etapa funcional: procesa videos, detecta el movimiento, calibra espacialmente, filtra la señal, ajusta un modelo de oscilador amortiguado y obtiene parámetros físicos con incertidumbres. La ejecución del agente para R2-P3 terminó sin errores de procesamiento y fue clasificada como `aceptable` según los criterios internos de calidad.

### 1.1 Análisis R2-P3 vigente del Grupo 4

Los valores siguientes son los del informe generado por el agente para R2-P3 y se mantienen como el análisis vigente del Grupo 4:

| Parámetro | Resultado vigente |
|---|---:|
| Cuadros totales / detectados | 920 / 920 (0 perdidos) |
| Masa colgante total | 106,140 ± 0,010 g |
| Masa del resorte | 5,060 ± 0,010 g |
| Masa efectiva (`m + m_r/3`) | 107,8267 ± 0,0105 g |
| Período | 0,814780 ± 0,000080 s |
| Frecuencia angular | 7,71151 ± 0,00076 rad/s |
| Amortiguamiento temporal `γ` | 0,00515392 ± 0,000623 s⁻¹ |
| Constante elástica (con masa efectiva) | 6,41218 ± 0,00140 N/m |
| Amplitud del ajuste `A` | 0,020607 ± 0,000070 m |
| Posición de equilibrio `C` | 0,000252 ± 0,000021 m |

La masa colgante total de 106,140 g corresponde a 75,240 g de la carga P3 más 30,900 g del recipiente. La masa efectiva incluye además un tercio de la masa del resorte, según la convención `m_ef = m + m_r/3` registrada en `resultados.json`:

`m_ef = 30,900 + 75,240 + 5,060/3 = 107,8267 g`.

La incertidumbre propagada es `σ_m = sqrt(0,01² + (0,01/3)²) = 0,01054 g`, obtenida al combinar las incertidumbres de las pesadas suponiendo que son independientes; se expresa en el documento como `±0,0105 g` en la tabla anterior.

El tramo ajustado fue 0,500–8,158 s, con 9,399 ciclos, 97,77 cuadros por período y RMS del residuo igual al 2,43 % de la amplitud, por debajo del umbral del 8 %. Estos criterios evalúan la calidad del procesamiento; no constituyen por sí solos una validación experimental.

### 1.2 Nota de trazabilidad

La única referencia válida del análisis R2-P3 del Grupo 4 es el artefacto generado por el agente y conservado en `resultados_resorte (1).zip`.

### 1.3 Limitaciones actuales

1. **FPS no verificados.** El análisis usa 120 FPS declarados por el archivo; véase la sección 3.
2. **Cantidad de repeticiones.** El resultado actual proviene de un único video; faltan repeticiones para evaluar reproducibilidad.
3. **Validación estática.** No se ingresaron mediciones estáticas independientes para contrastar `k` y la elongación esperada. La funcionalidad existe en el código pero no se usó en esta corrida.
4. **Instante de liberación.** El recorte automático dio 0,500 s y el informe advierte que la oscilación ya estaba presente desde el primer cuadro; falta contrastarlo visualmente con el video.
5. **Incertidumbres.** El sistema propaga masa, calibración espacial y covarianza del ajuste, pero faltan FPS verificados, variabilidad entre repeticiones y respaldo documental completo de las incertezas de calibración (sección 2).

Que el análisis sea aceptable según los criterios de calidad del agente no significa que los resultados experimentales estén completamente validados.

## 2. Calibración espacial

### 2.1 Tabla comparativa de calibraciones

| Grupo | Referencia física | Longitud real | Distancia en píxeles | Escala (px/m) | Escala (m/px) | Función dentro del análisis |
|---|---|---:|---:|---:|---:|---|
| Grupo 4 | Regla visible en el video | 39 cm (0,39 m) | 841,06 px | 2156,56 | ≈0,00046370 | **Referencia espacial principal del Grupo 4**; usada en el análisis R2-P3 vigente |
| Grupo 8 | Dimensión del recipiente | 13,425 cm | No trazable en el análisis vigente (ver nota) | ≈2262,44 | ≈0,000442 | **Referencia independiente** para la comparación; no sustituye a la calibración del Grupo 4 |

La calibración principal del Grupo 4 se obtiene de la regla visible en el video mediante dos clics sobre sus extremos y la longitud real informada:

`s = distancia_px / longitud_m = 841,06 px / 0,39 m ≈ 2156,56 px/m`.

Esta calibración debe considerarse válida siempre que los 39 cm correspondan efectivamente a la distancia entre los dos puntos seleccionados sobre la regla. La escala debe proceder de esa medición sobre la regla y no de una constante fija introducida en el código. El JSON del análisis registra `dato_del_usuario = true`, `valor_predeterminado_usado = false`, los puntos `(918, 237)` y `(928, 1078)`, una longitud `L = 0,390 m`, una distancia `d = 841,05945 px`, `σ_click = 1 px` y `σ_L = 0,00041 m`. Con esos datos:

`s = d/L = 841,05945/0,390 = 2156,5627 px/m`.

`σ_s = s·sqrt[(σ_d/d)² + (σ_L/L)²] = 4,2766 px/m` (≈0,20 % relativo), donde `σ_d = sqrt(2) px`.

`σ_click = 1 px` corresponde a cada extremo de la regla; por eso la incertidumbre de la distancia se obtiene combinando los dos clics independientes, y no tomando `1 px` como incertidumbre total de la distancia.

"El archivo de resultados registra sigma_L=0,00041 m, pero no documenta su derivación experimental. Ese valor es numéricamente compatible con el modelo rectangular de dos lecturas independientes sobre una regla graduada en 1 mm, que produciría aproximadamente 0,000408 m. No está demostrado documentalmente que ese haya sido el modelo realmente utilizado; por tanto, esta incertidumbre debe considerarse una estimación pendiente de trazabilidad."

Queda pendiente documentar la procedencia trazable de la longitud de 39 cm y de su incerteza; una suposición no debe presentarse como medición experimental.

La escala del Grupo 8 se calculó a partir de otra referencia física: la dimensión del recipiente, 13,425 cm, equivalente a ≈2262,44 px/m (≈0,000442 m/px). En el informe histórico del 13/11 se registró además un alto de 322 px para la pesa, que daría ≈2398 px/m y difiere ≈6 % de la escala declarada; en cambio, 13,425 cm a 2262,44 px/m implicarían ≈304 px. Esa diferencia se documenta como discrepancia histórica pendiente y no se usa para reemplazar ninguna de las dos escalas.

La relación entre ambas calibraciones es `2262,44 / 2156,56 ≈ 1,049`: la escala del Grupo 8 es ≈4,9 % mayor en px/m. Esta diferencia no demuestra por sí sola que alguno de los dos cálculos sea incorrecto, porque las referencias físicas son distintas: regla visible en el video para el Grupo 4, dimensión del recipiente para el Grupo 8. No se modifica la calibración del Grupo 4 para forzar una coincidencia con la del Grupo 8.

### 2.2 Consecuencias físicas de la diferencia de escalas

| Magnitud | Dependencia de la escala espacial |
| --- | --- |
| Posición | Directa |
| Amplitud | Directa |
| Velocidad | Directa |
| Aceleración | Directa |
| Energía cinética | Cuadrática |
| Energía potencial elástica | Cuadrática |
| Período | No depende de la escala espacial |
| Frecuencia | No depende de la escala espacial |
| Constante elástica dinámica calculada mediante masa y período | No depende de la escala espacial |
| Parámetros de amortiguamiento temporal | No dependen de la escala espacial si se expresan en unidades de tiempo |

La diferencia entre escalas se cuantifica con `r = 2156,56/2262,44 = 0,953202`. Al pasar de la escala del Grupo 4 (`2156,56 px/m`) a la del Grupo 8 (`2262,44 px/m`), las magnitudes lineales bajan `4,68 %` y las energías bajan `9,14 %`. En sentido inverso, las magnitudes lineales suben `4,91 %` y las energías suben `10,06 %`.

Este es un análisis de sensibilidad que reutiliza el mismo tracking y el mismo ajuste, cambiando únicamente la escala espacial. No es un nuevo procesamiento ni una nueva medición experimental.

| Magnitud | Grupo 4 vigente | Con escala Grupo 8 | Cambio G4 → G8 |
|---|---:|---:|---:|
| A (m) | 0,02060692 | 0,01964256 | −4,68 % |
| C (m) | 0,00025164 | 0,00023986 | −4,68 % |
| v_max (m/s) | 0,15881942 | 0,15138701 | −4,68 % |
| a_max (m/s²) | 1,22345367 | 1,16619868 | −4,68 % |
| Ec_max (J) | 0,00139205 | 0,00126481 | −9,14 % |
| Ep_max (J) | 0,00137538 | 0,00124966 | −9,14 % |
| Et_media (J) | 0,00130788 | 0,00118833 | −9,14 % |

Las posiciones, amplitudes, velocidades y aceleraciones cambian linealmente con la escala; las energías cambian cuadráticamente. En cambio, `T`, `omega`, `gamma` y la `k` dinámica calculada con masa y período no cambian al modificar exclusivamente la escala espacial.

Estas diferencias son consecuencias de utilizar calibraciones espaciales distintas, no errores del agente. Tampoco deben interpretarse como validación de una calibración frente a la otra.

## 3. Referencia temporal (FPS)

El análisis vigente utiliza **120 FPS declarados por el archivo**, con `σ = 0` y estado `declarado_no_verificado` en `resultados.json`. El código dispone de una rutina para medir FPS con un LED filmado (`fps_real_con_led`) y de un argumento `--fps-real`, pero ninguna de esas vías se usó en la corrida de R2-P3.

El análisis del Grupo 8 declaró 60 FPS. La diferencia entre 120 y 60 FPS queda registrada, sin que se haya investigado ni resuelto en esta actualización. La verificación se consultará mañana mediante una referencia temporal externa.

Hasta que exista esa referencia:

- no se presentan los FPS como verificados experimentalmente;
- no se cambia el FPS usado en el análisis vigente;
- no se recalculan el período, la frecuencia, la constante elástica ni ninguna otra magnitud;
- se distingue claramente entre FPS declarado por el archivo y FPS experimentalmente verificado.

La verificación temporal sigue pendiente y este documento se actualizará cuando se disponga de esa información.

## 4. Comparación preliminar Grupo 4–Grupo 8

La comparación de R2-P3 es **preliminar**. La coincidencia en período y en constante elástica dinámica es favorable, pero no constituye una validación independiente: ambos análisis trabajan sobre datos del mismo experimento y las definiciones de amplitud, amortiguamiento e incertidumbre no son idénticas.

| Magnitud | Grupo 4 (análisis vigente) | Grupo 8 (referencia) | Situación |
|---|---:|---:|---|
| Período `T` | 0,814780 ± 0,000080 s | 0,815222 s | Diferencia ≈−0,054 %. Acuerdo favorable. |
| Frecuencia angular | 7,71151 ± 0,00076 rad/s | 7,70733 rad/s (`ω_d`) | Diferencia ≈+0,054 %. |
| Constante elástica `k` | 6,4121745 ± 0,0014045 N/m | 6,4052177 ± 0,1512093 N/m | `Δk = 0,0069568 N/m`; `0,1086 %` respecto del Grupo 8; `z ≈ 0,046`. Numéricamente compatible; no validación independiente. |
| Amplitud | `A = 0,0206069 ± 0,000070 m` (coeficiente de la envolvente del ajuste global; envolvente `A·exp(−γ·t)`, escala de regla) | Media de nueve ciclos `0,0189249 m`; `A_ref = 0,0192085 m` en `t₀ = 0,9425 s`; cálculo `(y_max−y_min)/2` | No son estimadores idénticos: no comparar `A` del ajuste global directamente con el promedio por ciclos como si fuera la misma magnitud. |
| Amortiguamiento | `γ = 0,00515392 ± 0,000623 s⁻¹` (covarianza del ajuste) | `β = 0,0045919 ± 0,001173 s⁻¹` (regresión de `ln(A/A_ref)`) | Diferencia `≈0,000562 s⁻¹`; `u_combinada ≈ 0,001328 s⁻¹`; `z ≈ 0,42`. Mismo papel físico en el modelo ideal, pero métodos e incertidumbres distintos. |
| Energías | `Ec_max = 0,001392 J`, `Ep_max = 0,001375 J`, `Et` media `= 0,0013079 J`, `ΔEt = −6,83×10⁻⁵ J` | No disponibles con definición equivalente | No se comparan numéricamente. |

Las energías del Grupo 4 están calculadas con la calibración de la regla y con la sistemática común de escala propagada; pueden diferir de las del Grupo 8 por la calibración espacial y por la definición de energía elástica.

La amplitud del Grupo 4, `A = 0,0206069 ± 0,000070 m`, es el coeficiente de la envolvente del ajuste global; la envolvente del modelo es `A·exp(−γ·t)`, con `γ = 0,00515392 ± 0,000623 s⁻¹`, y su incertidumbre corresponde a la covarianza del ajuste. La amplitud del Grupo 8 se calcula como `(y_max−y_min)/2` en cada ciclo completo; el promedio de nueve ciclos es `0,0189249 m` y la amplitud de referencia en `t₀ = 0,9425 s` es `0,0192085 m`. El Grupo 8 no cuenta con un ajuste físico equivalente ni con incertidumbre propagada para esas amplitudes. No son estimadores idénticos y no debe compararse `A` del ajuste global directamente con el promedio por ciclos como si fueran la misma magnitud.

En cuanto al amortiguamiento, `γ` del Grupo 4 (`0,00515392 s⁻¹`) y `β` del Grupo 8 (`0,0045919 s⁻¹`) representan el mismo papel físico en el modelo ideal de amortiguamiento viscoso lineal. La diferencia es `≈0,000562 s⁻¹`, la incertidumbre combinada es `≈0,001328 s⁻¹` y `z ≈ 0,42`. Sin embargo, los métodos de estimación y las incertidumbres son diferentes: `γ` procede de la covarianza del ajuste global y `β` de una regresión de `ln(A/A_ref)` sobre amplitudes por ciclo. No se afirma equivalencia metodológica demostrada.

La comparación de `k` es numéricamente compatible: `6,4121745 ± 0,0014045 N/m` para el Grupo 4 frente a `6,4052177 ± 0,1512093 N/m` para el Grupo 8, con diferencia absoluta `0,0069568 N/m`, diferencia relativa `0,1086 %` respecto del Grupo 8 y `z ≈ 0,046` usando las incertidumbres estándar declaradas. No constituye una validación independiente: ambos análisis corresponden al mismo experimento R2-P3 y comparten masas y convenciones físicas, aunque difieren en tracking, estimación del período y base temporal declarada. Además, las incertidumbres no provienen de modelos equivalentes: la del Grupo 4 combina masa y covarianza del ajuste, mientras que la del Grupo 8 incorpora un margen uniforme de un fotograma a 60 FPS declarados.

Debe distinguirse claramente entre:

- **Resultados propios del Grupo 4:** los del análisis R2-P3 vigente del agente.
- **Resultados de referencia del Grupo 8:** los documentados en `analisis R2P3 + justificaciones.zip`.
- **Diferencias metodológicas:** escala espacial, definición de amplitud, definición de amortiguamiento y tratamiento de incertidumbres.
- **Cuestiones pendientes de validación:** FPS reales, repeticiones, medición estática, instante de liberación y trazabilidad de las incertezas de calibración.

No se sustituyen resultados de un grupo por los del otro.

## 5. Pasos que seguiría para mejorarlo

El orden de las mejoras sigue priorizando primero lo que afecta a todos los resultados, con la salvedad de que la consulta de FPS está pendiente de una referencia temporal externa que se obtendrá mañana. No debe presentarse como una tarea que se ejecutará ahora y no se modificará el análisis vigente hasta contar con esa referencia.

**Etapa 1. Consulta pendiente de la referencia temporal externa (FPS)**
Sigue siendo la primera prioridad técnica, pero su ejecución está pendiente para mañana. El sistema toma hoy los FPS declarados por el archivo; solo cuando se disponga de la referencia temporal externa se determinará si representan la frecuencia real de captura y su incerteza. Hasta entonces no se investiga ni modifica FPS y no se cambia el análisis vigente. Resultado esperado: una referencia temporal confiable para los cálculos dependientes del tiempo.

**Etapa 2. Realizar múltiples repeticiones del experimento**
Una vez que la referencia temporal sea confiable, realizar entre 5 y 10 grabaciones con la misma masa, resorte, cámara y procedimiento de liberación. Comparar especialmente período, `k` y amortiguamiento, y evaluar si las diferencias son compatibles con las incertidumbres.

**Etapa 3. Validar los resultados dinámicos con mediciones estáticas**
Medir posición sin carga y elongaciones con masas conocidas, calcular `k` estático y contrastarlo con el dinámico. Comparar también la elongación estática medida con la posición de equilibrio calculada.

**Etapa 4. Mejorar la detección del instante de liberación**
Revisar el recorte automático —en la corrida vigente la oscilación ya estaba presente desde el primer cuadro— y evaluar alternativas con corrección manual cuando sea necesario.

**Etapa 5. Auditar las incertidumbres experimentales**
Revisar FPS y tiempo, calibración espacial, error de detección, masas, variabilidad entre repeticiones y errores sistemáticos del procedimiento, distinguiendo incertidumbres estadísticas y sistemáticas.

**Etapa 6. Mejorar los informes y la interpretación de resultados**
Incluir comparación entre repeticiones, comparación estática vs dinámica, identificación de resultados dudosos, advertencias sobre datos no verificados, gráficos comparativos, resumen de fuentes de incertidumbre y una conclusión que distinga resultados aceptables, dudosos y análisis que requieren repetición.

## 6. Orden de trabajo recomendado

1. Consultar mañana la referencia temporal externa para FPS; no se ejecuta ahora y no se altera el análisis vigente hasta contar con esa referencia.
2. Realizar nuevas repeticiones con condiciones controladas.
3. Validar mediante un experimento estático independiente.
4. Mejorar y documentar la detección de la liberación.
5. Revisar el modelo de incertidumbres, incluida la procedencia de `σ_s`.
6. Mejorar los informes con comparaciones, advertencias y conclusiones más completas.

Las etapas 2 a 6 dependen de la referencia temporal cuya consulta queda pendiente para mañana, para que las conclusiones no se basen en un valor de tiempo no verificado.

## 7. Conclusión general

El análisis vigente del agente para el Grupo 4 es el contenido en `resultados_resorte (1).zip` y es aceptable según los criterios internos, con trazabilidad documental parcial: la longitud y la distancia de la regla están registradas, pero el origen de `σ_L` sigue pendiente. Su calibración espacial principal es la de la regla visible en el video —39 cm y 841,06 px, equivalente a 2156,56 px/m—, y debe seguir procediendo de esa medición y no de una constante del código. La escala del Grupo 8, basada en el recipiente de 13,425 cm y equivalente a ≈2262,44 px/m, se conserva como referencia independiente para la comparación.

La diferencia del ≈4,9 % entre ambas escalas explica diferencias esperables en posiciones, amplitudes y energías, pero no afecta al período, la frecuencia ni a la constante elástica dinámica calculada con masa y período. No se modifica ningún resultado para forzar coincidencias entre grupos.

El principal desafío sigue siendo demostrar que los datos y los resultados representan correctamente el fenómeno físico. El próximo paso es la verificación temporal pendiente; después vendrán las repeticiones, la validación estática y la revisión de incertidumbres. Hasta entonces, la comparación con el Grupo 8 se mantiene como preliminar.
