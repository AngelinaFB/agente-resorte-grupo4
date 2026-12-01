# Auditoría Etapa 3 — Procesamiento y física

**Repositorio:** `C:\Users\crowl\agente-resorte-grupo4`  
**Commit inspeccionado:** `1bb25ac` (`main`)  
**Método:** inspección estática de código. No se ejecutó ningún análisis de video, no se reprocesaron videos y no se modificó código ni parámetros.  
**Leyenda:** *Confirmado* = verificado en el código; *inferido* = interpretación directa de una operación implementada; *no implementado / no determinado* = no se encontró código que lo haga.

Este informe continúa las Etapas 1 y 2. El objetivo es documentar, con trazabilidad a archivo y línea, cómo el video se transforma en posiciones, señales, parámetros del modelo y energías.

---

## 0. Resumen ejecutivo

La cadena real, verificada en `main.py:596-902`, es:

```text
video
  -> tracking (px, t)
  -> calibración espacial (px -> m)
  -> elección del eje (x o y)
  -> relleno de huecos solo para señales/gráficos
  -> recorte del tramo
  -> ajuste del modelo sobre posiciones SIN filtrar y SIN rellenar
  -> señales filtradas (x, v, a) para gráficos, cruces y energías
  -> magnitudes y energías
  -> JSON / informe
```

Hallazgos centrales:

1. **El ajuste no usa la señal filtrada.** El ajuste recibe `x_fit = x[mascara]` con los cuadros originales y descarta los `NaN`; la interpolación (`x_rec`) y el filtro Savitzky-Golay (`procesar`) se usan para gráficos, período por cruces y energías (`main.py:650, 681-690, 701, 742`).
2. **El modelo implementado es exactamente** `x(t) = A·exp(-γt)·cos(ωt+φ) + C` (`ajuste.py:10-12`).
3. **`T = 2π/ω`** con la `ω` amortiguada del ajuste. La frecuencia angular natural no se ajusta: se deriva como `ω0² = ω² + γ²` (`ajuste.py:77-88`).
4. **`k` no es `m_ef·ω²`.** Se implementa `k = (m + m_r/3)·(ω² + γ²)`; es decir, `k = m_ef·ω0²` (`ajuste.py:80-86`).
5. **La frecuencia ordinaria `f` no se guarda en los resultados.** Solo se deriva en el chat como `f = 1/T` (`app.py:1672-1680`).
6. **El inicio del tramo no detecta la liberación física.** Detecta el comienzo de una oscilación sostenida mediante la envolvente de la componente oscilatoria (`señal.py:47-134`); la liberación real, el inicio de la manipulación y el primer extremo no se detectan.
7. **El tracking no tiene re-identificación ni modelo de oclusión.** El modo “punto” prioriza flujo óptico; la plantilla solo se usa si el flujo nunca pudo inicializarse. El modo MOG2 elige el contorno móvil más cercano al anterior. No hay Kalman, Hungarian ni verificación de identidad (`tracking.py:257-386`).
8. **No hay manejo de rotación, distorsión de lente, píxeles no cuadrados ni FPS variable por marcas de tiempo.** El tiempo es `i/fps` (`tracking.py:381`), con `fps` declarado o corregido globalmente (`main.py:628-641`).
9. **Las energías son mecánicas alrededor de `C`:** `Ec = ½m_ef v²`, `Ep = ½k(x-C)²`, `Et = Ec+Ep`. No hay término gravitatorio separado ni trabajo externo (`ajuste.py:150-170`).
10. **La extensión estática `x_eq = m·g/k` es una predicción**, no una medición del video; se usa como aviso/comparación (`calidad.py:63-65`; `main.py:735-739, 1291-1297`).

---

## 1. Lectura del video, tiempos y metadatos

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | Ruta del video; opcionalmente `punto_inicial=(x_px,y_px)` y `desde_s`; callback de progreso/previsualización. La UI entrega videos y punto marcado por el usuario (`app.py:3139-3201, 3228-3298`). |
| **Operación** | Abrir con OpenCV, leer FPS y cantidad de cuadros, posicionarse en el cuadro inicial, leer secuencialmente, convertir a gris, registrar tiempo por índice y guardar CSV/JSON. |
| **Algoritmo / fórmula** | `i` comienza en `primer_indice = round(desde_s·fps)`; cada fila usa `t_s = i/fps`. No se usan marcas de tiempo (`CAP_PROP_POS_MSEC`) en el tracking. |
| **Variables** | `fps` declarado, `total_frames`, `i`, `desde_s`, `primer_indice`, `t_s`, `ancho`, `alto`, `punto_inicial`. |
| **Resultado** | Tabla `(N,5)`: `t_s, x_px, y_px, sx_px, sy_px`; `NaN` donde no hay detección. JSON con FPS declarado, cuadros totales, tamaño de cuadro, punto inicial, instante, `desde_s`, método y resumen. |
| **Limitaciones** | No hay detección de FPS variable ni uso de PTS reales; no hay corrección de rotación/orientación; no se verifica que el fps declarado sea correcto salvo la corrección externa con LED/valor manual; una falla de decodificación termina el bucle silenciosamente; `desde_s` se redondea a cuadro. |
| **Archivo y función** | `agente-resorte/tracking.py:trackear` (`193-460`), especialmente `209-234`, `257-260`, `373-386`, `408-450`; `main.py:preanalizar_video` (`578-593`); `main.py:analizar_desde_preanalisis` (`615-641`). |

### 1.1 Apertura y metadatos

`trackear` abre el video con `cv2.VideoCapture` y exige un FPS finito y positivo (`tracking.py:209-214`). Lee `CAP_PROP_FRAME_COUNT`, `CAP_PROP_FRAME_WIDTH` y `CAP_PROP_FRAME_HEIGHT` (`tracking.py:215, 231-232`). Si `total_frames` es desconocido (`0`), sigue leyendo hasta el final y usa un intervalo de progreso alternativo (`tracking.py:233, 403-404`).

El punto de inicio puede ser un clic del usuario. Si `desde_s > 0`, se exige un `punto_inicial`, se posiciona el video con `CAP_PROP_POS_FRAMES` y se empieza en `primer_indice` (`tracking.py:216-230`). El modo MOG2 no puede comenzar en un cuadro posterior al primero porque no tiene punto inicial (`tracking.py:226-228`).

El tiempo es nominal, no una marca de tiempo del contenedor:

```text
cuadro leído i  ->  t_s = i / fps_declarado
desde_s         ->  primer_indice = round(desde_s * fps_declarado)
```

Por eso, si `desde_s` no cae exactamente en un cuadro, el instante real de comienzo es `primer_indice/fps`, no necesariamente `desde_s`. El JSON guarda `instante_punto_s` y `desde_s` como `primer_indice/fps` (`tracking.py:443-446`).

### 1.2 JSON de metadatos

El JSON generado junto al CSV contiene (`tracking.py:431-450`):

- `version_formato`, `archivo_csv`, `video`, `archivo_video`;
- `fps_declarado`, `cuadros_totales`, `tamano_cuadro_px`;
- `punto_inicial_px`, `instante_punto_s`, `desde_s`;
- `metodo`, `columnas`;
- `resumen` del tracking.

El resumen tiene `cuadros`, `detectados`, `perdidos`, `saltos_descartados`, `frames_con_multiples_candidatos`, `cuadros_con_flujo`, `cuadros_con_plantilla`, `redetecciones` y `metodo` (`tracking.py:414-427`).

### 1.3 FPS usado en el análisis

`main.analizar_desde_preanalisis` determina el FPS de uso con esta prioridad (`main.py:628-637`):

1. FPS medido con LED: `a.fps_led` y `a.fps_sigma`;
2. FPS informado a mano: `a.fps_real`, con `σ=0`;
3. FPS declarado por el video: sin verificación.

Luego reescala todos los tiempos:

```text
t_uso = t_declarado * (fps_declarado / fps_uso)       (main.py:639-641)
```

