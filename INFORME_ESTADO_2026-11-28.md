# Informe de estado del sistema: calibración espacial y cierre de entregables

**Fecha:** 28 de noviembre de 2026  
**Proyecto:** Línea II / Línea III — Movimiento 3: resorte  
**Grupos cubiertos:** Grupo 8 (laboratorio / patrón humano) y Grupo 4 (agente automático)  
**Fuentes principales:** `Proyectos-Lineas_II_y_III.pdf`, `resultados_resorte.zip`, `analisis R2P3 + justificaciones.zip`, `agente-resorte/`, informes previos de estado y auditoría posterior de calibración.

> Este documento reemplaza las indicaciones de calibración fija de informes anteriores. La escala espacial es siempre un dato ingresado por quien realizó el experimento; los números del Grupo 8 se usan sólo como referencia informativa.

## 1. Resumen ejecutivo

El agente procesa videos, calibra, sigue la masa, filtra señales, ajusta modelos, propaga incertidumbres y genera informe, JSON, CSV y gráficos. Después de la auditoría de calibración espacial, la suite automatizada pasa **124/124 pruebas** y `py_compile` termina sin errores.

El estado real de la calibración es el siguiente:

1. La escala es y debe seguir siendo un dato ingresado por el usuario experimental, nunca una constante del implementador.
2. La implementación actual exige valor y incerteza de escala, calcula `s = distancia_px / longitud_real_m` cuando se usan dos clics, guarda todos los datos intermedios en `resultados.json`, valida la calibración y bloquea o pide confirmación según corresponda.
3. La incerteza de escala se propaga como sistemática común a posiciones, amplitudes, velocidades, aceleraciones y energías; no se agrega como ruido independiente a cada fotograma y no altera artificialmente `T`, `ω`, `γ` ni `k`.
4. El reanálisis de la trayectoria real guardada con dos escalas explícitas produce resultados físicamente plausibles: con `2262.44 px/m`, `A = 0.01964 m`, `T = 0.81478 s`, `k = 6.412 N/m` y `Ec_max = 0.001265 J`; con `2000 px/m`, `T` y `k` no cambian, mientras `A` y las energías escalan según lo esperado.
5. Ese reanálisis **no equivale a una validación experimental completa**: no hay videos originales en el checkout, se trabajó sobre el CSV ya extraído y la incerteza de escala del 1 % fue un supuesto explícito de la auditoría.

Conclusión: el procesamiento de calibración espacial está implementado y verificado por pruebas automatizadas y por un reanálisis de datos experimentales guardados. Falta repetir la calibración desde el video original, con regla/mediciones documentadas e incertezas declaradas por el experimentador, antes de considerar el procesamiento experimental completamente validado.

---

## 2. Qué exige la consigna

### 2.1 Reglas generales

- Todo número debe llevar **unidad e incerteza**.
- «Lo probamos y anduvo bien» no es un resultado: hay que decir sobre cuántas mediciones, con qué criterio y contra qué referencia.
- La sección de **limitaciones es obligatoria**.

### 2.2 Receta común

1. **Diseñar el setup**: cámara perpendicular, trípode, distancia suficiente, objeto de alto contraste, fondo uniforme, luz difusa, foto y medidas documentadas.
2. **Calibrar**:
   - Espacial: regla o patrón conocido en el plano del movimiento; informar `px/m` y su incerteza.
   - Temporal: verificar los FPS reales si es posible, filmando un cronómetro o LED.
3. **Filmar varias repeticiones**: entre 5, 10 o 20, según el experimento.
4. **Extraer `(t, x, y)`**: salida obligatoria `(t, x, y, σx, σy)`.
5. **Derivar y limpiar**: obtener `v` y `a` por diferencias finitas; filtrar posición, velocidad y aceleración; comparar datos crudos contra filtrados; ajustar por mínimos cuadrados con error del ajuste.
6. **Calcular e informar**: cantidades físicas con incerteza propagada y contraste contra el valor de referencia.

### 2.3 Roles según el PDF

- **Grupo 8 — Línea II**: monta, filma, mide y analiza. Sus datos son el patrón de referencia.
- **Grupo 4 — Línea III**: construye el agente que hace lo mismo automáticamente y se compara contra la medición humana.

