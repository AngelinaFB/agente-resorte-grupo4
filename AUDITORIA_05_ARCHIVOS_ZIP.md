# Auditoría 05 — Archivos de salida y ZIP

**Proyecto:** agente de análisis de oscilaciones amortiguadas de un resorte (Grupo 4)  
**Alcance:** inspección estática de los ZIP entregados y de los archivos que contienen. No se ejecutaron videos, no se reprocesaron datos, no se regeneraron salidas y no se modificaron código, parámetros, datos ni ZIP originales.  
**Fecha de la inspección:** 2026-12-01  
**Repositorio:** `C:\Users\crowl\agente-resorte-grupo4`  
**ZIP inspeccionados:** `resultados_resorte.zip`, `resultados_resorte (1).zip` y `analisis R2P3 + justificaciones.zip`.

Este informe distingue, cuando corresponde:

- **Confirmado:** verificable directamente en los archivos, hashes, conteos o código inspeccionado.
- **Inferido:** consecuencia aritmética o práctica de un contenido confirmado, sin volver a ejecutar el pipeline.
- **No determinado:** aspecto que los ZIP no permiten decidir sin el video original, la entrada original del usuario o una ejecución controlada.

La idea central es separar tres niveles que suelen confundirse:

1. el **ZIP de resultados del agente**, que contiene salidas derivadas de un video;
2. los **metadatos de trazabilidad**, que permiten saber con qué código, escala, masas y FPS se generó;
3. el **ZIP de física**, que es un análisis independiente con su propia fuente y su propio formato, no una salida del agente.

---

## Resumen ejecutivo

- Los dos ZIP del agente contienen exactamente los mismos siete nombres de archivo, todos en la raíz del ZIP: `informe.md`, `resultados.json`, `0_R2 P3 - 10 oscil_px.csv`, `0_R2 P3 - 10 oscil_m.csv`, `0_R2 P3 - 10 oscil_px_tracking.json`, `0_R2 P3 - 10 oscil_senal.png` y `0_R2 P3 - 10 oscil_ajuste.png`.
- `resultados_resorte.zip` corresponde a la **versión 2** (`version_formato: 2`, commit `f798a0b`) y `resultados_resorte (1).zip` corresponde a la **versión 3** (`version_formato: 3`, commit `c8214e2`). La diferencia no es solo de formato: la versión 2 tiene una calibración espacial 100 veces menor y, por lo tanto, posiciones, amplitudes y energías 100 o 10000 veces mayores.
- El CSV en píxeles es **byte a byte idéntico** entre ambas versiones: 921 líneas, 920 filas de datos, el mismo hash SHA-256. El seguimiento en píxeles no cambió.
- El CSV en metros **no es idéntico**: la versión 2 usa una escala de `21.5656269469433 px/m` y la versión 3 usa `2156.5626946943303 px/m`. Las posiciones de la versión 2 son esencialmente 100 veces las de la versión 3.
- El informe v2 muestra una amplitud de `2.0607 m` y un `Ec_max` de `13.9205 J`; el v3 muestra una amplitud de `0.020607 m` y un `Ec_max` de `0.0013920 J`. Son consistentes con sus respectivas escalas, pero solo la v3 es coherente con una regla de `0.39 m` para el mismo tramo de `841.0594509307888 px`.
- El período, la frecuencia angular, el amortiguamiento y la constante elástica **no dependen de la escala espacial** en este pipeline: ambos informes dan `T = 0.814780 s`, `ω = 7.71151 rad/s`, `γ = 0.00515 1/s` y `k ≈ 6.4122 N/m`.
- La versión 3 agrega `entrada_usuario`, `masa_efectiva`, metadatos completos de calibración, FPS declarados y referencias temporales; la versión 2 no los contiene. Por eso la v2 es menos reproducible y no permite reconstruir con certeza qué se ingresó.
- El esquema JSON **no está versionado con suficiente granularidad**: el HEAD actual sigue escribiendo `version_formato: 3`, pero agrega campos de etiquetas que no están en el `resultados.json` v3 inspeccionado. La versión 3 histórica y la versión 3 actual no son idénticas.
- El JSON de seguimiento declara `version_formato: 1` en ambos ZIP, pero `recorte.info_inicio.amplitud_final` y `amplitud_umbral` no declaran unidad. Sus valores son compatibles con metros en ambos casos, pero los de v2 son 100 veces mayores que los de v3 por la escala defectuosa. La misma `version_formato: 1` no distingue ese cambio semántico.
- El `resultados_resorte.zip` y el `resultados_resorte (1).zip` no incluyen el video, el código, `requirements.txt` ni un manifiesto de archivos. Son paquetes de resultados, no paquetes reproducibles completos.
- El JSON de seguimiento incluye una ruta absoluta a un directorio temporal (`C:\Users\crowl\AppData\Local\Temp\analisis-resorte-...\videos\...`). Esa ruta es efímera, no portable y no debe considerarse una referencia de archivo válida a largo plazo.
- El ZIP `analisis R2P3 + justificaciones.zip` es un análisis independiente de física con 29 archivos y 4 entradas de directorio. No fue generado por `app.py`, no usa el mismo `resultados.json` y no debe mezclarse con la comparación v2/v3 del agente.
- No se abrió visualmente el contenido de los PNG en esta inspección. Se verificaron existencia, tamaño, dimensiones y hashes, y se describió su contenido esperado a partir del código que los genera. La evaluación visual pixel a pixel queda como no realizada.

---

## Parte A — Inventario y estructura

### A.1. ZIP localizados

| Archivo | Tamaño | Última modificación | Contenido identificado | Papel |
|---|---:|---|---|---|
| `C:\Users\crowl\agente-resorte-grupo4\resultados_resorte.zip` | 514604 bytes | `2026-11-28 14:19:56` | 7 archivos, `resultados.json` v2 | Salida antigua, escala espacial 100× menor |
| `C:\Users\crowl\agente-resorte-grupo4\resultados_resorte (1).zip` | 508306 bytes | `2026-11-28 17:44:19` | 7 archivos, `resultados.json` v3 | Salida más completa y trazable |
| `C:\Users\crowl\agente-resorte-grupo4\analisis R2P3 + justificaciones.zip` | 1967281 bytes | `2026-11-28 11:08:13` | 29 archivos y 4 directorios | Análisis independiente de física, no generado por el agente |