Si existe `σ_fps`, se construye un factor común `corr = 1 ± σ_fps/fps_uso` y se aplica a `ω` y `γ`; por lo tanto también afecta `k` a través de `ω²+γ²` (`main.py:722-730`). Esto es una corrección global de escala temporal, no una corrección por cuadro.

### 1.4 Lo que no se hace en esta etapa

- No se leen marcas de tiempo por cuadro para construir `t`.
- No se detectan cuadros repetidos o saltados.
- No se corrige rotación automática del video.
- No se valida que el FPS declarado sea el real salvo que el usuario aporte LED o `--fps-real`.
- No se guarda un mapa de confianza temporal por cuadro; solo el resumen agregado.

---

## 2. Calibración espacial: píxeles a metros

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | Dos puntos `p1`, `p2` en píxeles y una longitud física `L`; o una escala directa en `px/m`. Incertidumbres: `σ_click` por punto y `σ_L`; opcionalmente etiquetas de regla. |
| **Operación** | Calcular distancia en píxeles, dividir por la longitud física, validar la escala, convertir toda la trayectoria a metros y propagar la incertidumbre de escala como factor sistemático común. |
| **Algoritmo / fórmula** | `s = d_px/L`, con `d_px = hypot(p2-p1)`; `σ_s/s = sqrt((σ_d/d)² + (σ_L/L)²)`, `σ_d = √2·σ_click`. Conversión: `x_m=(x_px-x0)/s`, `y_m=-(y_px-y0)/s`; `σ_x,m=σ_x,px/s`. |
| **Variables** | `s` en px/m, `σ_s`, `d_px`, `L`, `σ_click`, `σ_L`, `x0`, `y0`, `x_px`, `y_px`, `σ_x,px`. |
| **Resultado** | Objeto de escala con valor, incertidumbre, metadatos y validación; CSV en metros con `t_s, x_m, y_m, sx_m, sy_m`. La escala se guarda con origen, fórmula, puntos, distancia, longitud, σ y validación (`calibracion.py:374-392`). |
| **Limitaciones** | Se asume una única escala isotrópica y planar para todo el video; no hay corrección de distorsión de lente, perspectiva, rotación ni píxeles no cuadrados. El origen es la media de la trayectoria, no un punto físico fijo. La escala se calcula normalmente con el primer video y se aplica a todos. |
| **Archivo y función** | `agente-resorte/calibracion.py:escala_px_por_m` (`341-392`), `escala_desde_valor` (`395-423`), `escala_desde_etiquetas` (`426-453`), `a_metros` (`485-504`); `main.py:preparar_escala` (`334-366`), `correccion_escala` (`40-50`), `analizar_desde_preanalisis` (`639-649, 732-734`). |

### 2.1 Cálculo y validación

La escala se calcula con:

```text
s = d_px / L
σ_s = s * sqrt( (√2·σ_click / d_px)² + (σ_L / L)² )
```

La distancia se obtiene con `math.hypot` (`calibracion.py:353`). La incertidumbre de distancia usa `sqrt(2)*σ_click` porque hay dos clics (`calibracion.py:354-355`). La validación puede bloquear o pedir confirmación según errores/advertencias (`calibracion.py:365-372`; Etapa 2 documenta los umbrales).

La conversión a metros está en `a_metros` (`calibracion.py:485-504`):

```text
x0 = mean(x_px)          (si no se pasa x0_px)
y0 = mean(y_px)          (si no se pasa y0_px)
x_m =  (x_px - x0) / s
y_m = -(y_px - y0) / s
sx_m = sx_px / s
sy_m = sy_px / s
```

En el pipeline, `main` llama `a_metros(px_csv, m_csv, escala[0], escala[1])` sin `x0_px` ni `y0_px` (`main.py:639`), por lo que **el origen es la media de toda la trayectoria**, no el equilibrio físico ni el punto de liberación. Esto es importante para interpretar `A` y `C`: `C` absorbe el desplazamiento respecto de esa media. El signo de `y` se invierte para usar un eje vertical positivo hacia arriba; `x` no se invierte.

La elección del eje es automática por defecto:

```text
eje = "y" si std(y_m) > std(x_m) sino "x"       (main.py:642-648)
```

La comparación usa la dispersión de toda la trayectoria, antes del recorte; por eso un movimiento de mano o una deriva pueden influir en la elección.

### 2.2 Propagación de la escala

`correccion_escala(escala)` crea el factor común `ufloat(1, σ_s/s)` (`main.py:40-50`). Ese factor:

- se aplica a `A` y `C` después del ajuste (`main.py:731-734`);
- se aplica a las series `x`, `v` y `C` dentro de `energias` (`main.py:745-746`; `ajuste.py:150-170`);
- **no** se aplica a `T`, `ω`, `γ` ni `k`, porque esos parámetros no dependen de la escala espacial.

La incertidumbre sistemática de escala sí afecta posiciones, amplitudes, velocidades y energías. El JSON lo declara explícitamente (`main.py:83-91`).

### 2.3 Ejemplo aritmético de escala (no experimental)

Con `d_px = 1200 px`, `L = 0.300 m`, `σ_click = 1 px` y `σ_L = 0.001 m`:

```text
s = 1200 / 0.300 = 4000 px/m
σ_s/s = sqrt((1.4142/1200)² + (0.001/0.300)²) ≈ 0.003536
σ_s ≈ 4000 · 0.003536 ≈ 14.1 px/m
```

Es un ejemplo de consistencia dimensional; no es un resultado del experimento.

### 2.4 Lo que no se hace en esta etapa

- No se corrige distorsión de lente.
- No se estima una homografía ni una perspectiva.
- No se usan escalas separadas para `x` e `y`.
- No se corrige rotación del plano.
- No se actualiza la escala entre videos; se calcula una vez y se reutiliza.

---

## 3. Seguimiento de la masa

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | Cuadros del video en escala de grises. Modo “punto”: `punto_inicial` marcado por el usuario. Modo MOG2: sin punto inicial. |
| **Operación** | Identificar la masa en el primer cuadro y asociarla cuadro a cuadro; detectar pérdidas; en el modo punto usar flujo óptico local y, solo como respaldo inicial, plantilla; en MOG2 usar sustracción de fondo y el contorno móvil más cercano. |
| **Algoritmo / fórmula** | Punto: `goodFeaturesToTrack` alrededor del clic + ancla; `calcOpticalFlowPyrLK` con ventana 31, 3 niveles, 30 iteraciones/0.01; ida-vuelta ≤2 px; error ≤40; mediana robusta; σ = mediana de desviaciones/√N con piso 0.29 px. MOG2: historial 250, `varThreshold=16`, sin sombras; apertura/cierre 5×5; áreas 80–600000 px²; hasta 5 contornos; centroide relleno; asociación al más cercano. |
| **Variables** | `punto_inicial`, `puntos_opticos`, `previo`, `flujo_pos`, `plantilla_ref`, `plantilla_act`, `saltos`, `perdidos_seguidos`, `sigma`, contornos, centroides, `x_y`. |
| **Resultado** | Una posición `(x_px,y_px)` por cuadro, o `NaN` si no se detectó; `σ_x=σ_y` por cuadro; resumen con detectados, perdidos, saltos descartados, múltiples candidatos, uso de flujo/plantilla y “redetecciones”. |
| **Limitaciones** | No hay identificación por apariencia/clase; no hay modelo de oclusión; no hay múltiples hipótesis; no hay re-identificación después de una pérdida si el flujo ya había sido confiable; la plantilla puede engancharse al fondo; el modo MOG2 confunde movimiento con masa y puede cambiar de objeto; no se mide incertidumbre real de MOG2 (usa 0.29 px fijo). |
| **Archivo y función** | `agente-resorte/tracking.py` constantes (`7-23`), contornos (`41-49`), centroide (`52-59`), puntos ópticos (`62-78`), plantilla (`81-129`), flujo (`132-183`), umbral de salto (`186-190`), bucle principal (`257-386`), resumen (`414-450`). |