---

## 3. Mapa de cumplimiento actualizado

| Requisito | Estado | Evidencia / comentario |
|---|---|---|
| Todo número con unidad e incerteza | **Parcial** | El agente y el análisis del Grupo 8 lo hacen en sus resultados principales. Los informes históricos y algunas tablas no son uniformes. |
| Limitaciones obligatorias | **Cumplido** | El informe del agente genera una sección automática; `JUSTIFICACIONES.md` del Grupo 8 declara pendientes y alcances. |
| Foto y medidas del setup | **Pendiente** | No aparece evidencia documentada de la foto del montaje en los entregables revisados. |
| Calibración espacial con `px/m` e incerteza | **Implementado y verificado por pruebas** | `calibracion.py`, `main.py`, `app.py`, JSON v3 y pruebas específicas. Falta calibración independiente desde video original. |
| Calibración temporal verificada | **Parcial** | Existe soporte para LED en el código, pero la corrida analizada informa FPS declarados sin verificar. |
| 5/10/20 repeticiones | **Pendiente** | La corrida real del agente usó un registro; el análisis del Grupo 8 se apoya principalmente en R2 P3. |
| Tabla `(t,x,y,σx,σy)` | **Parcial** | El agente genera `_m.csv` con esas columnas. En el TXT del Grupo 8, `σx,σy` aparecen vacías. |
| Crudo vs filtrado para `x,v,a` | **Cumplido** | Implementado en `agente-resorte/señal.py` y documentado en `JUSTIFICACIONES.md`. |
| Ajuste por mínimos cuadrados con error | **Cumplido** | `agente-resorte/ajuste.py`; ajuste amortiguado y propagación. |
| Contraste contra referencia Línea II | **Parcial** | Existe comparación documental en este informe; no hay tabla automática agente vs Grupo 8 en el producto. |
| `k` con masa efectiva | **Cumplido** | `m_ef = m_recipiente + m_P3 + m_resorte/3 = 107.8267 g`. |
| `k` sin masa efectiva / comparación de períodos | **Pendiente en Línea II** | El agente informa ambas variantes; el análisis del Grupo 8 decidió no generar la alternativa sin corrección. |
| Máximos de `x,v,a` y posiciones | **Cumplido** | Presentes en `informe.md` y `resultados.json`. |
| DCL vertical y horizontal | **Pendiente** | No hay diagramas en los entregables revisados. |
| Energía cinética y potencial elástica | **Parcial** | El Grupo 8 calcula energía de oscilación `½kq²`; falta energía elástica aislada. El agente calcula energías con propagación de escala. |
| Amortiguamiento | **Cumplido de forma preliminar** | Grupo 8: `β = 0.004592 s⁻¹`, IC95 `[0.00182, 0.00737]`. Agente: `γ ≈ 0.005154 s⁻¹`. Falta unificar convención. |
| Incertidumbres propagadas completas | **Parcial** | Hay propagación de masa/tiempo, ajuste y escala espacial; faltan FPS real verificados, derivadas del Grupo 8 y energías del Grupo 8. |

---

## 4. Cómo funciona hoy la calibración espacial

### 4.1 Principio rector

La escala espacial no la fija el implementador. Depende del video, de la regla usada, de dónde se marquen los extremos y de la longitud real declarada por quien realizó el experimento. `2262.44 px/m` es la escala declarada por el Grupo 8, no una constante del programa.

El código sólo puede hacer cuatro cosas: pedirla, calcularla desde datos del usuario, propagar su incerteza y documentar/validar su origen sin reemplazarla silenciosamente.

### 4.2 Entradas admitidas

- **CLI**: `--px-por-m` con `--sigma-px-por-m`, o `--regla-m` con `--sigma-regla-m` y dos clics sobre la regla. `--sigma-click-px` registra la incerteza del marcado, con valor inicial editable de `1.0 px` que queda trazado en el JSON.
- **Streamlit**: dos clics sobre los extremos de la regla, longitud e incerteza enviadas por chat, campo editable para `σ_click`, comparación opcional con una escala externa y casilla explícita para aceptar advertencias.
- **Referencia externa**: opcional e informativa. Se informa diferencia absoluta, relativa y `z`; nunca se usa para generar ni corregir la escala calculada.