Los timestamps internos de los ZIP del agente son coherentes con los nombres: las entradas de `resultados_resorte.zip` tienen fecha `2026-11-28 14:19:12 -03:00` y las de `resultados_resorte (1).zip` tienen fecha `2026-11-28 17:44:14 -03:00`. La diferencia de horario respecto de la última modificación del ZIP es de menos de un minuto.

Las copias de lectura se extrajeron en:

- `C:\Users\crowl\AppData\Local\Temp\opencode\etapa5\v_a` para `resultados_resorte.zip`;
- `C:\Users\crowl\AppData\Local\Temp\opencode\etapa5\v_b` para `resultados_resorte (1).zip`;
- `C:\Users\crowl\AppData\Local\Temp\opencode\etapa5\fisica` para `analisis R2P3 + justificaciones.zip`.

La extracción se hizo solo para lectura. Los ZIP originales no se abrieron en modo escritura ni se volvieron a comprimir.

### A.2. Estructura del ZIP v3 (`resultados_resorte (1).zip`)

```text
resultados_resorte (1).zip
├── informe.md                                     9823 bytes, 107 líneas
├── resultados.json                               18614 bytes, 573 líneas
├── 0_R2 P3 - 10 oscil_px.csv                    115947 bytes, 921 líneas
├── 0_R2 P3 - 10 oscil_m.csv                      96368 bytes, 921 líneas
├── 0_R2 P3 - 10 oscil_px_tracking.json            1497 bytes, 55 líneas
├── 0_R2 P3 - 10 oscil_senal.png                  199087 bytes, 1350×1200
└── 0_R2 P3 - 10 oscil_ajuste.png                 273970 bytes, 1350×1350
```

No hay subcarpetas, archivos de código, video, logs, `requirements.txt` ni manifiesto de hashes. Todos los archivos están en la raíz del ZIP.

### A.3. Estructura del ZIP v2 (`resultados_resorte.zip`)

```text
resultados_resorte.zip
├── informe.md                                     7529 bytes, 81 líneas
├── resultados.json                               12538 bytes, 376 líneas
├── 0_R2 P3 - 10 oscil_px.csv                    115947 bytes, 921 líneas
├── 0_R2 P3 - 10 oscil_m.csv                      88712 bytes, 921 líneas
├── 0_R2 P3 - 10 oscil_px_tracking.json            1494 bytes, 55 líneas
├── 0_R2 P3 - 10 oscil_senal.png                  198127 bytes, 1350×1200
└── 0_R2 P3 - 10 oscil_ajuste.png                 270629 bytes, 1350×1350
```

Los nombres y la cantidad de archivos coinciden con v3. Los tamaños de `informe.md`, `resultados.json` y `_m.csv` son menores; los de los PNG son ligeramente distintos porque cambian los valores graficados y, por lo tanto, la compresión.

### A.4. Estructura del ZIP de física

```text
analisis R2P3 + justificaciones.zip
├── fisica/
│   ├── context.md                                11549 bytes
│   ├── JUSTIFICACIONES.md                        31309 bytes
│   ├── resultados/
│   │   └── R2 P3/
│   │       ├── aceleracion.png
│   │       ├── aceleraciones.tsv
│   │       ├── aceleraciones_filtradas.tsv
│   │       ├── amplitudes.png
│   │       ├── amplitudes.tsv
│   │       ├── comparacion_aceleracion.png
│   │       ├── comparacion_posicion.png
│   │       ├── comparacion_velocidad.png
│   │       ├── constante_elastica.png
│   │       ├── constante_elastica.tsv
│   │       ├── decaimiento_amplitud.png
│   │       ├── decaimiento_amplitud.tsv
│   │       ├── energias.png
│   │       ├── energias_ciclo.png
│   │       ├── energias_filtradas.tsv
│   │       ├── k_por_ciclo.tsv
│   │       ├── periodos.png
│   │       ├── periodos.tsv
│   │       ├── posicion.png
│   │       ├── posiciones.tsv
│   │       ├── posiciones_filtradas.tsv
│   │       ├── resumen.json                       17633 bytes
│   │       ├── sensibilidad_decaimiento.tsv
│   │       ├── velocidad.png
│   │       ├── velocidades.tsv
│   │       └── velocidades_filtradas.tsv
│   └── tracking/
│       └── R2 P3.txt                              13798 bytes
```

El ZIP de física contiene 29 archivos y 4 entradas de directorio. Los archivos bajo `resultados/R2 P3/` tienen timestamps del `2026-11-27 19:18`, mientras que `context.md`, `JUSTIFICACIONES.md` y la carpeta `tracking/` son posteriores (`19:35` a `19:37`). El archivo `R2 P3.txt` es más antiguo (`2026-11-25 15:00:04`).

---

## Parte B — Ficha de cada archivo

### B.1. `informe.md`

**Qué es:** informe legible en Markdown, escrito por `escribir_informe()` en `agente-resorte\main.py:1251-1593`. Se genera a partir del mismo diccionario de resultados que alimenta el JSON, pero con formato narrativo y tablas.

**Contenido confirmado en v3:**

- Título `Análisis del resorte: resultados`.
- `Resumen`.
- `Calibración espacial`.
- `Datos de entrada del usuario`.
- `Referencia temporal`.
- `Resultados por video`.
- `Seguimiento de la pesa`.
- `Calidad del ajuste`.
- `Chequeos independientes de calidad`.
- `Resultado combinado de las repeticiones`.
- `Máximos por video`.
- `Energías por video`.
- `Diagnóstico de borde en las energías`.
- `Señal cruda frente a filtrada (ventana 11)`.
- `Observaciones y limitaciones`.