### 3.1 Modos y decisión de método

```text
¿punto_inicial es None?
  sí  -> MOG2: detección de movimiento
  no  -> punto marcado: flujo óptico + plantilla de respaldo
```

El método se informa como `"punto seleccionado (flujo óptico + plantilla)"` o `"MOG2 (detección de movimiento)"` (`tracking.py:423-426`). La etiqueta “+ plantilla” no significa que la plantilla se use siempre: en la práctica se prioriza el flujo y la plantilla queda como respaldo si el flujo nunca se inicializó (`tracking.py:323-336`).

### 3.2 Identificación inicial

- **Modo punto:** el usuario marca la masa en un cuadro. El punto se valida dentro del cuadro (`tracking.py:267-276`). Se inicializan rasgos visuales en un radio de 18 px alrededor del clic, más el clic como ancla (`tracking.py:62-78`). Se guarda un parche de referencia de radio 24 px (`tracking.py:279-280`).
- **Modo MOG2:** no hay clic. En el primer cuadro se elige el contorno móvil de mayor área (`tracking.py:356-357`). Por lo tanto, la “identificación” inicial es solo “el objeto móvil más grande”; no hay verificación de que sea la masa.

### 3.3 Detección y asociación en modo punto

Por cada cuadro:

1. Se calcula flujo óptico desde el cuadro gris anterior al actual usando los rasgos guardados (`tracking.py:282-284`).
2. Se hace flujo ida-vuelta para descartar correspondencias inconsistentes: error de retorno ≤2 px (`tracking.py:142-157`).
3. Se descartan puntos con error de flujo >40 y fuera del cuadro (`tracking.py:158-164`).
4. Se toma la mediana de los desplazamientos válidos; luego se descartan desviaciones mayores que `max(2.5, 3·mediana)` (`tracking.py:168-176`).
5. La posición nueva es `flujo_pos = previo + mediana_del_desplazamiento` (`tracking.py:285-293`).
6. La incertidumbre es `σ = mediana(desviaciones)/√N`, con piso `SIGMA_PX=0.29` (`tracking.py:180-181, 380-381`).

La asociación no es una asignación global de objetos: es un desplazamiento local robusto de un conjunto de rasgos que se arrastra desde el punto inicial. No hay verificación de que el parche siga siendo la masa.

**Plantilla:**

- Se busca con `matchTemplate` y `TM_CCOEFF_NORMED` en una ventana alrededor de la última posición; radio `clip(2.5·último_salto+40, 60, 180)` y, tras 3 pérdidas, al menos 120 px (`tracking.py:294-309`).
- Se compara la plantilla de referencia y la plantilla activa; se acepta la mejor coincidencia con score ≥0.55 (`tracking.py:300-309`).
- Se actualiza la plantilla activa cada 30 cuadros si el score ≥0.85 y hay coherencia con el flujo o no hay flujo (`tracking.py:316-322`).
- **El flujo tiene prioridad.** Si hay `flujo_pos`, se usa esa posición aunque la plantilla haya coincidido. Si la plantilla coincide pero no es coherente con el flujo (distancia >8 px), se incrementa `redetectados`, pero **no se reemplaza** la posición del flujo (`tracking.py:326-331`).
- La plantilla solo se usa como posición de salida si `usar_plantilla and not flujo_confiable` (`tracking.py:332-339`). Es decir, solo cuando el flujo nunca pudo inicializarse.

Por eso el contador `redetecciones` no debe interpretarse como “recuperaciones exitosas”: en el caso típico cuenta discrepancias plantilla-flujo, no cambios de posición.

### 3.4 Detección y asociación en modo MOG2

Por cada cuadro:

1. `bgsub.apply(frame)`; apertura y cierre morfológico 5×5 (`tracking.py:41-46`).
2. Contornos externos con área entre 80 y 600000 px² (`tracking.py:47-49`).
3. Hasta 5 contornos mayores; centroide del contorno relleno (`tracking.py:349-355`; `52-59`).
4. Primer cuadro: se elige el mayor (`tracking.py:356-357`).
5. Cuadros siguientes: se elige el centroide más cercano a `previo` (`tracking.py:358-364`).
6. Se acepta solo si el salto es menor que un umbral adaptativo: 60 px hasta tener 5 saltos aceptados; luego `max(8, 4·mediana(últimos 15 saltos))` (`tracking.py:365-371`; `186-190`).
7. Si el salto es demasiado grande, se descarta y se cuenta `saltos_descartados` (`tracking.py:370-371`).

`frames_con_multiples_candidatos` cuenta cuadros con más de un contorno móvil **antes** de limitar a los 5 mayores (`tracking.py:346-347`). No hay un costo que combine área, velocidad y apariencia; el criterio es solo distancia al centroide anterior.

### 3.5 Pérdidas, oclusiones y recuperación

- Una pérdida se representa como `NaN` en la fila (`tracking.py:384-386`), no como una posición interpolada.
- `perdidos_seguidos` incrementa en cada `NaN` y se reinicia al detectar (`tracking.py:383-386`).
- **Modo punto:** si el flujo falla, `x_y=None`. La plantilla se evalúa, pero solo se usa si el flujo nunca fue confiable. Si el flujo ya había sido confiable, la plantilla no reemplaza la posición. En el cuadro siguiente se intenta flujo desde el último cuadro gris válido y los últimos rasgos; si ese flujo funciona, la posición “salta” al cuadro actual. Si no, se acumulan pérdidas. No se reinicializan los rasgos desde la plantilla después de una pérdida una vez que el flujo fue confiable (`tracking.py:323-343`).
- **Modo MOG2:** si no hay contornos o el salto se descarta, hay `NaN`; al cuadro siguiente se vuelve a buscar el contorno más cercano a la última posición aceptada. Puede recuperarse si el objeto vuelve a ser el contorno móvil más cercano, pero no hay re-identificación.
- **No hay detección explícita de oclusión.** No hay modelo de oclusión, ni comparación de apariencia, ni múltiples hipótesis, ni filtro de Kalman.

### 3.6 Detección vs. identificación correcta

- **Detección:** el código encuentra *algún* contorno/desplazamiento y produce una coordenada.
- **Identificación correcta:** que esa coordenada corresponda a la masa.

El código no tiene un verificador de identidad. En modo punto, la identidad se apoya en el clic inicial y en rasgos locales; en MOG2, en “movimiento + cercanía al cuadro anterior”. Por eso un cuadro `detectado` puede estar asociado al objeto equivocado, y el resumen no permite distinguirlo sin inspección visual.

### 3.7 Resumen exportado

El resumen (`tracking.py:414-427`) y el JSON (`tracking.py:431-450`) permiten auditar:

- `cuadros`, `detectados`, `perdidos`;
- `saltos_descartados`;
- `frames_con_multiples_candidatos`;
- `cuadros_con_flujo`, `cuadros_con_plantilla`;
- `redetecciones` (con la salvedad anterior);
- `metodo`.

No se exporta una trayectoria de “segunda opción” ni puntajes de confianza por cuadro.

---