### 4.3 Cálculo y trazabilidad

Para dos puntos `p1`, `p2` en píxeles:

```text
d_px = ||p2 - p1||
s    = d_px / ℓ_m
σ_d  = √2 · σ_click
σ_s  = s · √[(σ_d/d_px)² + (σ_ℓ/ℓ)²]
```

`EscalaCalibracion` conserva el valor y su sigma junto con metadatos:

- método y origen,
- fórmula,
- `p1`, `p2`, `distancia_px`, `longitud_m`,
- `sigma_longitud_m`, `sigma_punto_px`, `sigma_distancia_px`,
- validación completa,
- comparación con referencia externa,
- flags `dato_del_usuario` y `valor_predeterminado_usado`.

`resultados.json` usa `version_formato = 3` y expone la sección `escala`. El informe Markdown incluye una sección de calibración con esos datos.

### 4.4 Validaciones implementadas

`validar_calibracion()` aplica estas reglas:

| Situación | Resultado |
|---|---|
| Escala no finita o `≤ 0` | Error bloqueante. |
| Falta `σ_s` positiva | Error bloqueante. |
| Clics faltantes, no finitos o iguales | Error bloqueante. |
| Distancia entre clics `< 20 px` | Error bloqueante. |
| Distancia entre clics `< 80 px` | Advertencia. |
| `σ_click > 2 px` | Advertencia. |
| `σ_ℓ/ℓ > 1 %` | Advertencia. |
| `σ_s/s > 5 %` | Advertencia. |
| `σ_s/s > 20 %` | Error bloqueante. |
| Cuadro implícito fuera de `0.02–20 m` | Advertencia. |

Las advertencias dejan la calibración en `requiere_confirmacion` y bloquean el análisis hasta que el usuario la confirme explícitamente. Con confirmación quedan registradas como `confirmada_con_advertencias`. Los errores siempre bloquean.

La confirmación en Streamlit se vincula a una firma de los puntos, longitud, sigmas y referencia: si cambia cualquiera de esos datos, la confirmación se invalida. Además, `analizar_desde_preanalisis()` rechaza defensivamente cualquier escala con `bloquea=True`.

---

## 5. Propagación de incertidumbres

### 5.1 Sistemática común de escala

La conversión px→m es:

```text
x_m = (x_px - x0_px) / s
y_m = -(y_px - y0_px) / s
sx_m = sx_px / s
```

El error relativo `ε = σ_s/s` es multiplicativo y común a toda la corrida. No se suma en cuadratura a `sx_px`: eso duplicaría el efecto. Se aplica después mediante un factor `ufloat(1, ε)` compartido por `A`, `C`, posiciones, velocidades, aceleraciones y energías.

### 5.2 Dependencia por magnitud

| Magnitud | Dependencia de `s` | Tratamiento |
|---|---|---|
| `x`, `A`, `C`, `v_max`, `a_max`, RMS | `∝ 1/s` | Factor sistemático común. |
| `Ec` | `∝ 1/s²` | `v` escalado con el mismo factor. |
| `Ep` | `∝ 1/s²` | `x` y `C` escalados con el mismo factor. |
| `Et`, `ΔEt` | `∝ 1/s²` | Heredan `Ec` y `Ep` correlacionados. |
| `T`, `ω`, `γ`, `k` | Sin dependencia artificial de `s` | Dependen de tiempos y masas. |

Durante la auditoría se detectó y corrigió que `energias()` escalaba `x_f` pero no `C`, lo que subestimaba `σ_Ep`, `σ_Et` y `σ_ΔEt`. También se corrigió la derivada de `sigma_elongacion` en `k_estatico()`. Ambas correcciones tienen pruebas de regresión.

---

## 6. Evidencia: pruebas automatizadas vs datos experimentales

### 6.1 Verificado mediante pruebas automatizadas

