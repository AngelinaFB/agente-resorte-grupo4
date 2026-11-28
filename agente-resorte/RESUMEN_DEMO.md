# RESUMEN_DEMO - Grupo 4 (Línea III, Resorte)

Estado vigente tras la auditoría de calibración espacial. Para el informe completo consultar [INFORME_ESTADO_2026-11-28.md](../INFORME_ESTADO_2026-11-28.md). Los valores de escala que aparecen en informes anteriores son históricos o ejemplos sintéticos; ninguno es una constante del agente.

## 1) ¿Qué hace el agente? (≤10 líneas)
El agente automatiza el análisis video→físico del MAS amortiguado.  
Lee uno o varios videos `.mp4` y sigue el objeto por color con OpenCV.  
Pide la escala espacial al experimentador o la calcula desde dos clics sobre una regla, con validación y trazabilidad.  
Corrige el FPS si se filma un LED; si no, marca los FPS como declarados y sin verificar.  
Convierte a metros, filtra/interpola detecciones faltantes y deriva velocidad y aceleración con Savitzky–Golay.  
Ajusta `x(t)=A e^{-γt}cos(ωt+φ)+C` por mínimos cuadrados ponderados (lmfit).  
Calcula `T`, `ω`, `γ`, `k` con y sin masa efectiva (`m_resorte/3`), máximos y energías con incerteza.  
Propaga la incerteza de escala como sistemática común, sin duplicarla en cada cuadro ni alterar `T`, `ω`, `γ` ni `k`.  
Genera informe `.md`, `resultados.json`, CSV y figuras; el JSON v3 permite reconstruir la calibración desde sus puntos y longitudes.  
La suite automatizada pasa **124/124 pruebas**; la validación experimental completa sigue pendiente.

## 2) ¿Cómo funciona cada etapa? (archivo:función / técnica)