## 4. Construcción de señales: posición, velocidad y aceleración

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | `t`, `x` seleccionada (`x_m` o `y_m`), `σ_x`; ventana de filtro `a.ventana` (UI fija 11). |
| **Operación** | Rellenar `NaN` para señales/gráficos, calcular derivadas crudas y filtradas, comparar crudo contra filtrado; el ajuste usa la posición original sin filtrar. |
| **Algoritmo / fórmula** | `x_rell = interp_lineal(t, x)`; crudo: `v_c = np.gradient(x,t)`, `a_c = np.gradient(v_c,t)`; filtrado: `x_f = savgol(x, 11, 3)`, `v_f = savgol(np.gradient(x_f,t), 11, 3)`, `a_f = savgol(np.gradient(v_f,t), 11, 3)`. |
| **Variables** | `t`, `x`, `x_rell`, `v_c`, `a_c`, `x_f`, `v_f`, `a_f`, `ventana`, `orden`, `σ_x`. |
| **Resultado** | Diccionario con señales crudas y filtradas; RMS de diferencia crudo-filtrado; gráficos. Las energías usan `x_f` y `v_f`; el ajuste usa `x` original. |
| **Limitaciones** | `np.gradient` es una diferencia finita (no una derivada analítica); en los bordes usa fórmulas de menor orden. El Savitzky-Golay introduce efecto de borde y suaviza picos. La interpolación lineal rellena huecos, incluso con extrapolación constante en los extremos. No se propaga σ_x a σ_v ni σ_a en el pipeline. |
| **Archivo y función** | `agente-resorte/señal.py:rellenar_nan` (`14-20`), `derivar` (`142-144`), `filtrar` (`147-150`), `procesar` (`153-161`), `comparar_crudo_filtrado` (`171-189`), `incerteza_cruda` (`164-168`, solo `__main__`); `main.py:650, 681-690, 742, 817-818`. |

### 4.1 Relleno de huecos

`rellenar_nan` interpola linealmente los `NaN` usando los tiempos válidos (`señal.py:14-20`):

```text
x_rell[NaN] = interp(t[NaN], t[no_NaN], x[no_NaN])
```

Si hay `NaN` al principio o al final, `np.interp` devuelve el valor válido más cercano (extrapolación constante). El número de cuadros rellenados se guarda en `n_rellenados` (`main.py:650, 873`).

**Importante:** el ajuste no usa `x_rell`. En `main`:

```text
t_rec, x_rec, sx_rec = t[mascara], x_rell[mascara], sx[mascara]   (señales/gráficos)
x_fit = x[mascara]                                               (ajuste)
valido = isfinite(x_fit) & isfinite(sx_rec) & (sx_rec > 0)
t_fit, x_fit, sx_fit = t_rec[valido], x_fit[valido], sx_rec[valido]
```

(`main.py:681-690`). La interpolación se usa para `procesar`, cruces por cero, gráficos y energías; el ajuste descarta los cuadros faltantes. El informe lo declara (`main.py:1301-1303`).

### 4.2 Derivadas y filtro

`procesar` implementa dos ramas (`señal.py:153-161`):

```text
Crudo:
  v_c = np.gradient(x, t)
  a_c = np.gradient(v_c, t)

Filtrado:
  x_f = savgol_filter(x, ventana, 3)
  v_f = savgol_filter(np.gradient(x_f, t), ventana, 3)
  a_f = savgol_filter(np.gradient(v_f, t), ventana, 3)
```

`derivar` usa `np.gradient`, que para tiempos no uniformes usa diferencias centrales y fórmulas de borde (`señal.py:142-144`). `filtrar` fuerza una ventana impar y no mayor que la longitud disponible (`señal.py:147-150`). En la UI, `ventana` está fija en 11 y no se expone como control (Etapa 2: `app.py:3845-3850`); en CLI puede cambiarse.

### 4.3 Qué se usa para qué

| Uso | Señal | Consecuencia |
|---|---|---|
| Ajuste del modelo | `x_fit` original, sin filtrar, sin rellenar | El ajuste no suaviza los datos ni inventa puntos en huecos. |
| Período por cruces | `r["x_f"]` filtrada, sobre `t_rec` (con relleno) | Los cruces pueden usar puntos interpolados. |
| Energías | `r["x_f"]`, `r["v_f"]` filtradas, sobre `t_rec` | `Ec`, `Ep`, `Et` incluyen el suavizado y la interpolación. |
| Gráficos | Crudo y filtrado | Permiten comparar. |
| Incertidumbre de `v` y `a` | No se usa en el pipeline | `incerteza_cruda` existe, pero solo se llama en el `__main__` de `señal.py` (`señal.py:209-219`). |

**Discrepancia de redacción:** el texto del informe dice que “la interpolación se reserva para los gráficos” (`main.py:1301-1303`), pero el código también usa `x_rec` (con relleno) para `procesar`, y por lo tanto para el período por cruces y las energías (`main.py:681, 742, 824`). La afirmación correcta es: *el ajuste no usa interpolación; las señales, cruces y energías sí pueden usarla*.

### 4.4 Comparación crudo vs. filtrado

`comparar_crudo_filtrado` calcula el RMS de la diferencia entre señal cruda y filtrada para `x`, `v` y `a` (`señal.py:171-189`). Además:

- multiplica por `corr_escala` si existe, porque `x`, `v` y `a` escalan con la calibración espacial;
- multiplica `v` por `corr_v` y `a` por `corr_v²`, porque `v = Δx/Δt` y `a = Δ²x/Δt²` dependen del FPS.

Este RMS no es una incertidumbre: es una medida de cuánto mueve el filtro a cada señal. En el informe se agrega `RMS a / a_max del ajuste` (`main.py:817-818`).

### 4.5 Diagrama de señales

```text
x original ──┬─> ajuste (solo válidos, t-inicio)
             ├─> rellenar_nan ─> x_rec ─> procesar ─> x_f, v_f, a_f
             │                                      ├─> cruces T
             │                                      ├─> energías
             │                                      └─> gráficos
             └─> gráfico crudo vs filtrado
```

---

## 5. Selección del tramo

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | `t`, `x_rell`; opciones `inicio` manual, `recorte_auto`, `fin`; ventana `ventana_inicio=0.5 s` y umbral `0.15`. |
| **Operación** | Estimar la frecuencia dominante del tramo final, filtrar la componente oscilatoria, calcular su envolvente, buscar el primer tramo sostenido por encima del 15 % de la amplitud final y recortar. |
| **Algoritmo / fórmula** | FFT con ventana de Hann en el último 30 %; banda 0.2–5 Hz; Butterworth pasa-banda de orden 4; `|Hilbert|`; media móvil causal de `ventana_s`; umbral `0.15·percentil90(envolvente[-final:])`; primera corrida de `n_ventana` cuadros por encima; compensación de media ventana. |
| **Variables** | `inicio_auto`, `inicio_manual`, `fin`, `inicio`, `mascara`, `n_ventana`, `frecuencia`, `envolvente`, `amp_final`, `limite`, `inicio_sin_compensar`, `compensacion`. |
| **Resultado** | `inicio_s`, `fin_s`, `mascara`, `inicio_info` con método, frecuencia, amplitud final, umbral, motivo y si empezó en `t0`. |
| **Limitaciones** | No detecta la liberación física; detecta el inicio de oscilación sostenida. Puede incluir un prefijo previo a la liberación o recortar parte del primer ciclo. No detecta el primer extremo. No hay detector de manipulación. La compensación de media ventana es una heurística. |
| **Archivo y función** | `agente-resorte/señal.py:_frecuencia_dominante` (`23-44`), `detectar_inicio_detalle` (`47-134`), `detectar_inicio` (`137-139`); `main.py:analizar_desde_preanalisis` (`652-690`), ajuste con `t-inicio` (`699-701`). |

### 5.1 Qué significa cada “inicio”

| Concepto físico | ¿Se detecta? | Implementación |
|---|---|---|
| Inicio de la manipulación de la masa | **No** | No hay detector; la mano puede estar en el video y no se modela. |
| Liberación física | **No directamente** | Se aproxima con el inicio de oscilación sostenida; no hay evento de “soltar”. |
| Inicio del movimiento | **Parcial** | `detectar_inicio_detalle` busca el comienzo de la componente oscilatoria, no cualquier movimiento; el movimiento lento de mano se filtra. |
| Primer extremo | **No** | No se usa como inicio; el ajuste empieza antes o después según la heurística. |
| Inicio del tramo ajustado | **Sí** | `inicio` (manual/automático/sin recorte), luego `t_fit - inicio` hace `t=0` en el ajuste (`main.py:699-701`). |

### 5.2 Algoritmo de inicio automático