**Contenido confirmado en v2:** tiene las mismas secciones principales, pero **no** incluye `Calibración espacial`, `Datos de entrada del usuario` ni `Referencia temporal`. Tampoco muestra la masa efectiva como línea separada. La v2 es más corta (81 líneas frente a 107) y no permite reconstruir la entrada del usuario desde el informe.

**Para qué sirve:** leer e interpretar los resultados sin abrir el JSON, comparar valores redondeados con los valores completos del JSON y revisar advertencias y limitaciones.

**Qué permite verificar:** la coherencia entre informe y JSON, la presencia o ausencia de trazabilidad, la escala declarada, las masas, el período, `k`, la amplitud, las energías y el estado de calidad.

**Limitación:** el informe no es una fuente primaria. Redondea valores y depende de la misma ejecución que el JSON. Para auditoría numérica debe usarse `resultados.json`.

### B.2. `resultados.json`

**Qué es:** salida estructurada principal, escrita por `resultados_json()` en `agente-resorte\main.py:1034-1248` y guardada por `app.py:4169-4175`.

**Versiones confirmadas:**

- v2: `version_formato: 2`, `commit_git: f798a0bade9ee0ce5775f0a96a1cc4afaaedd5c3`, 12538 bytes.
- v3: `version_formato: 3`, `commit_git: c8214e23d33cebf397948e67d48fbc593f9f98cb`, 18614 bytes.

**Campos de nivel superior en v3:**

- procedencia: `version_formato`, `descripcion`, `fecha`, `comando`, `commit_git`, `python`, `version_python_completa`, `plataforma`, `versiones`;
- entrada: `entrada_usuario`;
- calibración: `escala`;
- masas: `masas`, `masa_efectiva`, `origen_masa_colgante`, `k_dinamica_ingresada`;
- tiempo: `fps`;
- videos: `videos`;
- agregado: `resultado_agregado`;
- advertencias globales: `advertencias`, `cantidad_videos_analizados`, `cantidad_videos_validos`;
- referencia estática: `extension_estatica_esperada_global`.

**Campos de nivel superior en v2:** están los mismos, excepto `entrada_usuario` y `masa_efectiva`. La v2 tampoco tiene los metadatos ampliados de calibración y FPS que sí están en v3.

**Estructura de cada elemento de `videos`:** `video`, `estado`, `estado_anterior`, `motivo`, `alertas`, `criterios_calidad`, `seguimiento`, `ajuste`, `fps`, `extension_estatica_esperada`, `energia_borde`, `advertencias`, `resultados`.

**Estructura de `resultados` por video:** `periodo`, `frecuencia_angular`, `amortiguamiento`, `constante_elastica_con_masa_efectiva`, `constante_elastica_sin_masa_efectiva`, `amplitud`, `posicion_de_equilibrio`, `fase_inicial`, `chi_cuadrado_reducido`, `chi_cuadrado_sin_piso_de_ruido`, `rms_residuo`, `maximos`, `energia`, `extension_estatica_esperada`, `residuo`, `periodo_por_cruces`.

**Formato de las magnitudes:** `_medida_json()` en `main.py:996-1000` produce objetos del tipo `{valor, incerteza, unidad}`. En v3, por ejemplo, `periodo` se serializa como `{valor: 0.8147798701178159, incerteza: 7.9850886826958253e-05, unidad: "s"}`. Algunos campos son números puros o `null` cuando no aplica.

**Para qué sirve:** consumir los resultados desde otro programa, auditar la procedencia, reconstruir parcialmente la ejecución y comparar versiones.

**Qué permite verificar:** commit, fecha, comando, versión de Python y dependencias, entrada del usuario en v3, escala, masas, FPS, estado de calidad, parámetros ajustados, energías y resultado agregado.

**Limitación:** no contiene el video ni los píxeles crudos; contiene derivados y metadatos. En v2 no contiene `entrada_usuario`, de modo que no permite saber exactamente qué valor y unidad se ingresaron para la regla.

### B.3. `0_R2 P3 - 10 oscil_px_tracking.json`

**Qué es:** metadatos del seguimiento. La base la escribe `guardar_metadatos()` desde `agente-resorte\tracking.py:35` y `tracking.py:414-452`; el bloque `recorte` y `info_inicio` se agrega después desde `agente-resorte\main.py:844-859`.

**Versión:** `version_formato: 1` en ambos ZIP.

**Campos confirmados:** `archivo_csv`, `video`, `archivo_video`, `fps_declarado`, `cuadros_totales`, `tamano_cuadro_px`, `punto_inicial_px`, `instante_punto_s`, `desde_s`, `metodo`, `columnas`, `resumen`, `nombre_analisis`, `instante_inicio_s`, `recorte`.

**Valores comunes:**

- `archivo_csv`: `0_R2 P3 - 10 oscil_px.csv`.
- `archivo_video`: `0_R2 P3 - 10 oscil.mp4`.
- `cuadros_totales`: `980`.
- `tamano_cuadro_px`: `[1080, 1350]`.
- `punto_inicial_px`: `[936, 734]`.
- `instante_punto_s`: `0.5`.
- `desde_s`: `0.5`.
- `metodo`: `"punto seleccionado (flujo óptico + plantilla)"`.
- `columnas`: `["t_s", "x_px", "y_px", "sx_px", "sy_px"]`.
- `resumen`: `cuadros: 920`, `detectados: 920`, `perdidos: 0`, `saltos_descartados: 0`, `frames_con_multiples_candidatos: 0`, `cuadros_con_flujo: 919`, `cuadros_con_plantilla: 0`, `redetecciones: 295`.
- `recorte.inicio_s`: `0.5`.
- `recorte.fin_s`: `8.158333333333333`.
- `recorte.origen`: `"automático"`.
- `recorte.inicio_automatico_s`: `0.5`.

**Diferencia de ruta:** `video` contiene una ruta absoluta a un directorio temporal diferente en cada ejecución:

- v2: `C:\Users\crowl\AppData\Local\Temp\analisis-resorte-mvl1o__6\videos\0_R2 P3 - 10 oscil.mp4`;
- v3: `C:\Users\crowl\AppData\Local\Temp\analisis-resorte-b4zrg9rn\videos\0_R2 P3 - 10 oscil.mp4`.