| Etapa | Archivo | Función(es) | Detalle según código |
|---|---|---|---|
| **Tracking** | `tracking.py` | `mascara()`, `trackear()` | Segmentación por color en HSV (OpenCV clásico), no YOLO. Máscaras por rangos `COLORES`, morfología `MORPH_OPEN`, contorno externo de mayor área, descarte de áreas < `AREA_MIN` (30 px²) y centroide por momentos binarios. Incerteza asignada `SIGMA_PX=1/√12 px`. Genera `(t_s, x_px, y_px, sx_px, sy_px)` con NaN si no hay detección. Si hay varias marcas iguales, `trackear()` usa continuidad y descarta saltos adaptativos. |
| **Calibración espacial** | `calibracion.py` | `EscalaCalibracion`, `escala_px_por_m()`, `escala_desde_valor()`, `validar_calibracion()`, `comparar_escala_referencia()`, `a_metros()` | Con dos clics: `d=hypot(p2-p1)`, `s=d/ℓ`, `σ_d=√2·σ_click` y `σ_s=s·√[(σ_d/d)²+(σ_ℓ/ℓ)²]`. Conserva puntos, longitudes, sigmas, método, validación y origen. Errores bloquean; advertencias exigen confirmación explícita. La escala de referencia externa es sólo comparativa (`z`, diferencia absoluta y relativa). |
| **Calibración temporal (LED)** | `calibracion.py` | `fps_real_con_led()` | Detecta picos de brillo con `scipy.signal.find_peaks` sobre ROI o cuadro completo. Requiere `f_led_hz`, verifica constancia de periodos y exige ≥4 picos. `fps = f_led_hz·periodos.mean()`. Incerteza por dispersión/√n y cuantización `f_led_hz/√(12n)`. Tiene prioridad sobre `--fps-real` y el FPS declarado. |
| **Conversión a metros** | `calibracion.py`, `main.py` | `a_metros()`, `preparar_escala()`, `correccion_escala()` | Origen `(x0,y0)` desde la media de la señal si no se pasa. `xm=(x-x0)/s`, `ym=-(y-y0)/s`. `sx_m=sx_px/s`: el término `σ_s/s` **no** se mete en cada cuadro porque es común a toda la serie. Se aplica después como factor `ufloat(1, σ_s/s)` en magnitudes escaladas. Si hay `fps_real`, `t=t_decl·fps_decl/fps_uso`. |
| **Derivación y filtrado** | `señal.py` | `derivar()`, `filtrar()`, `procesar()`, `comparar_crudo_filtrado()` | Diferencias finitas centrales y Savitzky–Golay. Camino crudo: `v_c,a_c` por derivadas directas. Camino filtrado: `x_f`, `v_f=filtrar(derivar(x_f))`, `a_f=filtrar(derivar(v_f))`. `incerteza_cruda`: `sv=√2·sx/(2·dt)`, `sa=√2·sv/(2·dt)`. La comparación crudo vs filtrado acepta `corr_escala` y aplica el mismo factor sistemático a RMS. |
| **Ajuste** | `ajuste.py` | `ajustar()`, `parametros_con_incerteza()`, `cantidades()` | Modelo amortiguado con semilla `ω0` desde FFT y pesos `1/sx`. Parámetros como `ufloat` correlacionados desde la covarianza de lmfit. `ω0²=ω²+γ²`, `m_ef=m+m_r/3`, `T=2π/ω`, `k_con_mef=m_ef·ω0²`, `k_sin_mef=m·ω0²`. La escala no cambia artificialmente estos tiempos ni `k`. |
| **Máximos** | `ajuste.py` | `maximos()` | Analítico sobre la solución ajustada con parámetros correlacionados; devuelve instantes, posiciones y valores absolutos de `x`, `v`, `a`. Las amplitudes y velocidades reciben la sistemática de escala al final. |
| **Energías** | `ajuste.py` | `energias()` | `Ec=0.5·m_ef·v_f²`, `Ep=0.5·k·(x_f-C)²`, `Et=Ec+Ep`. El factor común de escala se aplica después a `v_f`, `x_f` y `C` para no perder correlaciones. Por eso `Ec` y `Ep` escalan con `1/s²`, y `ΔEt` queda coherente. |
| **k estático / chequeo** | `ajuste.py`, `main.py` | `k_estatico()`, `chequeo_periodo()` | Regresión `F=mg` vs elongación con `np.polyfit(cov=True)`. Propaga `σ_g` como sistemática y `σ_elongacion` por derivadas parciales corregidas. `chequeo_periodo()` compara `T` con/sin masa efectiva mediante z-score. |
| **Salida y trazabilidad** | `main.py` | `json_escala()`, `lineas_calibracion_md()`, `escribir_informe()` | `resultados.json` usa `version_formato=3` e incluye `escala` con metadatos y validación. El informe Markdown incluye la sección de calibración. `analizar_desde_preanalisis()` rechaza escalas con `bloquea=True`. |

## 3) Estado de los datos (reales vs sintéticos)

- **Videos originales en el checkout:** 0. No hay `*.mp4`, `*.avi` ni `*.mov`.
- **Datos reales guardados:** sí. `resultados_resorte.zip` contiene el CSV de trayectoria del agente y JSON históricos; `analisis R2P3 + justificaciones.zip` contiene tablas, tiempos y resultados del Grupo 8.
- **Datos sintéticos:** los genera `generador_sintetico.py` con parámetros de verdad conocidos. El `px/m=2000` del generador es una verdad sintética, no una calibración real.
- **Conclusión:** hay evidencia experimental guardada, pero no video original desde el cual repetir extracción, marcas o calibración. Por eso el reanálisis real es evidencia de consistencia, no validación experimental cerrada.

## 4) Resultados

### 4.1 Verificado por pruebas automatizadas