`detectar_inicio_detalle` (`señal.py:47-134`):

1. Requiere al menos 5 muestras y `dt` válido.
2. `n_ventana = max(5, round(ventana_s/dt))`, limitado a la longitud.
3. Estima la frecuencia dominante con el último 30 % del registro, quitando tendencia y aplicando Hann (`señal.py:23-44`). La banda de búsqueda es 0.2 Hz a `min(5 Hz, 0.45/dt)`.
4. Filtra `x` con un Butterworth pasa-banda de orden 4; la banda es `[max(0.12, 0.55f), min(0.98·Nyquist, 1.8f)]` (`señal.py:85-94`).
5. Calcula la envolvente con `|Hilbert|`.
6. Suaviza la envolvente con una media móvil causal de `n_ventana` (`señal.py:99-102`).
7. Calcula `amp_final` como percentil 90 de la envolvente en el último `max(n_ventana, 20 % de la longitud)` (`señal.py:103-105`).
8. Umbral `limite = 0.15·amp_final` (`señal.py:110-112`).
9. Busca la primera corrida de `n_ventana` cuadros consecutivos por encima del umbral (`señal.py:113-117`).
10. Si el inicio de la corrida es ≤0 o está a menos de `ventana_s` de `t0`, devuelve `t0` y marca `inicio_en_t0` (`señal.py:118-123`).
11. Si no, compensa el retardo de media ventana: `inicio = max(t0, t[inicio] - 0.5·ventana_s)` (`señal.py:124-132`).

La justificación está en el propio código: se busca una oscilación sostenida, no un pico aislado ni un desplazamiento lento (`señal.py:48-55, 83-84, 99-101`).

### 5.3 Recorte y validaciones

`main` calcula siempre `inicio_auto`; luego (`main.py:659-690`):

```text
si inicio manual:      inicio = inicio_manual
si no y recorte_auto:  inicio = inicio_auto
si no:                 inicio = t[0]
inicio = clip(inicio, t[0], t[-1])
fin = t[-1] si no se indicó; si se indicó, clip(fin, t[0], t[-1])
mascara = (t >= inicio) & (t <= fin)
```

Se exige:

- `fin > inicio`;
- al menos 20 cuadros en el tramo;
- al menos 20 cuadros con detección válida (`main.py:672-690`).

La UI usa el modo automático y no expone `--inicio` (Etapa 2; `app.py:4022-4026`); el CLI sí permite `--inicio` y `--sin-recorte`. El informe registra `inicio_auto`, `inicio` usado, fin, origen, motivo y si hubo ajuste manual (`main.py:852-859, 1300-1354`).

### 5.4 Consecuencia para el ajuste

El ajuste se hace con `t_fit - inicio` (`main.py:699-701`). Por lo tanto:

- `A` es la amplitud del modelo en el **inicio del tramo ajustado**, no necesariamente en la liberación física.
- `φ` es la fase en ese mismo instante.
- `C` es el centro del modelo en ese tramo.
- Si el inicio automático incluye un prefijo previo a la liberación, el modelo puede absorberlo como parte de la oscilación; si recorta el primer ciclo, `A` puede quedar subestimada.
- No hay garantía de que el primer extremo quede dentro del tramo.

### 5.5 Línea de tiempo

```text
t0            inicio_auto - compensación        primer extremo        fin
|---------------------|----------------------------|------------------|
   posible mano       inicio del tramo ajustado    oscilación         ...
                       (t=0 del ajuste)
```

No se detecta el instante de liberación; la línea anterior es conceptual, no una salida del código.

---

## 6. Ajuste del modelo físico

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | `t_fit` (desde `inicio`), `x_fit` original en metros, `sx_fit` en metros; masa y masa del resorte para las cantidades derivadas. |
| **Operación** | Ajustar por mínimos cuadrados ponderados una sinusoide amortiguada con offset; estimar un piso de ruido por MAD; repetir con pérdida robusta; calcular covarianza. |
| **Algoritmo / fórmula** | `x(t)=A·exp(-γt)·cos(ωt+φ)+C`. Semillas: `A=(max-min)/2`, `γ=0.05`, `ω=2π·f_FFT`, `φ=0`, `C=mean(x)`. Límites: `A≥0`, `γ≥0`; `ω`, `φ`, `C` libres. Pesos `1/sx`; luego `sx_eff=sqrt(sx²+σ_extra²)` y `least_squares` con `loss="soft_l1", f_scale=1.0`. |
| **Variables** | `A`, `γ`, `ω`, `φ`, `C`, `sx`, `sx_eff`, `σ_extra`, `res0`, `res`, `covar`, `redchi`, `rms_residuo`. |
| **Resultado** | `ModelResult` de lmfit con parámetros, covarianza, residuos, `best_fit`, `redchi_sin_piso`, `redchi_estandar`, `sigma_extra`, `rms_residuo`. |
| **Limitaciones** | Modelo lineal, viscoso, de una sola frecuencia, sin forzamiento, sin no linealidad, sin masa variable y sin términos de fricción seca. `ω` no tiene cota de positividad. No se configuran tolerancias, máximo de evaluaciones ni criterios de convergencia; no se reintenta con otras semillas. `C` no se fuerza a la posición de equilibrio física. |
| **Archivo y función** | `agente-resorte/ajuste.py:modelo` (`10-12`), `ajustar` (`15-66`), `parametros_con_incerteza` (`69-74`); `main.py:699-730`. |

### 6.1 Ecuación y significado de parámetros

```text
x(t) = A · exp(-γ·t) · cos(ω·t + φ) + C
```

| Parámetro | Significado implementado | Unidad | Límite / semilla |
|---|---|---|---|
| `A` | Amplitud de la envolvente en `t=0` (inicio del tramo ajustado) | m | `A≥0`; semilla mitad del rango |
| `γ` | Coeficiente de amortiguamiento exponencial | 1/s | `γ≥0`; semilla 0.05 |
| `ω` | Frecuencia angular **amortiguada** del coseno | rad/s | sin límite; semilla FFT |
| `φ` | Fase en `t=0` | rad | sin límite; semilla 0 |
| `C` | Offset de equilibrio del modelo | m | sin límite; semilla media |

`t` es el tiempo desde el inicio del tramo, no el tiempo absoluto del video (`main.py:701`). Por eso `A` y `φ` corresponden al inicio del tramo, no al instante de liberación.

### 6.2 Método de ajuste

`ajustar` (`ajuste.py:15-66`):

1. Filtra puntos no finitos y `sx<=0`; exige al menos 5 (`ajuste.py:26-29`).
2. Calcula `dt = median(diff(t))` y una semilla de `ω` con FFT de `x - mean(x)` (`ajuste.py:31-34`).
3. Crea parámetros con las semillas indicadas y pone `gamma.min=0`, `A.min=0` (`ajuste.py:36-40`).
4. Primera pasada: `modelo_obj.fit(x, p, t=t, weights=1/sx)` (`ajuste.py:42`).
5. Calcula el residual de la primera pasada y `σ_extra = 1.4826·MAD(residual)` (`ajuste.py:43-46`).
6. Construye `sx_eff = sqrt(sx² + σ_extra²)` (`ajuste.py:47`).
7. Segunda pasada con los valores de la primera, usando `weights=1/sx_eff`, `method="least_squares"` y `loss="soft_l1", f_scale=1.0` (`ajuste.py:49-57`).
8. Guarda `sigma_extra`, `rms_residuo`, `redchi_sin_piso` (primera pasada) y `redchi_estandar` calculado con `sx_eff` (`ajuste.py:58-65`).

La primera pasada usa el método por defecto de lmfit (no se especifica `method`). La segunda es explícitamente `least_squares` con pérdida robusta. No se configuran `ftol`, `xtol`, `gtol`, `max_nfev` ni un número máximo de reintentos; se usan los valores por defecto de lmfit/SciPy.

### 6.3 Piso de ruido y pesos