**Diferencia de unidades en `recorte.info_inicio`:** ambos JSON tienen `metodo: "envolvente de la oscilación"`, `ventana_s: 0.5`, `umbral_relativo: 0.15`, `frecuencia_hz: 1.3043478260869612`, `inicio_en_t0: true` y `motivo: "la oscilación ya está presente desde el primer cuadro"`. Pero:

- v2: `amplitud_final: 2.0079993205433433`, `amplitud_umbral: 0.3011998980815015`;
- v3: `amplitud_final: 0.02007999320543312`, `amplitud_umbral: 0.003011998980814968`.

El campo no declara unidad. Por los valores y la escala, se infiere que ambos están en metros: `2.008 m` es compatible con la amplitud v2 de `2.061 m`, y `0.02008 m` con la amplitud v3 de `0.02061 m`. La diferencia de 100× se explica por la escala defectuosa de v2, no por un cambio de unidad. Aun así, el esquema no lo explicita y la misma `version_formato: 1` no distingue ambos casos.

**Para qué sirve:** auditar cómo se eligió el punto, cuántos cuadros se detectaron, si hubo pérdidas o redetecciones y cuál fue el recorte temporal.

**Qué permite verificar:** que el CSV en píxeles corresponde a 920 cuadros, que no hubo pérdidas, que el análisis empieza en `0.5 s`, que el punto inicial es `(936, 734)` y que la ruta del video es temporal y no portable.

### B.4. `0_R2 P3 - 10 oscil_px.csv`

**Qué es:** trayectoria en píxeles escrita por el módulo de tracking.

**Formato:** CSV con coma decimal, 921 líneas: 1 encabezado y 920 filas de datos.

**Columnas:** `t_s,x_px,y_px,sx_px,sy_px`.

**Valores confirmados:**

- primera fila de datos: `5.000000000000000000e-01,9.360000000000000000e+02,7.340000000000000000e+02,2.899999999999999800e-01,2.899999999999999800e-01`;
- última fila: `8.158333333333333215e+00,9.304043884277343750e+02,8.111907653808593750e+02,2.899999999999999800e-01,2.899999999999999800e-01`;
- `sx_px` y `sy_px` son constantes `0.29 px` en todo el archivo;
- hash SHA-256 idéntico en v2 y v3: `37606EA92AE221296ACF3A3688BDCC13547E3C32555B3BF0E5C88C8BA507749C`.

**Para qué sirve:** conservar la medición cruda del tracking para recalibrar, replotear o recalcular sin volver a procesar el video.

**Qué permite verificar:** que el tracking no cambió entre v2 y v3; que hay 920 muestras; que el intervalo temporal va de `0.5 s` a `8.158333333333333 s`; que el punto inicial coincide con `punto_inicial_px`.

**Limitación:** no incluye el video, el frame, el ROI ni la máscara. `sx_px` y `sy_px` son una incertidumbre declarada constante, no una estimación por cuadro.

### B.5. `0_R2 P3 - 10 oscil_m.csv`

**Qué es:** trayectoria convertida a metros por `a_metros()` en `agente-resorte\calibracion.py:485-504`.

**Formato:** CSV con coma decimal, 921 líneas: 1 encabezado y 920 filas de datos.

**Columnas:** `t_s,x_m,y_m,sx_m,sy_m`.

**Transformación confirmada:**

- `x_m = (x_px - x0) / s`;
- `y_m = -(y_px - y0) / s` (el signo invierte el eje vertical de la imagen);
- en v3, `sx_m = sx_px / s` y `sy_m = sy_px / s`, sin propagar por punto la incertidumbre de la escala;
- en v2, `sx_m` y `sy_m` incluyen además el término de escala `(x - x0) * σ_s / s²` y `(y - y0) * σ_s / s²`, por lo que dependen de la posición.

**Primeras filas confirmadas:**

v2:

```text
0.5,0.2307325643350452,1.5996120192627006,0.013452921075816091,0.01371369512363842
```

v3:

```text
0.5,0.0023073256433504517,0.015996120192627004,0.00013447325260400295,0.00013447325260400295
```

**Hashes:**

- v2: `1A0597B8D4FCD5229393B99CAF1AA882E1B9166A4E380611C6A8B7787AE72157`;
- v3: `266814BC818F866366CF01BD24A7A2911D0525F0A294CD20651337D2DA5C5371`.

**Relación cuantitativa:** `t_s` es idéntico en ambos archivos. Para `x_m`, `y_m`, `sx_m` y `sy_m`, los valores de v2 son aproximadamente 100 veces los de v3. El máximo de `|v2/100 - v3|` calculado sobre las columnas numéricas es `4.44811438432742E-06`, consistente con diferencias de redondeo y con el factor de escala.

**Para qué sirve:** alimentar los gráficos y el ajuste en unidades físicas; permitir un recálculo si se corrige la escala.

**Qué permite verificar:** la escala efectiva, la relación px→m, el signo del eje, la cantidad de muestras y la diferencia entre versiones.

**Limitación:** las columnas de incertidumbre no son semánticamente idénticas entre v2 y v3. En v3 la incertidumbre de escala se propaga después como sistemática común; en v2 se incluye por punto. Comparar `sx_m`/`sy_m` entre versiones sin tener en cuenta esto es incorrecto.

### B.6. `0_R2 P3 - 10 oscil_senal.png`

**Qué es:** gráfico de la señal cruda y filtrada, generado por `señal.graficar()` en `agente-resorte\señal.py:192-206` y guardado desde `main.py:809`.

**Formato confirmado:** PNG de 1350×1200 px.

**Hashes:**

- v2: `9D64134C394A5E349026386D37D7EA3967C058A1065ED90AFC9DDFA6BC145D2E`;
- v3: `C9F07F1C7FB05DE54F87CC599148753F0199C71DDA729885629AB9AE4A2CCD0D`.

**Contenido esperado según el código:** tres paneles verticales compartiendo el eje temporal:

1. `x (m)`: posición cruda frente a filtrada;
2. `v (m/s)`: velocidad cruda frente a filtrada;
3. `a (m/s²)`: aceleración cruda frente a filtrada.

La serie cruda se dibuja en gris y la filtrada en rojo. El gráfico usa el tramo de análisis (`t_rec`), no necesariamente todos los cuadros del video.

**Para qué sirve:** diagnosticar visualmente ruido, suavizado, pérdida de cuadros, saturación o comportamientos anómalos de la señal.

**Qué permite verificar:** que el filtrado no destruye la oscilación; que las escalas de los ejes son coherentes con la calibración; que no hay saltos visibles.

**Limitación:** no se inspeccionó visualmente en esta auditoría. La descripción anterior es la que impone el código, no una lectura de la imagen. Además, el PNG no contiene datos numéricos ni bandas de incertidumbre.

### B.7. `0_R2 P3 - 10 oscil_ajuste.png`

**Qué es:** gráfico del ajuste amortiguado y de las energías, generado por `ajuste.graficar()` en `agente-resorte\ajuste.py:220-234` y guardado desde `main.py:814`.

**Formato confirmado:** PNG de 1350×1350 px.

**Hashes:**

- v2: `498991CE463260FDA1EDA9ED3BA8D8605AE4A35E78CAE109975E9911A91A8699`;
- v3: `81355EE108B5E7A3484B16926F3F272249BC0E516728174DE5451600E80A0035`.

**Contenido esperado según el código:** tres paneles:

1. datos de posición y curva ajustada;
2. residuo `(m)`;
3. energías `E (J)`: cinética `Ec`, elástica `Ep` y total `Et`.

**Para qué sirve:** evaluar visualmente la calidad del ajuste, la estructura del residuo y el comportamiento de las energías.

**Qué permite verificar:** que la curva ajustada sigue la oscilación; que el residuo no tiene estructura evidente; que las energías son positivas y decaen de forma compatible con el amortiguamiento.

**Limitación:** no se inspeccionó visualmente. El gráfico no muestra bandas de confianza ni la incertidumbre de la escala; no reemplaza el análisis numérico de `ajuste` y `resultados.json`.

### B.8. Archivos del ZIP de física

**`fisica/context.md`:** contexto experimental del análisis independiente. Indica que se usó Tracker/OPTR, que el eje de oscilación es Y, que la calibración del recipiente es `0,13425 m`, que el ensayo de referencia es `R2 P3`, que la masa del resorte R2 es `5,06 g` y la masa P3 es `75,24 g`.

**`fisica/JUSTIFICACIONES.md`:** documento de justificaciones y metodología. Describe estado del trabajo, unidades, calibración, derivadas, filtrado, amplitud, período, constante elástica, energías, amortiguamiento e incertidumbres pendientes. Es documentación, no una salida calculada por el agente.

**`fisica/tracking/R2 P3.txt`:** exportación de Tracker en formato tabular. Contiene columnas de tiempo, posición y velocidad, entre otras. Es la fuente primaria de este ZIP independiente. El archivo tiene 13798 bytes y fecha `2026-11-25 15:00:04`.

**`fisica/resultados/R2 P3/resumen.json`:** resumen del análisis independiente. Claves de nivel superior confirmadas: `archivo_original`, `codificacion`, `lineas_previas`, `filas_con_datos_faltantes`, `tiempos_con_datos_faltantes_s`, `cantidad_posiciones`, `cantidad_velocidades`, `cantidad_aceleraciones`, `velocidades_validas`, `aceleraciones_validas`, `tiempo_inicial_s`, `tiempo_final_s`, `intervalo_minimo_s`, `intervalo_maximo_s`, `metodo`, `filtrado`, `notas`, `amplitud`, `periodo`, `constante_elastica`, `energia`, `amortiguamiento`.

Valores relevantes:

- `archivo_original`: `E:\Fisica\proyecto\tracking\R2 P3.txt`;
- `codificacion`: `utf-8-sig`;
- `cantidad_posiciones`: `497`;
- `tiempo_inicial_s`: `0.0`;
- `tiempo_final_s`: `8.272`;
- `cantidad_velocidades`: `496`;
- `cantidad_aceleraciones`: `495`;
- `T_promedio_s`: `0.8152222222222222`;
- `k_N_m`: `6.4052177305059335`;
- `masa_efectiva_kg`: `0.10782666666666665`;
- `y_equilibrio_m`: `0.013765089384534447`;
- `filtrado`: ventana de `7` muestras y polinomio de grado `2`.

**TSV:** `posiciones.tsv`, `posiciones_filtradas.tsv`, `velocidades.tsv`, `velocidades_filtradas.tsv`, `aceleraciones.tsv`, `aceleraciones_filtradas.tsv`, `periodos.tsv`, `amplitudes.tsv`, `decaimiento_amplitud.tsv`, `constante_elastica.tsv`, `k_por_ciclo.tsv`, `energias_filtradas.tsv` y `sensibilidad_decaimiento.tsv`.

**PNG:** `posicion.png`, `velocidad.png`, `aceleracion.png`, `comparacion_posicion.png`, `comparacion_velocidad.png`, `comparacion_aceleracion.png`, `periodos.png`, `amplitudes.png`, `decaimiento_amplitud.png`, `constante_elastica.png`, `energias.png` y `energias_ciclo.png`.

**Relación con el agente:** no hay una relación directa de generación. Este ZIP no contiene `informe.md` ni `resultados.json` del agente, y su `resumen.json` no comparte esquema. Sus valores son cercanos pero no idénticos a los del agente: por ejemplo, `T ≈ 0.815222 s` y `k ≈ 6.405218 N/m`, frente a `T = 0.814780 s` y `k = 6.412177 N/m` en v3. La diferencia es compatible con otro pipeline, otro FPS y otro tratamiento de datos; no debe usarse para corregir el ZIP del agente sin un análisis específico.

---

## Parte C — Relaciones entre archivos y verificación

### C.1. Cadena de generación confirmada

La cadena declarada por el programa es:

`video(s) -> tracking -> calibración -> señal -> ajuste -> informe` (`agente-resorte\main.py:3`).

La cadena efectiva de archivos es:

1. **Tracking** (`tracking.py:373-454`): produce `_px.csv` y `_px_tracking.json`.
2. **Calibración** (`calibracion.py:485-504`): produce `_m.csv`.
3. **Señal** (`señal.py:192-206`; `main.py:809`): produce `_senal.png`.
4. **Ajuste** (`ajuste.py:220-234`; `main.py:814`): produce `_ajuste.png`.
5. **Resultados** (`main.py:1034-1248`): produce `resultados.json`.
6. **Informe** (`main.py:1251-1593`): produce `informe.md`.
7. **Empaquetado** (`app.py:4169-4185`): escribe `informe.md` y `resultados.json`, y comprime todos los archivos bajo `salidas/` en `resultados_resorte.zip`.

El nombre del ZIP final está fijado en `app.py:4331` como `resultados_resorte.zip`. Streamlit agrega el sufijo ` (1)` cuando se descarga dos veces en el mismo navegador; eso explica el nombre del segundo ZIP y no implica una ejecución distinta por sí mismo.

### C.2. Ejemplo de verificación en cinco pasos

El siguiente ejemplo usa solo datos del ZIP v3 y no requiere volver a procesar el video.

**Paso 1 — Identificar la versión y la procedencia**

Abrir `resultados.json` y comprobar:

- `version_formato: 3`;
- `commit_git: c8214e23d33cebf397948e67d48fbc593f9f98cb`;
- existencia de `entrada_usuario`;
- `escala.valor: 2156.5626946943303`, `escala.incerteza: 4.276591946305244`, `escala.unidad: "px/m"`.

Contrastar con `informe.md`: debe decir escala `2156.6 ± 4.3 px/m`, masa colgante `106.140 ± 0.010 g`, masa del resorte `5.060 ± 0.010 g`, masa efectiva `107.827 ± 0.011 g`, FPS `120`, duración `8.20 s`.

**Paso 2 — Verificar el seguimiento y el recorte**

Abrir `0_R2 P3 - 10 oscil_px_tracking.json` y comprobar:

- `cuadros_totales: 980`;
- `resumen.cuadros: 920`;
- `resumen.detectados: 920`;
- `resumen.perdidos: 0`;
- `resumen.redetecciones: 295`;
- `recorte.inicio_s: 0.5`;
- `recorte.fin_s: 8.158333333333333`.

Abrir `_px.csv` y contar 921 líneas: 1 encabezado más 920 datos. La primera fila debe empezar en `0.5` y la última en `8.158333333333333215`. El hash del CSV en píxeles debe ser `37606EA92AE221296ACF3A3688BDCC13547E3C32555B3BF0E5C88C8BA507749C`.

**Paso 3 — Verificar la conversión a metros**

Comprobar que `_m.csv` tiene 921 líneas y que la primera fila es:

```text
0.5,0.0023073256433504517,0.015996120192627004,0.00013447325260400295,0.00013447325260400295
```

Comprobar la incertidumbre de tracking: `0.29 px / 2156.5626946943303 px/m = 1.3447e-4 m`, compatible con `0.00013447325260400295`. La primera coordenada `x_m` no se obtiene dividiendo `936 px` por la escala, porque `a_metros()` resta la media de `x_px` antes de convertir; por eso el valor es pequeño y cercano al equilibrio.

**Paso 4 — Contrastar JSON e informe**

En `resultados.json`, el video debe tener `estado: "Aceptable"` y estos valores redondeados en el informe:

- período `0.8147798701178159 s` → informe `0.814780 ± 0.000080 s`;
- frecuencia angular `7.711512689029795 rad/s` → informe `7.71151 ± 0.00076 rad/s`;
- amortiguamiento `0.005153919035315816 1/s` → informe `0.005153 ± 0.000623 1/s`;
- `k` con masa efectiva `6.41217739560639 N/m` → informe `6.4122 ± 0.0014 N/m`;
- amplitud `0.020606918826429663 m` → informe `0.020607 ± 0.000070 m`;
- extensión estática esperada `16.23837482589691 cm` → informe `16.238 ± 0.017 cm`;
- `Et al inicio` `0.0013533938074099298 J` y `Ec_max` `0.0013920493166458391 J` → informe `0.0013534 ± 0.0000055 J` y `0.0013920 ± 0.0000055 J`.

No confundir `posicion_de_equilibrio` del ajuste (`0.00025163829129588806 m` en v3) con `extension_estatica_esperada` (`16.23837482589691 cm`): son magnitudes distintas. La primera es el desplazamiento de equilibrio del ajuste; la segunda es la extensión estática calculada con `m·g/k` para comparar con una medición externa.

Comprobar que `resultado_agregado` contiene un solo video aceptable y que los campos de desviación e intervalo de confianza son `null` cuando no hay suficientes repeticiones.

**Paso 5 — Comparar con v2**

Abrir `resultados.json` de `resultados_resorte.zip` y comprobar:

- `version_formato: 2`;
- ausencia de `entrada_usuario` y de `masa_efectiva`;
- `escala.valor: 21.5656269469433`;
- `escala.sigma: 0.0362629402332903` (en v2 la clave es `sigma`, no `incerteza`);
- amplitud `2.0607 ± 0.0056 m`;
- `Ec_max` `13.9205 J` y `Et al inicio` `13.5339 J`;
- `T`, `ω`, `γ` y `k` prácticamente iguales a v3.

Luego comparar los CSV en metros: la primera fila de v2 es `0.2307325643350452` en `x_m`, exactamente 100 veces la de v3 (`0.0023073256433504517`). Concluir que el tracking en píxeles es el mismo, pero la calibración espacial de v2 es 100 veces menor.

### C.3. Controles que pueden repetirse