Comandos ejecutados desde `agente-resorte/`:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -q
.\venv\Scripts\python.exe -m py_compile ajuste.py app.py calibracion.py main.py señal.py
```

Resultados:

- **124 pruebas, OK**.
- `py_compile`: sin errores.
- No hay configuración de lint ni typecheck en el repositorio.
- Aparecen avisos de Streamlit por ejecutar pruebas fuera de `streamlit run`; no afectan el resultado.

Las pruebas cubren, entre otros puntos:

- ausencia de escalas experimentales hardcodeadas en `calibracion.py`, `main.py` y `app.py`;
- cálculo y trazabilidad de `s` y `σ_s`;
- bloqueo por errores y exigencia de confirmación ante advertencias;
- `confirmacion_requerida` coherente cuando hay errores;
- rechazo de escalas bloqueadas desde el análisis;
- serialización y reconstructibilidad desde `resultados.json`;
- generación de la sección Markdown de calibración;
- no doble conteo de `σ_s` en `sx_m`/`sy_m`;
- propagación sistemática a amplitudes, energías y comparación crudo/filtrado;
- invariancia de `T`, `ω`, `γ` y `k` frente a la escala;
- escalado de `C` en `Ep`;
- derivada corregida de `sigma_elongacion` en `k_estatico`.

Esto verifica el comportamiento del código. **No demuestra por sí solo validez experimental.**

### 6.2 Comprobado con datos experimentales guardados

Se reanalizó `0_R2 P3 - 10 oscil_px.csv` de `resultados_resorte.zip` con dos escalas ingresadas explícitamente. Se mantuvieron fijos:

- masa efectiva `0.1078267 kg` (`106.140 g` colgantes + `5.060 g` de resorte / 3);
- `fps_decl = 120`, sin verificación LED;
- recorte automático `0.500–8.158 s`, eje `y`;
- `σ_s/s = 1 %` en ambas corridas, valor asumido para esta auditoría.

| Magnitud | `s = 2262.44 ± 22.62 px/m` | `s = 2000.00 ± 20.00 px/m` | Comportamiento esperado |
|---|---:|---:|---|
| `A` | `0.019643 ± 0.000204 m` | `0.022220 ± 0.000230 m` | `A₂/A₁ = 1.13122 = s₁/s₂` |
| `C` | `0.000240 ± 0.000021 m` | `0.000271 ± 0.000023 m` | Misma razón que `A` |
| `T` | `0.814780 ± 0.000080 s` | `0.814780 ± 0.000080 s` | Invariante |
| `k` | `6.41218 ± 0.00136 N/m` | `6.41218 ± 0.00136 N/m` | Invariante |
| `Ec_max` | `0.0012648 ± 0.0000253 J` | `0.0016185 ± 0.0000324 J` | `E₂/E₁ = 1.27966 = (s₁/s₂)²` |
| `Ep_max` | `0.0012497 ± 0.0000251 J` | `0.0015991 ± 0.0000322 J` | Misma razón energética |
| `Et media` | `0.0011883 ± 0.0000238 J` | `0.0015207 ± 0.0000304 J` | Misma razón energética |
| `ΔEt` | `-6.21e-5 J` | `-7.94e-5 J` | Misma razón energética |

Ambas corridas quedaron en estado `aceptable` según los criterios de calidad del agente. Los resultados se guardaron en `C:\Users\crowl\AppData\Local\Temp\opencode\audit_scales\comparacion.json`; ese archivo es evidencia temporal de auditoría, no un entregable versionado.

### 6.3 Comparación con el Grupo 8

Valores de referencia para R2 P3:

- `T = 0.815222 s`
- `ω_d = 7.70733 rad/s`
- `k = 6.405 ± 0.151 N/m`
- `β = 0.004592 ± 0.001173 s⁻¹`
- amplitud media de ciclos filtrados `0.018925 m`; `A_en_t0 = 0.019209 m`
- escala declarada `2262.44 px/m`

Comparación con la corrida reanalizada a `2262.44 px/m`:

| Magnitud | Grupo 8 | Agente reanalizado | Diferencia |
|---|---:|---:|---:|
| `T` | `0.815222 s` | `0.814780 s` | `-0.054 %` |
| `ω` / `ω_d` | `7.70733 rad/s` | `7.71151 rad/s` | `+0.054 %` |
| `k` | `6.405 N/m` | `6.412 N/m` | `+0.109 %` |
| Amplitud | `0.018925 m` (media) / `0.019209 m` (`t0`) | `0.019643 m` (ajuste en el inicio del tramo) | `+3.79 %` / `+2.26 %` |

La amplitud no es estrictamente la misma magnitud: el Grupo 8 promedia amplitudes de ciclos filtrados, mientras el agente informa `A` del ajuste amortiguado evaluado al comienzo del tramo. La diferencia se documenta y no se ajustó ningún valor para forzar coincidencia.

Las incertidumbres de `k` tampoco son directamente comparables: el Grupo 8 adopta márgenes de fotograma y balanza, mientras el agente propaga la covarianza del ajuste y masas. El acuerdo en valores centrales es alentador, pero no constituye validación completa.

---

## 7. Limitaciones actuales

1. **Ausencia de videos originales en la auditoría.** No hay `*.mp4`, `*.avi` ni `*.mov` en el checkout. Se reanalizó un CSV de trayectoria ya extraído; eso no reprocesa el video ni permite revisar marcas, iluminación, oclusiones ni calibración visual.
2. **Incertidumbre de escala asumida.** Se usó `σ_s/s = 1 %` como supuesto explícito de auditoría en las dos corridas. El Grupo 8 declaró la escala, pero no una incerteza de calibración equivalente para este reanálisis.
3. **FPS sin verificar.** Se usaron los `120 fps` declarados en los metadatos; no se filmó LED ni cronómetro para validarlos.
4. **Origen de la escala histórica.** El `resultados_resorte.zip` original informa `21.5656 ± 0.0363 px/m`, con marca de “regla”; no hay evidencia visual de esa regla en el entregable auditado.
5. **Comparación no independiente.** El reanálisis usa la misma trayectoria del agente y la escala declarada por el Grupo 8 como entrada; no es un experimento nuevo ni una calibración ciega.
6. **Definiciones diferentes.** Amplitud, amortiguamiento e incertidumbres de `k` no están definidas de la misma manera en ambos análisis.
7. **Evidencias de consigna pendientes.** Foto del setup, 5/10/20 repeticiones, verificación temporal real, tablas completas `σx,σy`, diagramas de cuerpo libre y energía elástica aislada.

---

## 8. Qué falta para considerar completamente validado el procesamiento experimental

1. Repetir la calibración desde el video original, con la regla visible en el plano del movimiento y las coordenadas de los dos extremos auditadas visualmente.
2. Declarar longitud real e incerteza de la regla con procedencia documentada; no reutilizar `2262.44 px/m` como valor interno.
3. Declarar la incerteza real de escala del experimento y justificar `σ_click`, en lugar del `1 %` asumido en esta auditoría.
4. Verificar los FPS reales con LED o cronómetro filmado con el mismo setup.
5. Procesar varias repeticiones independientes y documentar criterios de aceptación/rechazo de cada video.
6. Completar tablas `(t, x, y, σx, σy)` y derivadas/filtradas con incertidumbres trazables en ambos análisis.
7. Unificar definiciones de amplitud, equilibrio, amortiguamiento e incertidumbre de `k` antes de publicar una comparación final agente vs Grupo 8.
8. Adjuntar foto y medidas del montaje, diagramas de cuerpo libre y energía elástica aislada exigida por la consigna.
9. Regenerar `resultados.json` e `informe.md` desde la corrida válida, verificando que la sección de calibración reconstruya exactamente la escala usada.
10. Ejecutar la suite completa y `py_compile` en ese estado final, y dejar evidencia de la versión/código empleado.

---

## 9. Conclusión

La calibración espacial ya no depende de un valor fijo ni de una corrección silenciosa. Es una entrada del usuario con validación, trazabilidad y propagación de incerteza. El código pasa 124 pruebas automatizadas y el reanálisis de datos experimentales guardados muestra que las amplitudes y energías responden a la escala de forma correcta, mientras que `T` y `k` permanecen estables.

El acuerdo con el Grupo 8 en `T` y `k` es cercano, pero la validación experimental completa sigue pendiente porque no se dispuso del video original ni de una incerteza de escala declarada. El proyecto podrá considerarse cerrado recién cuando esa calibración se repita desde la evidencia original y se completen las mediciones y documentos enumerados en la sección 8.