El peso de cada punto es `1/sx` en la primera pasada y `1/sx_eff` en la segunda. Si el tracking reporta `σ=0.29 px` pero el residual real es mayor, `σ_extra` evita que el χ² reducido quede artificialmente enorme (`ajuste.py:17-21, 43-47`).

Con pérdida robusta, `res.redchi` es el valor de la función objetivo `soft_l1`, no un χ² comparable. Por eso el código guarda:

- `redchi_sin_piso`: χ² reducido de la primera pasada con `sx`;
- `redchi_estandar`: `sum((residuo/sx_eff)²)/dof` de la segunda pasada (`ajuste.py:59-65`).

El valor que se reporta como `redchi` en el resultado es `redchi_estandar` (`main.py:865`). Los criterios de calidad “Aceptable” ya no usan χ² como criterio independiente (Etapa 2; `calidad.py:140-175`).

### 6.4 Incertidumbres y covarianza

`parametros_con_incerteza` usa `correlated_values(valores, res.covar)` (`ajuste.py:69-74`). Eso propaga la covarianza completa a `T`, `k`, energías y máximos. Si `res.covar is None`, `main` declara el ajuste singular y devuelve estado inválido (`main.py:702-720`). No se comprueba explícitamente `res.success` ni se examinan mensajes de convergencia.

### 6.5 Lo que el ajuste no hace

- No ajusta `ω0`; ajusta `ω` y deriva `ω0²=ω²+γ²`.
- No ajusta la masa ni `k`; `k` se calcula después con la masa ingresada.
- No fuerza `C=0` ni `C=x_eq`.
- No impone `ω>0`; `maximos` sí lanza error si `ω≤0` (`ajuste.py:183-184`), pero `cantidades` no.
- No modela fricción seca, resortes no lineales, forzamiento, masa variable ni acoplamientos.
- No usa la señal filtrada.
- No interpola huecos dentro del ajuste: los descarta.

### 6.6 Diagrama de flujo del ajuste

```text
t_fit, x_fit, sx_fit
        |
        v
  ajuste ponderado 1/sx  (semillas FFT, A>=0, gamma>=0)
        |
        v
  residual -> sigma_extra (MAD) -> sx_eff
        |
        v
  ajuste robusto least_squares soft_l1
        |
        +--> parametros + covarianza
        +--> redchi_estandar / rms_residuo / sigma_extra
```

---

## 7. Magnitudes físicas derivadas

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | Parámetros del ajuste con incertidumbre (`A, γ, ω, φ, C`), masa `m`, masa del resorte `m_r`, escala y FPS. |
| **Operación** | Derivar período, frecuencia angular, amortiguamiento, constantes elásticas, amplitud, offset, extensión estática esperada, ciclos, muestras por período, período por cruces y máximos analíticos. |
| **Algoritmo / fórmula** | `T=2π/ω`; `ω0²=ω²+γ²`; `k=(m+m_r/3)(ω²+γ²)`; `k_sin=m(ω²+γ²)`; `x_eq=m·g/k`; `f=1/T` solo en el chat; `maximos` a partir de la solución analítica. |
| **Variables** | `T`, `ω`, `γ`, `k`, `k_sin`, `A`, `C`, `φ`, `m`, `m_r`, `m_ef`, `x_eq`, `ciclos`, `muestras_T`, `T_cruces`. |
| **Resultado** | `resultado` con `T`, `omega`, `gamma`, `k`, `k_sin`, `A`, `C`, `phi`, `x_eq`, `ciclos`, `muestras_T`, `T_cruces`, `sigma_T_cruces`, `delta_T_cruces`, `maximos`, etc.; JSON con definiciones y unidades. |
| **Limitaciones** | `T` es el período amortiguado, no el período natural. `A` y `C` dependen de la escala y del inicio del tramo. `x_eq` es una predicción, no una medición. `f` no se guarda. `ω` no tiene cota de positividad. La masa efectiva solo entra en `k`, energías y `x_eq`; no en `T`, `ω` ni `γ`. |
| **Archivo y función** | `agente-resorte/ajuste.py:cantidades` (`77-88`), `maximos` (`173-217`); `main.py:721-741, 816-840, 861-890`; `calidad.py:extension_estatica` (`63-65`), `periodo_por_cruces` (`79-127`); `app.py:1672-1680` para `f=1/T`. |

### 7.1 Tabla de magnitudes

| Magnitud | Fórmula implementada | Unidad | Dónde se calcula / se guarda |
|---|---|---|---|
| Período `T` | `2π/ω` | s | `ajuste.py:83`; `resultado["T"]`; JSON `periodo` |
| Frecuencia angular `ω` | parámetro `omega` del ajuste | rad/s | `ajuste.py:79`; JSON `frecuencia_angular` |
| Frecuencia ordinaria `f` | `1/T` | Hz | Solo chat (`app.py:1672-1680`); no está en el JSON |
| Amortiguamiento `γ` | parámetro `gamma` | 1/s | `ajuste.py:84`; JSON `amortiguamiento` |
| Frecuencia natural `ω0` | `sqrt(ω²+γ²)` | rad/s | Derivada dentro de `cantidades`; no se guarda como campo |
| `k` con masa efectiva | `(m+m_r/3)(ω²+γ²)` | N/m | `ajuste.py:85`; JSON `constante_elastica_con_masa_efectiva` |
| `k` sin masa efectiva | `m(ω²+γ²)` | N/m | `ajuste.py:86`; JSON `constante_elastica_sin_masa_efectiva` |
| Amplitud `A` | parámetro `A` (escalado por `corr_escala`) | m | `ajuste.py:81`; `main.py:731-734, 864`; JSON `amplitud` |
| Offset `C` | parámetro `C` (escalado por `corr_escala`) | m | `main.py:734, 864`; JSON `posicion_de_equilibrio` |
| Fase `φ` | parámetro `phi` | rad | `ajuste.py:10-12`; JSON `fase_inicial` |
| Extensión estática esperada `x_eq` | `m·g/k` con `g=9.81±0.01` | m (se reporta cm) | `calidad.py:63-65`; `main.py:735-739, 1080-1081` |
| Ciclos observados | `(t_rec[-1]-t_rec[0])/T` | — | `main.py:819` |
| Cuadros por período | `T·fps_uso` | cuadros | `main.py:820` |
| Período por cruces | media de intervalos entre cruces ascendentes (o todos ×2) | s | `calidad.py:79-127`; `main.py:824-840` |
| Máximos de `x`, `v`, `a` | solución analítica del modelo | m, m/s, m/s² | `ajuste.py:173-217`; `main.py:816` |

### 7.2 Relaciones verificadas y no verificadas

- **Verificado:** `T=2π/ω` (`ajuste.py:83`).
- **Verificado:** `k=(m+m_r/3)(ω²+γ²)` (`ajuste.py:80-86`). No es `m_eff·ω²`; incluye `γ²`.
- **Verificado:** `k_sin=m(ω²+γ²)`.
- **Verificado:** `m_ef=m+m_r/3` (`ajuste.py:81`; `main.py:95-116`).
- **Verificado:** `x_eq=m·g/k` con `k` que incluye masa efectiva (`calidad.py:63-65`; `main.py:735`).
- **Verificado:** `f=1/T` solo se deriva en el chat; no se almacena (`app.py:1672-1680`).
- **No implementado:** `T0=2π/ω0` no se reporta; `ω0` no se ajusta.
- **No implementado:** cociente de amortiguamiento `ζ=γ/ω0`, factor de calidad `Q`, decremento logarítmico, ajuste de la envolvente.

### 7.3 Efecto de la escala y del FPS