- **Conteo de archivos:** ambos ZIP del agente deben tener exactamente 7 entradas, todas archivos y todas en la raíz.
- **Hash del CSV en píxeles:** debe coincidir entre v2 y v3.
- **Conteo de filas:** `_px.csv`, `_m.csv` deben tener 921 líneas.
- **Coherencia temporal:** la primera y la última fila de `_px.csv` y `_m.csv` deben tener el mismo `t_s`.
- **Coherencia de escala:** `x_m` y `y_m` deben cambiar por el mismo factor que `1/s`; las incertidumbres de v3 deben escalar como `sx_px/s`.
- **Coherencia de versión:** `version_formato`, `commit_git` y presencia de campos deben ser compatibles. No basta con mirar el entero de versión.
- **Coherencia informe/JSON:** los valores redondeados del informe deben provenir de los valores completos del JSON.
- **Coherencia de rutas:** `archivo_video` es un nombre portable; `video` es una ruta temporal no portable.
- **Coherencia de unidades:** `recorte.info_inicio` no declara unidad; no debe interpretarse sin mirar la versión y la escala.

---

## Parte D — Comparación v2 frente a v3

### D.1. Diferencias de formato y trazabilidad

| Aspecto | v2 (`resultados_resorte.zip`) | v3 (`resultados_resorte (1).zip`) |
|---|---|---|
| `version_formato` | `2` | `3` |
| Commit | `f798a0bade9ee0ce5775f0a96a1cc4afaaedd5c3` | `c8214e23d33cebf397948e67d48fbc593f9f98cb` |
| `entrada_usuario` | Ausente | Presente |
| `masa_efectiva` | Ausente | Presente |
| Metadatos de calibración | Mínimos | Método, fórmula, puntos, distancia, validación |
| Metadatos de FPS | Mínimos | Declarado, estado, referencia, confirmaciones |
| `ajuste.incerteza_relativa_escala` | Ausente | Presente |
| Sección `Calibración espacial` en informe | Ausente | Presente |
| Sección `Datos de entrada del usuario` | Ausente | Presente |
| Sección `Referencia temporal` | Ausente | Presente |
| Tamaño de `resultados.json` | 12538 bytes | 18614 bytes |
| Tamaño del informe | 7529 bytes, 81 líneas | 9823 bytes, 107 líneas |
| CSV en píxeles | 921 líneas, hash `3760...749C` | 921 líneas, mismo hash |
| CSV en metros | 921 líneas, escala 21.5656 | 921 líneas, escala 2156.5627 |
| JSON de seguimiento | `version_formato: 1` | `version_formato: 1` |
| Unidad de `recorte.info_inicio` | Metros (inferido, 100× por escala) | Metros (inferido) |

**Conclusión de formato:** la v3 es la única que permite reconstruir la entrada del usuario y la calibración completa desde el propio ZIP. La v2 conserva el tracking y los resultados, pero no la procedencia de la escala.

### D.2. La diferencia de escala no es cosmética

La escala de v2 es:

```text
21.5656269469433 px/m
```

La escala de v3 es:

```text
2156.5626946943303 px/m
```

La relación es exactamente `100`. Si se toma la distancia en píxeles usada por v3 y se divide por la escala de v2:

```text
distancia_px = 2156.5626946943303 × 0.39 m = 841.0594509307888 px
841.0594509307888 px / 21.5656269469433 px/m = 39.0 m
```

Es decir, la calibración de v2 se comporta como si la regla midiera `39 m` en lugar de `0.39 m`. El `resultados.json` v3 declara `longitud_real_m: 0.39` y `sigma_longitud_m: 0.00041`; el v2 no guarda la longitud ni la unidad de entrada. Por lo tanto:

- **Confirmado:** la escala efectiva de v2 es 100 veces menor que la de v3 y es aritméticamente equivalente a usar `39 m` para el mismo tramo de píxeles.
- **Inferido:** la causa más probable es una conversión de unidades omitida o aplicada solo parcialmente en la versión 2 (por ejemplo, valor en centímetros tratado como metros).
- **No determinado:** si el usuario escribió `39`, `39 cm` o si el valor se pasó por CLI; v2 no almacena `entrada_usuario`.

Efectos confirmados en los archivos:

| Magnitud | v2 | v3 | Factor observado |
|---|---:|---:|---:|
| Escala | 21.5656 px/m | 2156.5627 px/m | 1/100 |
| `x_m` inicial | 0.2307325643 m | 0.0023073256 m | 100 |
| Amplitud | 2.0607 m | 0.020607 m | 100 |
| `x_max` | 2.0573 m | 0.020573 m | 100 |
| `v_max` | 15.8819 m/s | 0.158819 m/s | 100 |
| `a_max` | 122.3449 m/s² | 1.22345 m/s² | 100 |
| `Ec_max` | 13.9205 J | 0.0013920 J | 10000 |
| `T` | 0.814780 s | 0.814780 s | 1 |
| `ω` | 7.71151 rad/s | 7.71151 rad/s | 1 |
| `γ` | 0.0051536 1/s | 0.0051539 1/s | ≈1 |
| `k` con masa efectiva | 6.41218 N/m | 6.41218 N/m | 1 |
| Extensión estática esperada | 16.2384 cm | 16.2384 cm | 1 |

La amplitud, las posiciones, las velocidades y las aceleraciones escalan con `1/s`; las energías escalan con `1/s²`. El período, la frecuencia angular, el amortiguamiento y `k` no dependen de `s` en este pipeline, por eso coinciden. Esto es una verificación interna: la v2 no es un simple “formato viejo” con los mismos números; es una salida con una calibración distinta.

La incertidumbre de escala también cambia: v2 declara `0.0362629402332903 px/m` y v3 `4.276591946305244 px/m`. No debe compararse en valor absoluto sin considerar el factor 100. La incertidumbre relativa es aproximadamente `0.17 %` en v2 y `0.20 %` en v3.

### D.3. Compatibilidad y criterio de uso