Ejecutado desde `agente-resorte/`:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -q
.\venv\Scripts\python.exe -m py_compile ajuste.py app.py calibracion.py main.py señal.py
```

- **124 pruebas, OK**; `py_compile` sin errores.
- No hay configuración de lint ni typecheck en el repositorio.
- Las pruebas cubren ausencia de escalas experimentales hardcodeadas, cálculo y trazabilidad de `s` y `σ_s`, errores/advertencias/confirmación, firma que invalida la confirmación al cambiar datos, rechazo de escalas bloqueadas, JSON v3, sección Markdown, no doble conteo de `σ_s`, propagación a amplitudes/energías/crudo-vs-filtrado, invariancia de `T`/`ω`/`γ`/`k`, escalado de `C` en `Ep` y derivada corregida de `sigma_elongacion`.

Esto verifica el código. No demuestra por sí solo validez experimental.

### 4.2 Validación sintética

Generado con `generador_sintetico.py` (`k=12 N/m`, `m=0.2 kg`, `γ=0.15 s⁻¹`, `A=0.05 m`, `30 fps`, `2000 px/m`) y analizado con `main.py`:

| Métrica | Valor | Verdad |
|---|---:|---:|
| `T` | `0.811328 ± 0.000038 s` | `0.8113 s` |
| `γ` | `0.15159 ± 0.00037 s⁻¹` | `0.15 s⁻¹` |
| `k` con `m_ef` | `11.999 ± 0.060 N/m` | `12 N/m` |
| `χ²` reducido | `1.65` | ~1 |

**Clasificación:** validación sintética, no medición real.

### 4.3 Reanálisis de datos reales guardados

Se reanalizó `0_R2 P3 - 10 oscil_px.csv` con dos escalas ingresadas explícitamente. Se mantuvieron `m_ef=0.1078267 kg`, `fps_decl=120` sin verificar, recorte automático y `σ_s/s=1 %` asumido para la auditoría.

| Magnitud | `s=2262.44±22.62 px/m` | `s=2000.00±20.00 px/m` | Comportamiento |
|---|---:|---:|---|
| `A` | `0.019643 ± 0.000204 m` | `0.022220 ± 0.000230 m` | `A₂/A₁=1.13122=s₁/s₂` |
| `C` | `0.000240 ± 0.000021 m` | `0.000271 ± 0.000023 m` | Misma razón |
| `T` | `0.814780 ± 0.000080 s` | `0.814780 ± 0.000080 s` | Invariante |
| `k` | `6.41218 ± 0.00136 N/m` | `6.41218 ± 0.00136 N/m` | Invariante |
| `Ec_max` | `0.0012648 ± 0.0000253 J` | `0.0016185 ± 0.0000324 J` | `E₂/E₁=1.27966=(s₁/s₂)²` |
| `Ep_max` | `0.0012497 ± 0.0000251 J` | `0.0015991 ± 0.0000322 J` | Misma razón |
| `Et media` | `0.0011883 ± 0.0000238 J` | `0.0015207 ± 0.0000304 J` | Misma razón |

Ambas corridas quedaron `aceptable` según los criterios del agente.

### 4.4 Comparación con el Grupo 8

Referencia R2 P3 del Grupo 8: `T=0.815222 s`, `ω_d=7.70733 rad/s`, `k=6.405±0.151 N/m`, `β=0.004592±0.001173 s⁻¹`, amplitud media de ciclos `0.018925 m`, `A_en_t0=0.019209 m` y escala declarada `2262.44 px/m`.

| Magnitud | Grupo 8 | Agente reanalizado | Diferencia |
|---|---:|---:|---:|
| `T` | `0.815222 s` | `0.814780 s` | `-0.054 %` |
| `ω` / `ω_d` | `7.70733 rad/s` | `7.71151 rad/s` | `+0.054 %` |
| `k` | `6.405 N/m` | `6.412 N/m` | `+0.109 %` |
| Amplitud | `0.018925 m` / `0.019209 m` | `0.019643 m` | `+3.79 %` / `+2.26 %` |

La amplitud no es estrictamente la misma magnitud: el Grupo 8 promedia amplitudes de ciclos filtrados y el agente informa `A` del ajuste al inicio del tramo. No se ajustó ningún valor para forzar coincidencia.

## 5) Estado contra la consigna (HECHO/PARCIAL/FALTA)

| Requisito | Estado | Evidencia / comentario |
|---|---|---|
| **Calibración espacial con `px/m` e incerteza** | HECHO en código; PENDIENTE en evidencia física | `calibracion.py`, `main.py`, `app.py`, JSON v3 y 124 pruebas. Falta repetirla desde video original con medición documentada. |
| **Escala fija del implementador** | ELIMINADA | No hay hardcodes experimentales en producción; hay pruebas de regresión. `2000 px/m` sólo es verdad sintética y `2262.44 px/m` sólo referencia del Grupo 8. |
| **Calibración temporal (LED)** | HECHO en código / PARCIAL en datos | Implementada y probada por código; la corrida real usó FPS declarado sin verificar. |
| **Repeticiones (múltiples videos)** | PARCIAL | `main.py` acepta varios videos; la corrida reanalizada es una sola trayectoria. |
| **Tabla `t,x,y,σx,σy`** | HECHO | `_px.csv` y `_m.csv` con esas columnas. Falta completar `σx,σy` experimentales del Grupo 8. |
| **Derivar y filtrar (receta)** | HECHO | `señal.py:procesar`; comparación crudo vs filtrado para `x`, `v`, `a`. |
| **`k` con/sin `m_ef`** | HECHO | `ajuste.py:cantidades`; `m_ef=m+m_r/3`. |
| **Máximos** | HECHO | `ajuste.py:maximos`, con covarianza y sistemática de escala. |
| **Energías** | HECHO en agente / PARCIAL en consigna | El agente calcula `Ec`, `Ep`, `Et`, `ΔEt`. El Grupo 8 calcula energía de oscilación; falta energía elástica aislada. |
| **Amortiguamiento (`γ`/`β`)** | HECHO de forma preliminar | Agente `γ≈0.005154 s⁻¹`; Grupo 8 `β=0.004592±0.001173 s⁻¹`. Falta unificar convención. |
| **Comparación contra Grupo 8** | PARCIAL | Hay comparación documental de `T`, `ω`, `k` y amplitud; no es tabla automática ni validación ciega. |
| **Diagramas de cuerpo libre** | FALTA | No hay diagramas en los entregables revisados. |
| **Limitaciones** | HECHO | `main.py:escribir_informe` genera limitaciones y este resumen declara las propias. |

## 6) Guion de demo (5 min, PowerShell/Windows)

**Prerrequisitos:** dependencias instaladas desde `agente-resorte/requirements.txt`. La escala nunca se toma de un valor interno del agente.

### Comandos sintéticos (verificados)

```powershell
$tmp = "C:\Users\crowl\AppData\Local\Temp\opencode\demo4"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:PYTHONPATH = "C:\Users\crowl\agente-resorte-grupo4\agente-resorte"
Set-Location $tmp