| Magnitud | ¿Depende de la escala espacial? | ¿Depende del FPS? |
|---|---|---|
| `T`, `ω`, `γ` | No | Sí; `ω` y `γ` se multiplican por `corr` si hay `σ_fps`. |
| `k`, `k_sin` | No | Sí, vía `ω²+γ²`. |
| `A`, `C` | Sí; se multiplican por `corr_escala`. | No directamente. |
| `x_eq` | No directamente (usa masas y `k`). | Sí, porque `k` depende de `ω²+γ²`. |
| Energías | Sí; `x`, `v`, `C` se escalan. | Sí; `v` por `corr_v`, y `k` ya incluye FPS. |

### 7.4 Período por cruces

`periodo_por_cruces` (`calidad.py:79-127`):

- trabaja sobre `y = x_f - C`;
- busca cruces ascendentes `y<0 -> y>=0`;
- interpola el instante del cruce;
- calcula diferencias entre cruces;
- si hay menos de 2 cruces ascendentes, usa todos los cruces y duplica el intervalo;
- devuelve `T_s`, `sigma_T_s` (desvío estándar de los períodos, `ddof=1`), `N_ciclos`, períodos y cruces.

En `main`, se compara con `T` del ajuste:

```text
ΔT = T_cruces - T_ajuste
sem = sigma_T_cruces / sqrt(N)
umbral = max(3·sem, 0.001·T)
alerta = |ΔT| > umbral
```

(`main.py:824-840`). Es un chequeo independiente del ajuste, pero usa la señal filtrada y puede incluir puntos interpolados.

### 7.5 Máximos analíticos

`maximos(p)` (`ajuste.py:173-217`) calcula, sobre la solución ajustada:

- `envolvente(t)=A·exp(-γt)`;
- `R=sqrt(ω²+γ²)` para `|v|`;
- `S=ω²+γ²` para `|a|`;
- los tiempos del primer máximo con `t≥0` para `x`, `v` y `a`;
- posiciones relativas al equilibrio `C`.

Fórmulas de referencia:

```text
|x(t)-C| máximo cuando cos(ωt+φ)=±1
|v(t)| máximo = A·R·exp(-γt) en el ángulo adecuado
|a(t)| máximo = A·S·exp(-γt) en el ángulo adecuado
```

El código usa `atan2` para ubicar los ángulos de `v` y `a`, y aplica el signo del ciclo (`ajuste.py:192-205`). Los máximos son de la **solución ajustada**, no de los datos crudos. Si `ω≤0`, lanza error (`ajuste.py:183-184`).

### 7.6 Agregado de repeticiones

`agregado` (`main.py:948-985`) solo se usa con videos en estado `aceptable` (`main.py:988-993`). Agrega `T`, `ω`, `γ`, `k` y `k_sin` (`main.py:514-520`). Distingue:

- `σ_est`: desvío entre nominales/√N con `N≥2`; con `N=1`, usa la incertidumbre no común del ajuste;
- `σ_sis`: componentes comunes etiquetados `TAG_COMUN` (masa, masa del resorte, FPS), sin dividir por √N;
- `σ_tot = hypot(σ_est, σ_sis)`;
- IC 95 % con t de Student si `2≤N<10`.

No se agregan `A`, `C`, energías ni `x_eq` (`main.py:1225-1241`).

### 7.7 Ejemplo aritmético de magnitudes (no experimental)

Con `m=0.100 kg`, `m_r=0.010 kg`, `ω=12 rad/s`, `γ=0.8 1/s`:

```text
m_ef = 0.100 + 0.010/3 = 0.103333 kg
ω0² = 12² + 0.8² = 144.64 rad²/s²
k = 0.103333 · 144.64 ≈ 14.946 N/m
k_sin = 0.100 · 144.64 = 14.464 N/m
T = 2π/12 ≈ 0.523599 s
f = 1/T ≈ 1.90986 Hz
x_eq = 0.100 · 9.81 / 14.946 ≈ 0.06563 m ≈ 6.56 cm
```

Ejemplo de consistencia; no proviene de un video.

### 7.8 `k` ingresada y `k` reportada

Existe una `k_dinamica_ingresada` que se registra como dato de entrada/procedencia (`main.py:1282-1290`; Etapa 2). **La `k` que se reporta en resultados es la calculada por el ajuste** `k_con_mef` (`main.py:862-864`); la `k` ingresada no reemplaza ese valor. No debe confundirse una con otra.

---

## 8. Energías

### Ficha de etapa

| Elemento | Implementación verificada |
|---|---|
| **Datos de entrada** | `x_f`, `v_f` filtradas; `k` con masa efectiva; `m_ef`; `C`; factores `corr_v` y `corr_escala`. |
| **Operación** | Calcular energía cinética, energía potencial elástica y energía total; obtener máximos, media y cambio; comparar con la solución analítica en los bordes. |
| **Algoritmo / fórmula** | `Ec=½·m_ef·v_f²`; `Ep=½·k·(x_f-C)²`; `Et=Ec+Ep`. `Ec_max=max(Ec)`, `Ep_max=max(Ep)`, `Et media=mean(Et)`, `ΔEt=Et_fin-Et_ini` con exclusión de medio ancho de ventana en los extremos. |
| **Variables** | `x_f`, `v_f`, `k`, `m_ef`, `C`, `Ec`, `Ep`, `Et`, `corr_v`, `corr_escala`, `n_borde`, `Ea`. |
| **Resultado** | `energia` con `Ec_max`, `Ep_max`, `Et media`, `Et al inicio`, `Et al final`, `ΔEt`; `energia_borde` con ratios y estadísticas de los primeros/últimos 0.5 s; gráfico `ajuste.png`. |
| **Limitaciones** | No hay energía potencial gravitatoria separada; `C` es el equilibrio del modelo, no una posición absoluta. La energía total no se conserva: debe disminuir por amortiguamiento. Se usan señales filtradas e interpoladas, no el ajuste. La velocidad filtrada tiene sesgo de borde. No se propaga σ_v ni σ_a. |
| **Archivo y función** | `agente-resorte/ajuste.py:energias` (`150-170`); `main.py:742-818`; `calidad.py:energia_analitica` (`130-137`); `ajuste.py:graficar` (`220-234`). |

### 8.1 Definiciones implementadas

```text
Ec(t) = ½ · m_ef · v_f(t)²
Ep(t) = ½ · k · (x_f(t) - C)²
Et(t) = Ec(t) + Ep(t)
```

con:

```text
m_ef = m + m_r/3
k = m_ef · (ω² + γ²)
```

`x_f` y `v_f` provienen de `procesar(t_rec, x_rec)`; es decir, señal filtrada con Savitzky-Golay y huecos interpolados (`main.py:742`). `C` es el offset ajustado; `Ep` mide la deformación respecto de ese equilibrio del modelo.

No hay término `m·g·y` separado. Al medir `x` respecto de un equilibrio y usar `Ep=½k(x-C)²`, la contribución gravitatoria queda absorbida en el equilibrio y en `C`; el código no calcula una energía potencial gravitatoria independiente.

### 8.2 Salidas de energía

`main.py:806-808` construye:

| Clave | Operación |
|---|---|
| `Ec_max (J)` | máximo de la serie `Ec` |
| `Ep_max (J)` | máximo de la serie `Ep` |
| `Et media (J)` | media aritmética de `Et` en todo el tramo |
| `Et al inicio (J)` | `Et[n_borde]` si se puede excluir el borde; si no, `Et[0]` |
| `Et al final (J)` | `Et[-n_borde-1]` si se puede excluir; si no, `Et[-1]` |
| `ΔEt (final - inicial) (J)` | `Et_fin - Et_ini` |

`n_borde = ventana//2` (`main.py:751`). La exclusión se aplica solo a los escalares `Et_ini`, `Et_fin` y `ΔEt`; no se recortan las series de los gráficos ni se modifican `T`, `k` ni las series de energía (`main.py:748-803, 1491-1495`).

`Ec_max` y `Ep_max` son máximos de series distintas; no tienen que ocurrir en el mismo instante. `Et media` no es una energía “de equilibrio” ni una energía inicial.

### 8.3 Propagación de incertidumbres y correlaciones

`energias` (`ajuste.py:150-170`):