- **v2:** debe tratarse como salida heredada. Su CSV en píxeles y su JSON de seguimiento son útiles para auditar el tracking, pero sus posiciones, amplitudes, velocidades, aceleraciones y energías en metros no deben compararse numéricamente con v3 ni usarse como resultado final sin corregir la escala.
- **v3:** es la salida más completa y trazable. Contiene la entrada del usuario, la calibración, la masa efectiva y los FPS declarados. Aun así, conserva limitaciones del pipeline: FPS no verificado, una sola repetición y una incertidumbre de escala propagada como sistemática común.
- **Compatibilidad de esquema:** `version_formato` es solo un entero. El HEAD actual todavía escribe `3`, pero agrega campos de etiquetas que no están en el v3 inspeccionado. Por lo tanto, un lector no puede validar el esquema solo con el número de versión.
- **Recomendación de auditoría:** identificar una salida por la terna `(version_formato, commit_git, presencia de campos)`; no por el nombre del ZIP ni por el entero de versión.

---

## Parte E — Tabla obligatoria de archivos

| Archivo | Formato | Información que contiene | Para qué sirve | Qué permite verificar |
|---|---|---|---|---|
| `informe.md` | Markdown UTF-8 | Resumen, calibración, entrada, FPS, resultados por video, seguimiento, calidad, energías, limitaciones | Lectura humana y presentación | Coherencia con JSON, presencia de trazabilidad, valores redondeados, advertencias |
| `resultados.json` | JSON v2/v3 | Procedencia, entrada, escala, masas, FPS, resultados por video y agregado | Consumo automático y auditoría | Commit, versión, escala, masas, `k`, `T`, amplitud, energías, estado |
| `*_px_tracking.json` | JSON v1 | Punto inicial, cuadros, recorte, método, resumen de detección, ruta del video | Trazabilidad del tracking | Cuadros totales/analizados, pérdidas, redetecciones, inicio y fin |
| `*_px.csv` | CSV | `t_s, x_px, y_px, sx_px, sy_px` | Conservar la trayectoria cruda en píxeles | 920 muestras, timestamps, punto inicial, igualdad v2/v3 |
| `*_m.csv` | CSV | `t_s, x_m, y_m, sx_m, sy_m` | Trayectoria calibrada para gráficos y ajuste | Escala efectiva, signo del eje, relación px→m, diferencia v2/v3 |
| `*_senal.png` | PNG 1350×1200 | Señal cruda y filtrada de `x`, `v`, `a` | Diagnóstico visual de la señal | Ruido, filtrado, saltos, coherencia de escalas |
| `*_ajuste.png` | PNG 1350×1350 | Datos y ajuste, residuo, energías `Ec`, `Ep`, `Et` | Diagnóstico visual del ajuste | Calidad del ajuste, estructura del residuo, comportamiento de energías |
| `fisica/context.md` | Markdown | Contexto experimental, Tracker/OPTR, calibración, masas | Interpretar el ZIP de física | Procedencia y supuestos del análisis independiente |
| `fisica/JUSTIFICACIONES.md` | Markdown | Metodología, unidades, derivadas, filtrado, incertidumbres | Justificar decisiones del análisis independiente | Supuestos, limitaciones y estado del trabajo |
| `fisica/tracking/R2 P3.txt` | Texto tabular | Exportación de Tracker | Fuente primaria del análisis independiente | Tiempos, posiciones, velocidades, datos faltantes |
| `fisica/resultados/R2 P3/resumen.json` | JSON | Resumen del análisis independiente | Contrastar resultados de física | `T`, `k`, masa efectiva, equilibrio, filtrado, conteos |
| `fisica/resultados/R2 P3/*.tsv` | TSV | Posiciones, velocidades, aceleraciones, períodos, amplitudes, energías, `k` | Recalcular o replotear el análisis independiente | Derivadas, filtrados, ajustes por ciclo |
| `fisica/resultados/R2 P3/*.png` | PNG | Gráficos del análisis independiente | Diagnóstico visual | Tendencias, comparaciones, ajustes, energías |

---

## Parte F — Limitaciones de esta auditoría

- **Inspección estática:** no se ejecutó el pipeline, no se abrió el video, no se reprocesaron cuadros y no se regeneraron los ZIP. Las conclusiones se basan en archivos, hashes, conteos, valores y código.
- **Imágenes:** no se realizó una inspección visual de los PNG. Se verificaron dimensiones, tamaños y hashes, y se describió el contenido que impone el código generador. No se evaluó la legibilidad real de ejes, etiquetas o curvas.
- **v2:** no conserva `entrada_usuario` ni la longitud de la regla, por lo que la causa exacta de la escala de `39 m` es inferida, no confirmada.
- **Rutas temporales:** `tracking.json` guarda una ruta a `AppData\Local\Temp`, que ya no es una referencia estable. No se verificó la existencia del video original.
- **Esquema:** no se encontró un JSON Schema ni un validador formal. La compatibilidad se evaluó por campos y valores, no por una especificación versionada.
- **ZIP de física:** es un análisis externo al agente. No se dispone del código que lo generó dentro del ZIP ni en el repositorio, y sus resultados no se usaron para validar numéricamente al agente.
- **Alcance físico:** esta auditoría verifica archivos y trazabilidad, no la validez experimental del ajuste ni la incertidumbre total del experimento. Esas preguntas corresponden a las auditorías 03 y 04.

---

## Conclusiones

1. Los ZIP del agente son consistentes en estructura: siete archivos, mismos nombres y mismos roles.
2. El tracking en píxeles es idéntico entre v2 y v3; la diferencia está en la calibración y en los metadatos.
3. La v2 tiene una escala efectiva 100 veces menor que la v3, compatible con haber usado `39 m` en lugar de `0.39 m`. Sus amplitudes y energías no deben usarse como resultados finales.
4. La v3 es la salida más completa: permite reconstruir entrada, escala, masas, FPS y procedencia. Sin embargo, su `version_formato: 3` no es suficiente para identificar el esquema actual, porque el HEAD agrega campos sin cambiar el número.
5. El ZIP de física es un análisis independiente, útil como contraste, pero no forma parte del pipeline del agente ni comparte su esquema.
6. Para una verificación reproducible se necesitan, además de estos ZIP, el video original, el código exacto del commit y, preferentemente, un manifiesto de archivos con hashes.