# El px/m del generador es la verdad sintética, no una calibración real.
py "C:\Users\crowl\agente-resorte-grupo4\agente-resorte\generador_sintetico.py" --salida sintetico.mp4 --fps 30 --dur 6 --k 12 --m 0.2 --gamma 0.15 --A 0.05 --px-por-m 2000

py "C:\Users\crowl\agente-resorte-grupo4\agente-resorte\main.py" sintetico.mp4 --masa 0.2 --sigma-masa 0.01 --px-por-m 2000 --sigma-px-por-m 2 --salidas .
```

### Comandos con video real (placeholders)

```powershell
# Calculando la escala desde la regla:
py "C:\Users\crowl\agente-resorte-grupo4\agente-resorte\main.py" "ruta\al\video_real.mp4" --masa <kg> --sigma-masa <kg> --masa-resorte <kg> --sigma-masa-resorte <kg> --regla-m <m> --sigma-regla-m <m> --sigma-click-px <px> --salidas .

# O con escala declarada por el experimentador:
py "C:\Users\crowl\agente-resorte-grupo4\agente-resorte\main.py" "ruta\al\video_real.mp4" --masa <kg> --sigma-masa <kg> --px-por-m <px/m> --sigma-px-por-m <px/m> --salidas .
```

Si la validación devuelve advertencias, agregar `--confirmar-calibracion-advertencias` sólo después de revisarlas. `--px-por-m` y `--regla-m` son mutuamente excluyentes.

### Verificación automatizada

```powershell
Set-Location "C:\Users\crowl\agente-resorte-grupo4\agente-resorte"
.\venv\Scripts\python.exe -m unittest discover -s tests -q
.\venv\Scripts\python.exe -m py_compile ajuste.py app.py calibracion.py main.py señal.py
```

**Qué mostrar en pantalla:** generación sintética y verdad conocida; tablas `_px.csv`/`_m.csv`; sección de calibración del informe con puntos, longitudes, sigma y validación; ajuste amortiguado y `χ²`; máximos y energías; crudo vs filtrado; limitaciones.

## 7) Preguntas probables del asistente + respuestas honestas

| Pregunta | Respuesta |
|---|---|
| **¿Por qué esa técnica de tracking?** | HSV + contornos externos + mayor área + momentos. Simple, offline y sin pesos extra; no usa YOLO. |
| **¿Cómo se obtiene la incerteza?** | Tracking: `1/√12 px`. Escala: `√2·σ_click` y `σ_longitud`, propagadas a `σ_s`. FPS LED: dispersión/√n + cuantización. Ajuste: covarianza de lmfit → `correlated_values`. `k` estático: recta, `σ_g` y `σ_elongacion`. `σ_s/s` se aplica después como sistemática común a posiciones, amplitudes y energías. |
| **¿La escala del Grupo 8 la usa el agente por defecto?** | No. `2262.44 px/m` es la escala declarada por el Grupo 8 y se usó en el reanálisis como dato ingresado. No hay valor predeterminado para videos reales. |
| **¿Por qué `T` y `k` no cambian con la escala?** | Porque dependen de tiempos y masas. La escala cambia posiciones, amplitudes, velocidades y energías; numéricamente se verificó `T` y `k` idénticos para `2262.44` y `2000 px/m`. |
| **¿Por qué las energías cambian más que la amplitud?** | `Ec∝v²` y `v∝1/s`, mientras `Ep∝x²∝1/s²`. Al pasar de `2262.44` a `2000 px/m`, `A` crece `1.13122×` y la energía `1.27966×`, que es `1.13122²`. |
| **¿Qué pasa si el fps declarado es falso?** | Sin LED ni `--fps-real`, se marca como sin verificar. Con LED, `t=t_decl·fps_decl/fps_uso` y se propaga `σ_fps`. La corrida real aún no tiene LED verificado. |
| **¿Qué limitaciones tiene?** | No hay videos originales; `σ_s/s=1 %` fue supuesto; FPS sin verificar; un solo registro; definiciones de amplitud y amortiguamiento distintas; sin diagramas de cuerpo libre; detección por color vulnerable a oclusiones y fondos del mismo color. |
| **¿Cómo sabe que es MAS amortiguado?** | Ajusta el modelo explícito y chequea `ω0²=ω²+γ²`; compara `T` con/sin masa efectiva si hay `k` estático. |
| **¿Por qué `m_resorte/3`?** | Corrección teórica estándar para la masa distribuida del resorte; se usa en `cantidades()`. |

## 8) Lista de lo que no pude verificar

- **Videos reales originales:** ninguno en el checkout; no se puede repetir tracking ni calibración visual.
- **Incerteza de escala experimental:** `σ_s/s=1 %` fue asumida para la auditoría, no declarada por el experimentador.
- **FPS reales:** no hay video de LED/cronómetro para la corrida analizada.
- **Repeticiones:** no hay 5/10/20 videos independientes procesados en la corrida reanalizada.
- **`σx,σy` del Grupo 8:** columnas vacías en su tabla.
- **Diagramas de cuerpo libre:** no existen archivos.
- **Energía elástica aislada del Grupo 8:** no está en los entregables.
- **Comparación ciega:** la comparación usa la misma trayectoria y la escala declarada; no es un experimento independiente.

## Verificación final

El documento autoritativo del estado actual es `INFORME_ESTADO_2026-11-28.md`. Antes de cerrar el proyecto deben completarse los puntos de la sección 8 de ese informe y ejecutarse nuevamente `unittest`, `py_compile` y la regeneración de `resultados.json`/`informe.md` desde una calibración documentada.