- Si `corr_escala` existe, multiplica `x_f`, `v_f` y `C` por el mismo factor. Por eso `Ec` y `Ep` comparten la incertidumbre de escala y `Et` no la cuenta dos veces de forma independiente.
- Si `corr_v` existe, multiplica `v_f` por ese factor; `Ec` escala con `corr_v²`.
- `k` y `m_ef` son `ufloat`; la incertidumbre de masa y de FPS (a través de `k`) se propaga a `Ep` y `Ec`.
- El resultado `Ec`, `Ep`, `Et` son arreglos de `ufloat`; los gráficos usan los valores nominales (`ajuste.py:220-223`).

El comentario del código justifica que `Ep` no se duplique con FPS: `corr` ya escala `ω` y `γ`, y por lo tanto `k`; `corr_v` solo se aplica a `v` (`ajuste.py:155-160`).

### 8.4 Diagnóstico de borde

`main.py:748-803` calcula:

- `Ea = energia_analitica(t_rec-inicio, A, γ, ω, φ, C, k, m_ef)` (`calidad.py:130-137`);
- `ratio = Et_datos / Ea - 1` en el inicio y el final, con y sin exclusión de borde;
- estadísticas de `ratio` en los primeros y últimos 0.5 s (`main.py:776-798`).

`energia_analitica` usa la solución ajustada:

```text
x(t) = A·e^{-γt}·cos(ωt+φ) + C
v(t) = -A·e^{-γt}·(γ·cos(ωt+φ) + ω·sin(ωt+φ))
Et(t) = ½·m_ef·v² + ½·k·(x-C)²
```

El diagnóstico sirve para detectar el efecto de borde del filtro, no para corregir la energía. El informe dice explícitamente que no se modificaron `T`, `k` ni las series (`main.py:1491-1495`).

### 8.5 Comportamiento esperado

Para el modelo amortiguado, `Et` no es constante: la amortiguación disipa energía y `Et` debe decrecer en promedio. Por eso `ΔEt` se espera negativo, pero el código no impone esa condición ni la usa como criterio de calidad. Tampoco calcula la energía disipada acumulada `∫2γm_ef v² dt` ni el trabajo de la fricción.

### 8.6 Ejemplo aritmético de energías (no experimental)

Con `m_ef=0.103333 kg`, `k=14.946 N/m`, `v=0.5 m/s`, `x-C=0.02 m`:

```text
Ec = 0.5 · 0.103333 · 0.5² = 0.0129167 J
Ep = 0.5 · 14.946 · 0.02² = 0.0029892 J
Et = 0.0159059 J
```

Ejemplo de consistencia de unidades; no es una medición.

### 8.7 Diagrama de energía

```text
x_f, v_f (filtradas, con huecos rellenados)
        |
        +-- corr_escala --> x, v, C
        +-- corr_v ------> v
        |
        +--> Ec = ½ m_ef v²
        +--> Ep = ½ k (x-C)²
        |
        +--> Et = Ec + Ep
                |
                +--> Ec_max, Ep_max, Et media
                +--> Et_ini/Et_fin con exclusión de borde
                +--> ΔEt
                +--> comparación con energia_analitica
```

---

## 9. Fórmulas teóricas frente a fórmulas implementadas

| Relación teórica | Implementación real | Evidencia |
|---|---|---|
| `x(t)=A e^{-γt} cos(ωt+φ)+C` | Exactamente esa forma; `t` desde el inicio del tramo | `ajuste.py:10-12`; `main.py:701` |
| `T=2π/ω` | Implementado con `ω` amortiguada | `ajuste.py:83` |
| `ω0=sqrt(k/m_ef)` | No se ajusta; se deriva `ω0²=ω²+γ²` | `ajuste.py:80` |
| `k=m_ef·ω0²` | Implementado como `(m+m_r/3)(ω²+γ²)` | `ajuste.py:85` |
| `k=m_ef·ω²` | **No** es lo implementado; falta `γ²` | `ajuste.py:85` |
| `f=1/T` | Solo derivado en el chat; no guardado | `app.py:1672-1680` |
| `Ec=½m v²` | `Ec=½m_ef v_f²` | `ajuste.py:168` |
| `Ep=½k x²` | `Ep=½k(x_f-C)²` | `ajuste.py:169` |
| `Et=Ec+Ep` | Implementado; no se impone constancia | `ajuste.py:170` |
| `x_eq=mg/k` | Implementado como extensión estática esperada, no medida | `calidad.py:63-65` |
| `ζ=γ/ω0`, `Q`, decremento logarítmico | No implementados | sin hallazgos |
| Ajuste de la envolvente | No implementado; los máximos son analíticos desde parámetros | `ajuste.py:173-217` |
| `v=dx/dt`, `a=dv/dt` analíticas | Señales por diferencias finitas y Savitzky-Golay; analíticas solo en `maximos` y `energia_analitica` | `señal.py:142-161`; `calidad.py:130-137` |
| Período por cruces | Implementado como chequeo independiente | `calidad.py:79-127` |

---

## 10. Lo que quedó sin confirmar o no está implementado

1. **Rotación y orientación del video:** no se encontró corrección explícita en `app.py`, `main.py`, `tracking.py` ni `calibracion.py`.
2. **Distorsión de lente, perspectiva, píxeles no cuadrados o escalas separadas x/y:** no implementado; la calibración es una sola escala isotrópica.
3. **FPS variable / marcas de tiempo reales:** no se usan PTS; el tiempo es `i/fps`.
4. **Detección de la liberación física, de la manipulación o del primer extremo:** no implementado; sólo hay detección de oscilación sostenida.
5. **Re-identificación, oclusión explícita, múltiples hipótesis o Kalman:** no implementado.
6. **Propagación de σ_x a σ_v y σ_a en el pipeline:** `incerteza_cruda` existe pero sólo se usa en el `__main__` de `señal.py`.
7. **Criterios de convergencia explícitos, tolerancias, máximo de evaluaciones o reintentos del ajuste:** no configurados; se usan defaults.
8. **Cota de positividad para `ω`:** no existe; `cantidades` podría devolver `T` negativo si `ω<0`, aunque `maximos` sí lo bloquea.
9. **Frecuencia ordinaria `f` en los resultados estructurados:** no está; sólo en el chat.
10. **Cociente de amortiguamiento, factor de calidad, decremento logarítmico, energía disipada acumulada:** no implementados.
11. **Integración del experimento estático en el pipeline de la UI:** `k_estatico` existe en `ajuste.py:91-109`, pero la UI no lo usa como fuente principal; la `k` reportada sale del ajuste dinámico.
12. **Mapeo interno HTML/JS de `selector_punto_tracking`:** no auditado en esta etapa (queda como pendiente de Etapa 1/2).

---

## 11. Verificación de alcance

- No se modificó código, configuración, tests ni archivos experimentales.
- No se ejecutó análisis de video ni se reprocesaron videos.
- No se instalaron dependencias.
- No se hicieron commits ni push.
- El único archivo creado en esta etapa es `AUDITORIA_03_PROCESAMIENTO_Y_FISICA.md`; la verificación de `git status` se reporta al cierre.

---

## 12. Conclusión de la Etapa 3

El procesamiento implementado es una cadena coherente para un oscilador armónico amortiguado **lineal, de una sola frecuencia y con equilibrio constante**, medido en un plano con escala isotrópica y FPS nominal. La física reportada no es una caja negra: todas las magnitudes principales tienen una fórmula localizable.

Las tres advertencias más importantes para interpretar resultados son:

1. **El ajuste usa posiciones crudas, no la señal filtrada**; las energías y los cruces sí usan la señal filtrada/interpolada.
2. **El inicio del tramo es una detección de oscilación sostenida, no una detección de liberación**; `A` y `φ` dependen de esa elección.
3. **`k` incluye la masa efectiva y el término `γ²`**, y **`x_eq` es una predicción estática**, no una medición del video.
