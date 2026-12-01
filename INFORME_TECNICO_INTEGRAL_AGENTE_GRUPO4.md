# Informe técnico integral del Agente de Resortes

**Grupo 4**  
**Repositorio:** `C:\Users\crowl\agente-resorte-grupo4`  
**Commit auditado:** `1bb25ac` — «Modifico interfaz y marco datos obligatorios, la masa se ingresa por la preparación de vídeo»  
**Fecha de integración:** 2026-12-01  
**Documento:** informe técnico, manual de uso y guía de exposición  
**Estado:** revisión estática de código, auditorías y archivos de salida; no se ejecutaron experimentos nuevos ni se modificó el agente.

---

## 1. Resumen ejecutivo

El Agente de Resortes es una aplicación local para analizar videos de una masa suspendida de un resorte. El sistema convierte el video en una trayectoria en píxeles, calibra la escala espacial con una regla, ajusta un modelo de oscilación amortiguada y produce magnitudes físicas, incertidumbres, gráficos, un informe Markdown, un JSON y un ZIP descargable.

La arquitectura es modular y verificable: `main.py` orquesta el pipeline; `tracking.py` sigue la masa; `calibracion.py` convierte píxeles a metros; `señal.py` construye posición, velocidad y aceleración; `ajuste.py` ajusta el modelo y calcula energías; `calidad.py` reúne criterios de validez; `app.py` ofrece la interfaz Streamlit y el chat; `chatbot/` implementa la consulta bibliográfica local.

**Fortalezas principales**

- Separación clara entre detección, calibración, procesamiento, ajuste, calidad e informe.
- Trazabilidad de masa, escala, FPS, tramo analizado y versión del JSON.
- Uso de `lmfit` con covarianza, refit robusto y piso de ruido estimado por MAD.
- Incertidumbre de escala tratada como sistemática común y no como error independiente por video.
- Criterios de calidad independientes del χ² y agregación que separa incertidumbre estadística de sistemática.
- Chat numérico determinista sobre el JSON vigente y chat bibliográfico con evidencia citada.

**Riesgos y límites principales**

- La incertidumbre de tracking parte de un piso fijo de `0.29 px`; no es una medición completa del error visual en todos los videos.
- La incertidumbre de velocidad y aceleración calculada en `señal.incerteza_cruda()` no se propaga al resultado final del pipeline.
- El formato JSON se escribe con `version_formato: 3`, pero no se lee ni se valida en la interfaz actual.
- La ayuda de la interfaz menciona datos opcionales de masas y elongaciones, pero no se localizaron widgets que permitan ingresarlos; el código solo lee claves de sesión.
- Los ZIP v2 y v3 contienen la misma trayectoria en píxeles, pero escalas espaciales incompatibles: v2 es aproximadamente 100 veces menor que v3. No deben compararse energías ni amplitudes entre ambos sin corregir la escala.
- No hay lectura de ZIP históricos: el chat y el panel trabajan con la corrida vigente en `st.session_state["ultimo_analisis"]`.

**Conclusión breve:** el agente es una herramienta docente y experimental defendible para un análisis guiado, siempre que se expliciten sus límites, se use la escala correcta y no se presenten las incertidumbres del ajuste como incertidumbre total del experimento.

---

## 2. Alcance, fuentes y método

### 2.1 Alcance

Este informe integra seis auditorías previas y contrasta sus afirmaciones con el código del commit `1bb25ac`. No reemplaza una validación experimental con videos reales. Distingue explícitamente entre:

- **Confirmado por código:** existe una función, una rama de ejecución o un archivo que respalda la afirmación.
- **Inferido:** se deduce del flujo, pero no se ejecutó una prueba específica.
- **No verificado:** requiere interfaz, modelos, PDF, videos o datos externos no disponibles.
- **Contradicción o inconsistencia:** dos partes del sistema o de la documentación no coinciden.

### 2.2 Fuentes utilizadas

| Fuente | Contenido utilizado |
|---|---|
| `AUDITORIA_01_ARQUITECTURA.md` | Componentes, flujo, entradas/salidas y responsabilidades. |
| `AUDITORIA_02_ENTRADAS_Y_PARAMETROS.md` | Datos obligatorios, validaciones, propagación y unidades. |
| `AUDITORIA_03_PROCESAMIENTO_Y_FISICA.md` | Tracking, señal, ajuste, magnitudes, energías y fórmulas. |
| `AUDITORIA_04_INCERTIDUMBRES_Y_CALIDAD.md` | Incertidumbres, criterios de calidad y separación de conceptos. |
| `AUDITORIA_05_ARCHIVOS_ZIP.md` | Inventario, estructura y comparación de los ZIP v2/v3. |
| `AUDITORIA_06_CHATBOT_Y_LIMITACIONES.md` | Chat, resultados históricos, bibliografía y límites. |
| Código del repositorio | `main.py`, `app.py`, `tracking.py`, `calibracion.py`, `señal.py`, `ajuste.py`, `calidad.py` y `chatbot/`. |
| ZIP locales | `resultados_resorte.zip` (v2) y `resultados_resorte (1).zip` (v3). |
| Documentación del repo | `README.md`, documentos de estado y pruebas existentes. |

### 2.3 Método

1. Lectura de las seis auditorías y extracción de afirmaciones verificables.
2. Búsqueda dirigida de funciones, constantes, formatos y rutas en el código.
3. Contraste de fórmulas, unidades, condiciones de bloqueo y salidas.
4. Comparación de los ZIP v2/v3 por estructura, escala y valores.
5. Redacción didáctica con referencias `archivo:línea`.

No se modificó código, configuración, pruebas, videos ni ZIP. No se hicieron commits.

---

## 3. Arquitectura general y flujo de ejecución

### 3.1 Diagrama de flujo

```mermaid
flowchart TD
    A["Video MP4/AVI"] --> B["tracking.py"]
    B --> C["Tabla CSV en píxeles"]
    C --> D["calibracion.py"]
    R["Regla y escala del usuario"] --> D
    D --> E["Trayectoria en metros"]
    E --> F["señal.py"]
    F --> G["x, v, a crudas y filtradas"]
    G --> H["ajuste.py"]
    H --> I["Parámetros A, γ, ω, φ, C"]
    I --> J["cantidades: T, k, m_ef"]
    J --> K["calidad.py"]
    G --> L["Energías y máximos"]
    K --> M["main.py: informe.md y resultados.json"]
    L --> M
    M --> N["app.py: panel, descargas y ZIP"]
    M --> O["Chat numérico determinista"]
    P["Bibliografía local"] --> Q["chatbot/: búsqueda y evidencia"]
    Q --> O
```

### 3.2 Punto de entrada

- **CLI:** `main.py` define el pipeline y los argumentos en `main.py:1596-1835`. Ejecuta videos o trayectorias CSV y escribe `salidas/informe.md` y `salidas/resultados.json` (`main.py:1832-1835`).
- **Interfaz:** `app.py` es una aplicación Streamlit. El chat es la vista principal (`app.py:2401`), la preparación y el panel de informe son laterales, y el análisis se dispara desde el botón de confirmación (`app.py:4097-4194`).

### 3.3 Contratos de datos

| Etapa | Entrada | Salida | Referencia |
|---|---|---|---|
| Tracking | Video y punto inicial opcional | CSV `t_s,x_px,y_px,sx_px,sy_px` y JSON de metadatos | `tracking.py:193-460` |
| Calibración | Dos puntos, longitud real e incertidumbres | Escala `px/m` con metadatos y validación | `calibracion.py:341-392` |
| Señal | Tiempo y posición en metros | `x`, `v`, `a` crudas y filtradas | `señal.py:153-161` |
| Ajuste | `t`, `x`, `sx` | Parámetros y covarianza | `ajuste.py:15-66` |
| Resultados | Lista de análisis por video | JSON versionado | `main.py:1034-1248` |
| Informe | Resultados y advertencias | Markdown | `main.py:1251-1593` |
| ZIP | Archivos de `salidas/` | Paquete descargable | `app.py:4176-4192` |

### 3.4 Comunicación entre componentes

`main.py` importa las funciones de los módulos y las usa como pasos del pipeline (`main.py:17-26`). No hay microservicios ni base de datos para el análisis. La interfaz llama a `preanalizar_video()`, `analizar()`, `escribir_informe()` y `resultados_json()` (`app.py:24-26`). El chat no reanaliza el informe narrativo: consulta el JSON guardado en la sesión (`app.py:1320-1972`).

---

## 4. Entradas, parámetros y validaciones

### 4.1 Entradas obligatorias

| Dato | CLI | Interfaz | Validación principal |
|---|---|---|---|
| Video o trayectoria | `videos...` o `--trayectoria` | Adjuntar video(s) | Debe existir al menos un video o CSV (`main.py:1673-1674`). |
| Masa colgante | `--masa` o `--masa-g` | Chat/preparación | Grupo mutuamente excluyente y requerido (`main.py:1599-1601`). |
| Escala espacial | `--px-por-m` o `--regla-m` | Dos clics y longitud real | Grupo requerido (`main.py:1613-1616`). |
| Incertidumbre de escala | `--sigma-px-por-m` o `--sigma-regla-m` | Ingresada por chat | Obligatoria y positiva (`main.py:1679-1685`). |
| FPS | Declarado por el video, `--fps-real` o LED | Confirmación o verificación | Si no hay LED queda como declarado no verificado. |

### 4.2 Entradas opcionales

- Masa del resorte y su incertidumbre: `--masa-resorte`, `--masa-resorte-g`, `--sigma-masa-resorte` (`main.py:1604-1610`).
- Incertidumbre de la masa colgante: `--sigma-masa` (`main.py:1602-1603`).
- Punto inicial por video: `--punto NOMBRE X Y`, `--punto X Y` global o `--puntos JSON` (`main.py:1635-1638`).
- Instante inicial: `--desde`, `--t-punto` (`main.py:1639-1642`).
- Recorte: `--inicio`, `--fin`, `--sin-recorte`, `--ventana-inicio`, `--umbral-inicio` (`main.py:1648-1657`).
- Ventana Savitzky-Golay: `--ventana`, por defecto 11 (`main.py:1634`).
- Eje de oscilación: `--eje auto|x|y` (`main.py:1646-1647`).
- Umbral de residuo: `--residuo-max-pct`, por defecto 8 % (`main.py:1611-1612`).
- Chequeo estático: `--masas-estaticas`, `--elongaciones`, `--sigma-elongacion`, `--sigma-g` (`main.py:1658-1663`).
- Escala de referencia externa: `--escala-referencia-px-por-m` y su sigma; solo compara (`main.py:1625-1628`).
- LED de referencia temporal: `--video-led`, `--f-led`, `--roi` (`main.py:1630-1633`).

### 4.3 Conversión de unidades

- Masa: `--masa-g` se divide por 1000 al pasar a kg (`main.py:1666-1669`).
- Longitud: `calibracion.py` acepta `m`, `cm` y `mm` (`calibracion.py:15`, `calibracion.py:122-128`).
- Posición: `a_metros()` centra la trayectoria en la media y aplica la escala (`calibracion.py:485-504`).
- Tiempo: se corrige por FPS usado frente a FPS declarado (`main.py:641`).

### 4.4 Validaciones que bloquean

- Escala no finita o no positiva.
- Incertidumbre de escala ausente o no positiva.
- Incertidumbre relativa de escala superior al 20 % (`calibracion.py:282-287`).
- Marcas separadas menos de 20 px (`calibracion.py:249-253`).
- Advertencias de calibración sin confirmación explícita (`calibracion.py:305-323`).
- Menos de 20 cuadros en el tramo de análisis (`main.py:676-680`).
- Menos de 20 cuadros válidos para el ajuste (`main.py:684-689`).
- Fin anterior o igual al inicio (`main.py:672-675`).
- Punto inicial fuera del cuadro (`tracking.py:270-275`).
- Video sin FPS declarado (`tracking.py:212-214`).
- `--desde` sin punto inicial (`tracking.py:226-228`).

### 4.5 Validaciones que advierten

- Marcas entre 20 y 80 px: advertencia por incertidumbre de clic (`calibracion.py:254-255`).
- Incertidumbre relativa de escala mayor al 5 % (`calibracion.py:288-292`).
- Incertidumbre de clic mayor a 2 px (`calibracion.py:261-264`).
- Masa colgante mayor a 1 kg o menor a 5 g (`calidad.py:45-54`).
- Masa del resorte mayor que la masa colgante (`calidad.py:55-59`).
- Extensión estática esperada fuera de `[0,5; 50] cm` (`calidad.py:68-76`).
- FPS no verificado (`main.py:211-212`; `main.py:1578`).
- Amortiguamiento compatible con cero (`main.py:1536`).
- χ² fuera de 0,3–3 solo como diagnóstico (`main.py:1529-1533`).

### 4.6 Modo “k dinámica” y masa inferida

El chat permite ingresar una constante `k` medida independientemente y, en ciertos casos, inferir la masa colgante a partir de esa `k` y de los ajustes disponibles (`app.py:484-506`). Esta función debe usarse con cautela: la inferencia depende de que `k` sea realmente independiente y de que las masas del resorte estén bien medidas. El informe debe declarar el origen de la masa (`origen_masa_colgante` en `main.py:1196`).

### 4.7 Inconsistencia detectada en la entrada estática

La ayuda de la interfaz anuncia «datos de masas y elongaciones para una comprobación estática (al menos 3 pares)» (`app.py:411-414`). El código lee `masas_estaticas_texto`, `elongaciones_estaticas_texto`, `usar_sigma_elongacion` y `sigma_elongacion_m` (`app.py:3847-3850`) y los usa al construir `args` (`app.py:4028-4032`). Sin embargo, no se localizaron widgets que asignen esas claves de sesión. El dato puede existir por código previo o por manipulación manual de la sesión, pero no es una entrada normal de la interfaz actual. Se clasifica como **inconsistencia funcional**, no como error del ajuste.

---

## 5. Lectura de video, calibración y seguimiento

### 5.1 Lectura y tiempos

`tracking.trackear()` abre el video con OpenCV, exige FPS positivo y conserva el FPS declarado (`tracking.py:209-214`). El tiempo de cada fila es `i / fps` (`tracking.py:381`). El JSON de metadatos guarda `fps_declarado`, `cuadros_totales`, tamaño del cuadro, punto inicial, instante y resumen del seguimiento (`tracking.py:431-450`).

El FPS usado puede ser:

1. FPS medido con LED (`--video-led` y `--f-led`), con incertidumbre.
2. FPS informado a mano (`--fps-real`), sin incertidumbre.
3. FPS declarado por el archivo, sin verificación.

La prioridad está en `main.py:628-637`. Si se usa el FPS declarado, `fps_sigma` vale 0 y el informe debe mostrar la advertencia correspondiente (`main.py:211-212`).

El eje temporal se construye con el índice de cuadro, no con marcas de tiempo del contenedor: `t_declarado = i/fps_declarado` (`tracking.py:381`) y luego `t_uso = t_declarado·fps_declarado/fps_uso` (`main.py:639-641`). Por eso los tiempos dependen del FPS empleado; si se utiliza un `fps_uso` distinto del declarado inicialmente, todo el eje temporal se reescala. Ese cambio afecta magnitudes temporales derivadas como `T`, `ω` y `γ`, y también `k` cuando se calcula a partir de ellas como `m_ef(ω²+γ²)` (`ajuste.py:77-88`). Un `fps_sigma = 0` para FPS declarado o informado a mano sin referencia significa que la incertidumbre no se cuantificó, no que el FPS haya sido verificado experimentalmente; el estado de verificación y la advertencia correspondiente se conservan (`main.py:185-214`, `main.py:1198-1214`).

### 5.2 Calibración espacial

La fórmula implementada es:

$$
s = \frac{d_{px}}{L}
$$

con

$$
\sigma_s = s\sqrt{\left(\frac{\sigma_d}{d_{px}}\right)^2 + \left(\frac{\sigma_L}{L}\right)^2}
$$

donde `d_px` es la distancia entre los dos clics, `L` la longitud real de la regla y `σ_d = √2·σ_click` (`calibracion.py:341-363`). La escala se calcula una vez por corrida y se aplica a todos los videos; se asume el mismo setup (`main.py:1789-1794`).

La validación de calibración incluye:

- Escala finita y positiva.
- Incertidumbre positiva.
- Distancia mínima entre clics de 20 px.
- Advertencia si la distancia es menor a 80 px.
- Advertencia si la incertidumbre relativa de la escala supera 5 %.
- Bloqueo si supera 20 %.
- Advertencia si el cuadro implica dimensiones fuera de `[0,02; 20] m`.
- Posibilidad de confirmar advertencias explícitamente.

La escala de referencia externa solo se usa para comparar; no reemplaza ni corrige la escala calculada (`calibracion.py:99-119`).

### 5.3 Seguimiento de la masa

Hay dos modos:

1. **Punto seleccionado:** flujo óptico piramidal con verificación hacia atrás y plantilla como respaldo (`tracking.py:281-343`, `tracking.py:132-183`).
2. **MOG2:** detección automática de movimiento y asociación al candidato más cercano (`tracking.py:344-371`).

En el modo punto, el flujo óptico se prioriza. La plantilla solo se usa si el flujo nunca pudo inicializarse (`tracking.py:323-339`). Esto evita que la plantilla se enganche al fondo cuando la masa se mueve rápido. Se actualiza una plantilla cada 30 cuadros si la coincidencia es buena y coherente con el flujo (`tracking.py:316-322`).

Controles relevantes:

- `SIGMA_PX = 0.29` es un piso de incertidumbre (`tracking.py:7`).
- `SALTO_FACTOR = 4.0` y `SALTO_MIN_PX = 8.0` definen el filtro de saltos (`tracking.py:10-13`).
- Los cuadros perdidos se guardan como `NaN` (`tracking.py:384-386`).
- El resumen incluye detectados, perdidos, saltos descartados, múltiples candidatos, uso de flujo, uso de plantilla y redetecciones (`tracking.py:414-427`).

**Límite:** no hay re-identificación semántica de la masa, corrección de rotación, modelo de oclusión, Kalman ni detección explícita de la liberación. El tracking puede perder la masa o seguir un candidato equivocado; el informe solo puede advertirlo, no corregirlo.

---

## 6. Procesamiento de señal y selección del tramo

### 6.1 Relleno de huecos

`rellenar_nan()` interpola linealmente los `NaN` (`señal.py:14-20`). Es importante distinguir:

- **Ajuste:** usa solo cuadros con detección válida; no inventa datos en huecos (`main.py:683-701`).
- **Gráficos, cruces por cero y energías:** usan la señal recortada y, para la posición, la versión rellenada (`main.py:650-690`, `main.py:741-756`).

Esta decisión es metodológicamente correcta para el ajuste, pero puede introducir diferencias entre el ajuste y las series de energía si hay muchos huecos.

### 6.2 Derivadas y filtro

La cadena implementada es:

1. `v_c = np.gradient(x, t)`.
2. `a_c = np.gradient(v_c, t)`.
3. `x_f = savgol_filter(x, ventana, orden)`.
4. `v_f = savgol_filter(np.gradient(x_f, t), ventana, orden)`.
5. `a_f = savgol_filter(np.gradient(v_f, t), ventana, orden)`.

Referencia: `señal.py:142-161`.

La ventana por defecto es 11 y el orden 3. `filtrar()` recorta la ventana si es mayor que la serie (`señal.py:147-150`). No se fuerza explícitamente que la ventana sea impar; una ventana par puede ser rechazada por `savgol_filter`. La interfaz usa 11 por defecto y no expone un control visible de ventana en el flujo principal.

### 6.3 Comparación crudo/filtrado

`comparar_crudo_filtrado()` calcula el RMS de la diferencia entre señal cruda y filtrada para `x`, `v` y `a` (`señal.py:171-189`). Es un diagnóstico de cuánto mueve el filtro, no una validación física. El informe lo presenta como tabla (`main.py:1497-1503`).

### 6.4 Inicio del tramo

`detectar_inicio_detalle()` busca el inicio de la oscilación sostenida:

- Estima la frecuencia dominante con FFT en el tramo final (`señal.py:23-44`).
- Filtra la señal en una banda alrededor de esa frecuencia con Butterworth (`señal.py:85-94`).
- Calcula la envolvente con Hilbert (`señal.py:94`).
- Suaviza la envolvente con una media móvil causal (`señal.py:99-102`).
- Compara contra un umbral relativo a la amplitud final (`señal.py:103-112`).
- Exige una corrida sostenida de `n_ventana` muestras (`señal.py:113-117`).
- Compensa el retardo de media ventana (`señal.py:124-132`).

El inicio puede ser automático, manual (`--inicio`) o desactivado (`--sin-recorte`). El informe conserva el inicio automático y el usado (`main.py:652-675`).

### 6.5 Efecto de borde

El filtro Savitzky-Golay no trata igual los extremos. El pipeline excluye medio ancho de ventana para `Et inicial`, `Et final` y `ΔEt`, y compara contra la solución analítica (`main.py:748-803`). No se modifican `T`, `k` ni las series de energía de los gráficos; solo se desplaza la ventana de lectura de las energías inicial/final (`main.py:1492-1495`).

---

## 7. Modelo físico y ajuste

### 7.1 Modelo

El modelo ajustado es:

$$
x(t) = A e^{-\gamma t}\cos(\omega t + \phi) + C
$$

Implementación: `ajuste.py:10-12`.

| Parámetro | Significado | Unidad |
|---|---|---|
| `A` | Amplitud inicial de la oscilación | m |
| `γ` | Coeficiente de amortiguamiento | 1/s |
| `ω` | Frecuencia angular amortiguada | rad/s |
| `φ` | Fase inicial | rad |
| `C` | Posición de equilibrio | m |

### 7.2 Estrategia de ajuste

1. Semilla de `ω` por FFT (`ajuste.py:31-34`).
2. Primer ajuste ponderado con `1/sx` (`ajuste.py:42`).
3. Estimación de ruido extra por MAD de los residuos (`ajuste.py:43-47`).
4. `sx_eff = sqrt(sx² + sigma_extra²)` (`ajuste.py:47`).
5. Segundo ajuste con `soft_l1` y `f_scale=1.0` (`ajuste.py:53-57`).
6. Conservación de covarianza y parámetros (`ajuste.py:58-66`).
7. χ² estándar con `sx_eff` para diagnóstico (`ajuste.py:64-65`).

`γ` y `A` tienen cota inferior 0 (`ajuste.py:39-40`). No hay cota de positividad explícita para `ω`; `maximos()` lanza un error si `ω ≤ 0` (`ajuste.py:183-184`), pero `cantidades()` podría producir un período negativo si el ajuste devolviera `ω < 0`. En la práctica, la semilla FFT y el modelo suelen mantener `ω > 0`, pero no es una garantía formal.

### 7.3 Incertidumbres del ajuste

`parametros_con_incerteza()` usa `correlated_values` con la covarianza del ajuste (`ajuste.py:69-74`). Esto propaga correlaciones entre `A`, `γ`, `ω`, `φ` y `C` a las magnitudes derivadas. Es una de las fortalezas técnicas del agente.

### 7.4 Cantidades derivadas

Implementación: `ajuste.py:77-88`.

$$
T = \frac{2\pi}{\omega}
$$

$$
\omega_0^2 = \omega^2 + \gamma^2
$$

$$
k_{con\_mef} = m_{ef}\,\omega_0^2
$$

$$
k_{sin\_mef} = m\,\omega_0^2
$$

$$
m_{ef} = m + \frac{m_r}{3}
$$

La constante `k` informada como principal es la que incluye masa efectiva (`main.py:1042-1043`). La variante sin masa efectiva se conserva para comparación.

### 7.5 k estática

`k_estatico()` ajusta una recta `F = k·e` con `F = m·g`, mínimo 3 puntos, y propaga:

- dispersión de la recta;
- incertidumbre de `g`;
- incertidumbre de cada elongación si se informa.

Referencia: `ajuste.py:91-109`.

`chequeo_periodo()` compara el período medido con el predicho usando `k_estática`, con y sin masa efectiva, y clasifica por `z` (`ajuste.py:112-147`). Es un chequeo de consistencia, no una validación experimental completa.

### 7.6 Lo que el ajuste no hace

- No corrige sesgos sistemáticos del tracking.
- No modela fricción dependiente de velocidad, histéresis ni no linealidad del resorte.
- No incorpora la incertidumbre de la posición detectada más allá de `sx` y del piso MAD.
- No ajusta simultáneamente varios videos.
- No impone positividad a `ω`.
- No demuestra que el modelo sea el mecanismo físico correcto: solo evalúa su capacidad de describir la señal.

---

## 8. Magnitudes derivadas, máximos y energías

### 8.1 Máximos analíticos

`maximos()` calcula el primer máximo de `|x|`, `|v|` y `|a|` de la solución ajustada, con instante y posición (`ajuste.py:173-217`).

- Envolvente: `A·e^{-γt}`.
- `|v|max = A·√(ω² + γ²)·e^{-γt}`.
- `|a|max = A·(ω² + γ²)·e^{-γt}`.
- Los tiempos se obtienen de las fases `θ = nπ`, `θ_v = atan2(ω, γ)` y `θ_a = atan2(2γω, γ² − ω²)`.

### 8.2 Energías

Implementación: `ajuste.py:150-170`.

$$
E_c = \frac{1}{2}m_{ef}v^2
$$

$$
E_p = \frac{1}{2}k(x-C)^2
$$

$$
E_t = E_c + E_p
$$

La escala y el FPS se aplican como factores correlacionados para no duplicar incertidumbres (`ajuste.py:162-167`). La energía total no es constante: decae con el amortiguamiento. El informe no integra el trabajo de la fuerza de amortiguamiento; informa el cambio de energía mecánica (`app.py:1759`).

### 8.3 Diagnóstico de borde

El pipeline compara la energía total de los datos con la solución analítica:

- Sin exclusión de bordes.
- Con exclusión de medio ancho de ventana.
- Media y máximo absoluto relativo en los primeros y últimos 0,5 s.

Referencia: `main.py:748-803`, presentación en `main.py:1460-1495`.

### 8.4 Extensión estática esperada

`extension_estatica()` calcula `x_eq = m·g/k` (`calidad.py:63-65`). En el pipeline se usa `x_eq = extension_estatica(m, c["k_con_mef"])` (`main.py:735`). Es decir, se usa la masa colgante `m`, no `m_ef`, pero se usa la `k` calculada con `m_ef`.

Esto puede ser correcto si `k` se interpreta como constante elástica del resorte y `x_eq` como extensión bajo el peso colgante. Sin embargo, el texto del informe dice «x_eq = m·g/k con la k que incluye la masa efectiva» (`main.py:1294-1296`), lo que puede inducir a pensar que también se usó `m_ef`. Es una **ambigüedad de interpretación**, no necesariamente un error aritmético. Debe explicarse en la defensa.

---

## 9. Incertidumbres y propagación

### 9.1 Mapa general

| Magnitud | Origen de incertidumbre | Propagación implementada | Referencia |
|---|---|---|---|
| `m` | Balanza | `ufloat` y etiqueta común | `main.py:560`, `main.py:692-697` |
| `m_r` | Balanza | `ufloat` y etiqueta común | `main.py:561`, `main.py:695-697` |
| `m_ef` | `m + m_r/3` | `sqrt(σ_m² + (σ_r/3)²)` | `main.py:95-116` |
| `s` | Regla, clics | `σ_s` como factor común | `calibracion.py:341-363`, `main.py:40-50` |
| `x`, `A`, `C`, `v` | Escala | Factor común de escala (lineal en `x`/`v`; cuadrático en energías) | `main.py:732-746` |
| `T`, `ω`, `γ` | Ajuste y FPS | Covarianza y factor de FPS | `main.py:721-729`, `ajuste.py:69-74` |
| `k` | `m_ef`, `ω`, `γ` | `ufloat` con correlaciones | `ajuste.py:77-88` |
| `Ec`, `Ep`, `Et` | `m_ef`, `k`, `v`, `C`, escala, FPS | `ufloat` correlacionados | `ajuste.py:150-170` |
| `T` por cruces | Cruces interpolados | Media y desvío por ciclo | `calidad.py:79-127` |
| Agregado | Repeticiones | σ_est, σ_sis, σ_tot e IC95 | `main.py:948-985` |

### 9.2 Incertidumbre de escala

La escala se calcula y almacena como `s = d_px/L` en **px/m**. Para convertir desplazamientos a metros se usa su inversa, `1/s` en m/px: `x_m = (x_px - x0_px)/s` (`calibracion.py:493`). Conviene distinguir el valor nominal de `s` de su incertidumbre relativa `σ_s/s`: una escala nominal incorrecta desplaza el resultado, mientras que `σ_s/s` cuantifica la incertidumbre de la conversión espacial.

Manteniendo constantes el tiempo y los parámetros del ajuste, la posición física, la amplitud y la velocidad dependen linealmente de la conversión `1/s`; la aceleración también, porque se obtiene derivando dos veces respecto del tiempo. Las energías cinética y potencial dependen cuadráticamente de esa conversión, ya que involucran `v²` y `(x-C)²`; a primer orden, su incertidumbre relativa por escala es aproximadamente `2σ_s/s` (`ajuste.py:150-170`).

La escala se propaga como una **sistemática común**: el mismo factor afecta a todos los videos de la corrida. Por eso no se divide por `√N` en el agregado (`main.py:550-569`, `main.py:948-985`). En el pipeline se aplica a `x`, `A`, `C`, `v` y energías según corresponda (`main.py:40-50`, `main.py:732-746`). No se inyecta en el ajuste temporal: por sí sola no modifica `T`, `ω` ni `γ`, y la `k` dinámica calculada como `m_ef(ω²+γ²)` no recibe la escala (`main.py:83-90`, `ajuste.py:77-88`).

### 9.3 Incertidumbre de FPS

Si hay FPS verificado con LED, se propaga como factor común (`main.py:723-729`). Si el FPS es declarado, `fps_sigma` es 0 y no se inventa una incertidumbre (`main.py:636-637`); ese cero significa “no cuantificada”, no “error nulo”. Esto es correcto desde el punto de vista de no fabricar datos, pero significa que la incertidumbre total puede estar subestimada cuando no se verificó el tiempo.

### 9.4 Piso de ruido y covarianza

El ajuste no confía ciegamente en `σx`: estima un piso adicional por MAD y lo suma en cuadratura (`ajuste.py:43-47`). Luego usa pérdida robusta (`soft_l1`) para reducir el peso de outliers (`ajuste.py:53-57`). La covarianza del ajuste se conserva y se usa en las magnitudes derivadas (`ajuste.py:69-74`). Esto es más defensible que reportar solo el error formal de `lmfit` con pesos ideales.

### 9.5 Incertidumbres no propagadas o no verificables

- Sí se propagan la escala espacial, el FPS verificado, las masas y la covarianza del ajuste en las magnitudes que el pipeline calcula con `ufloat`: `corr_escala` y `corr_fps` actúan como factores comunes, y `T`, `k` y las energías reciben la covarianza de los parámetros (`main.py:721-746`, `ajuste.py:150-170`).
- No se propaga explícitamente la incertidumbre de `v` y `a` calculada mediante diferencias finitas: `señal.incerteza_cruda()` calcula `σv` y `σa` (`señal.py:164-168`), pero `main.py` no la usa para las energías ni para el informe y no genera arreglos punto a punto de `σv` o `σa`. Por eso, la incertidumbre de `v` y `a` no está cuantificada punto a punto en el resultado; las magnitudes de ajuste y las energías tienen sus propias componentes (covarianza, masa, FPS/escala), pero no una propagación completa de `σx` por diferencias finitas.
- Esa ausencia es una limitación del tratamiento de incertidumbres: no implica que los valores de `v` y `a` sean incorrectos, pero su incertidumbre reportada es parcial y no debe presentarse como completa.
- No se modela la correlación entre errores de tracking de cuadros consecutivos.
- No se incluye una incertidumbre por distorsión de lente, perspectiva o rotación.
- No se incluye una incertidumbre por FPS declarado si no hay LED.
- No se incluye una incertidumbre por calibración externa; la referencia solo compara.
- La incertidumbre de `g` sí queda incluida dentro de `x_eq` porque `extension_estatica()` usa `ufloat(9.81, 0.01)` (`calidad.py:63`), pero no se usa para recalcular `k` ni otras magnitudes.
- La incertidumbre de la elongación estática solo se usa si se informa; si no, el informe lo advierte (`main.py:1581`).

### 9.6 Agregado de repeticiones

`agregado()` calcula:

- media nominal;
- `σ_est = desvío muestral / √N` si `N ≥ 2`;
- `σ_sis` a partir de componentes comunes (`TAG_COMUN`);
- `σ_tot = sqrt(σ_est² + σ_sis²)`;
- IC95 con t de Student si `2 ≤ N < 10`.

Referencias: `main.py:948-985`, `calidad.py:178-193`.

Solo se agregan repeticiones con estado `aceptable` (`main.py:988-993`). Si no hay ninguna, no se calcula promedio (`main.py:1242-1247`). Esto evita promediar resultados que el propio sistema considera no confiables.

---

## 10. Calidad, estados y trazabilidad

### 10.1 Criterios de estado

`estado_video()` usa criterios independientes del χ² (`main.py:536-547`):

- `perdidos_analisis ≤ 5 %`;
- `ciclos ≥ 5`;
- `muestras_T ≥ 10`;
- `RMS residuo / amplitud ≤ 8 %` (configurable).

Se marca `inválido` si:

- el estado previo era inválido;
- se perdió más de 30 % del tramo;
- hay menos de 5 ciclos;
- el ajuste es singular.

Referencia: `main.py:536-547`, `main.py:897-901`.

El χ² reducido se sigue mostrando, pero no decide el estado (`main.py:1395-1400`). La regla vieja se conserva solo para comparación (`main.py:523-533`).

Precisión estadística: el χ² estándar se calcula con `sx_eff = sqrt(sx² + sigma_extra²)`, donde `sigma_extra` se estima por MAD a partir de los residuos del ajuste inicial (`ajuste.py:42-47`, `ajuste.py:61-65`). Como ese piso de ruido se obtiene de los mismos residuos que luego se usan para evaluar la bondad, el χ² no es una validación estadística completamente independiente del ajuste. Sirve como indicador diagnóstico de consistencia relativa bajo el modelo y los errores elegidos, pero no demuestra por sí solo que el modelo sea correcto. Además, con pérdida robusta `soft_l1`, `redchi` no es un χ² estándar; el código conserva `redchi_estandar` con `sx_eff` para el diagnóstico (`ajuste.py:59-65`).

### 10.2 Chequeos independientes

Estos chequeos no dependen del umbral de χ², aunque varios reutilizan los residuos del mismo ajuste; no deben interpretarse como validaciones externas e independientes del modelo.

- Período por cruces por cero interpolados (`calidad.py:79-127`).
- Comparación `T` ajuste vs `T` cruces, con alerta si la diferencia supera `3·SEM` o 0,1 % (`main.py:824-840`).
- RMS residual y porcentaje de amplitud (`main.py:821-822`).
- Amortiguamiento compatible con cero (`main.py:1068-1069`).
- Inicio manual vs automático (`main.py:1552-1561`).
- Energía de borde contra solución analítica (`main.py:1460-1495`).

### 10.3 Estados y comunicación

| Estado | Significado | Efecto |
|---|---|---|
| `aceptable` | Cumple todos los criterios de calidad. | Puede entrar al agregado. |
| `revisar` | El ajuste existe, pero algún criterio no se cumple. | Se muestra, no se agrega. |
| `inválido` | No hay ajuste confiable o faltan demasiados datos. | No se reportan magnitudes de ajuste. |

El informe enumera las limitaciones automáticas y los motivos (`main.py:1513-1591`). Los estados no deben interpretarse como una verdad física absoluta: son reglas operativas.

### 10.4 Pruebas existentes

En la etapa de auditoría se informó una suite de 51 pruebas unitarias sin fallos. No se repitieron en esta integración para no introducir ejecuciones nuevas. Las pruebas cubren calibración, calidad, chat, evidencia, embeddings, índice, PDF y flujo principal; no sustituyen una validación con videos reales.

---

## 11. Informe, JSON y ZIP

### 11.1 Informe Markdown

`escribir_informe()` genera un documento con:

- resumen y datos de entrada;
- calibración y FPS;
- resultados por video;
- seguimiento;
- calidad del ajuste;
- chequeos independientes;
- resultado agregado;
- máximos y energías;
- diagnóstico de borde;
- señal cruda vs filtrada;
- comparación con `k` estática;
- observaciones y limitaciones.

Referencia: `main.py:1251-1593`.

### 11.2 JSON de resultados

`resultados_json()` devuelve una estructura versionada con:

- `version_formato: 3` (`main.py:1174`);
- fecha, comando, commit, Python, plataforma y versiones (`main.py:1179-1187`);
- `entrada_usuario` (`main.py:1181`);
- `escala`, `masas`, `masa_efectiva`, `fps` (`main.py:1187-1214`);
- un objeto por video con seguimiento, ajuste, energía y alertas (`main.py:1098-1163`);
- `resultado_agregado` (`main.py:1221-1247`).

El JSON está pensado para humanos y programas, pero no es un formato autodescriptivo completo: algunas claves dependen de la versión del código.

### 11.3 ZIP

La interfaz escribe los archivos de `salidas/` en un ZIP en memoria y los ofrece como descarga (`app.py:4176-4192`, botones en `app.py:4313-4334`). El ZIP contiene:

- `informe.md`;
- `resultados.json`;
- CSV de trayectoria en píxeles y metros;
- JSON de tracking;
- PNG de señal y ajuste;
- otros archivos generados por el análisis.

No hay lectura de ZIP históricos en `app.py`, `main.py` ni `chatbot/`. La única apertura localizada de `zipfile.ZipFile` es de escritura (`app.py:4183`). El chat usa `st.session_state["ultimo_analisis"]` (`app.py:4186-4193`), que se pierde al reiniciar o cambiar la sesión.

### 11.4 Versión del formato

- `tracking.py` escribe `version_formato: 1` en los metadatos de tracking (`tracking.py:431-432`).
- `main.py` escribe `version_formato: 3` en `resultados.json` (`main.py:1174`).
- La interfaz y el chat no leen ni validan `version_formato` antes de consumir un JSON. Esto limita la compatibilidad hacia atrás y explica por qué un ZIP viejo no se carga automáticamente.

---

## 12. Interfaz, chat y bibliografía

### 12.1 Flujo de la interfaz

1. El usuario adjunta uno o más videos en el chat (`app.py:2527-2547`).
2. La preparación permite marcar la regla y el punto de la masa.
3. El chat solicita longitud de regla, masas, FPS y datos opcionales (`app.py:397-420`).
4. Al confirmar, `app.py` llama a `analizar()` por video y reutiliza trayectorias ya calculadas (`app.py:4097-4161`).
5. Se generan informe, JSON y ZIP (`app.py:4167-4194`).
6. El panel muestra resultados, gráficos y descargas (`app.py:4217-4350`).

### 12.2 Chat numérico

`responder_chat_resultados()` responde con valores literales del JSON de la corrida vigente (`app.py:1320-1972`). No consulta bibliografía para resultados numéricos. Reconoce magnitudes como período, frecuencia, amortiguamiento, `k`, amplitud, máximos, energías y seguimiento (`app.py:1278-1317`). Es determinista y verificable, pero limitado a las claves y formatos que conoce.

### 12.3 Chat bibliográfico

`responder_chat_bibliografia()` usa `chatbot.generation.answer_question()` (`app.py:1975-2000`). El backend:

- busca en un índice local;
- selecciona evidencia;
- valida citas;
- usa Ollama con `qwen2.5:7b` si está disponible;
- si Ollama falla, puede mostrar una cita textual verificada (`app.py:2027-2031`).

La configuración y la preparación se describen en `README.md:15-33`. Sin índice o sin modelo, el chat bibliográfico no funciona completo. Esto no afecta el análisis de videos.

### 12.4 Panel de informe

El panel consume `analisis["resultados"]` y asume claves como `escala["sigma"]` y `escala["origen"]` (`app.py:4282-4287`). Es menos tolerante que el chat, que usa accesos más defensivos. Un JSON con esquema incompleto puede romper el panel aunque el chat pueda responder parte de la consulta. No se verificó en navegador el comportamiento con v2.

### 12.5 Lo que el chat no hace

- No lee ni interpreta `informe.md` como texto narrativo.
- No carga ZIP históricos.
- No reemplaza el juicio experimental.
- No garantiza respuestas abiertas sobre cualquier tema: el chat numérico está acotado y el bibliográfico depende de la evidencia recuperada.
- No analiza videos nuevos sin pasar por el flujo de preparación y confirmación.

---

## 13. Comparación de los ZIP v2 y v3

### 13.1 Identificación

| ZIP | Versión | Commit | Escala |
|---|---|---|---|
| `resultados_resorte.zip` | v2 | `f798a0b` | `21.5656269469433 ± 0.0362629402332903 px/m` |
| `resultados_resorte (1).zip` | v3 | `c8214e2` | `2156.5626946943303 ± 4.276591946305244 px/m` |

### 13.2 Diferencias de estructura

| Campo | v2 | v3 |
|---|---|---|
| `entrada_usuario` | No | Sí |
| `masa_efectiva` | No | Sí |
| `escala.sigma` | Sí | Sí |
| `escala.incerteza` | No | Sí |
| `version_formato` | Formato anterior | 3 |

### 13.3 Diferencias numéricas

| Dato | v2 | v3 |
|---|---:|---:|
| Amplitud | `2.0607 ± 0.0056 m` | `0.020606918826429663 m` |
| `Ec_max` | `13.9205 J` | `0.0013920493166458391 J` |
| `Et inicial` | `13.5339 J` | `0.0013533938074099298 J` |
| `posicion_de_equilibrio` | `0.0251696 m` | `0.0002516383 m` |
| `extension_estatica_esperada` | `16.238 cm` | `16.238 cm` |

### 13.4 La causa: escala incompatible

La escala de v2 es aproximadamente 100 veces menor que la de v3. Como las posiciones en metros son inversamente proporcionales a `px/m`, las longitudes y amplitudes de v2 son aproximadamente 100 veces mayores. Las energías, que dependen de `v²` y `x²`, son aproximadamente 10 000 veces mayores. Esto explica los valores de `Ec_max` y `Et` sin necesidad de suponer una física distinta.

### 13.5 Prueba de que la trayectoria en píxeles es la misma

El archivo `_px.csv` de ambos ZIP es idéntico:

- SHA256: `37606EA92AE221296ACF3A3688BDCC13547E3C32555B3BF0E5C88C8BA507749C`.

Por lo tanto, la diferencia no está en el tracking ni en la cantidad de cuadros: está en la calibración aplicada. La extensión estática esperada coincide en ambos (`16.238 cm`), lo que refuerza que el modelo y las masas son compatibles y que el problema es la escala.

### 13.6 Criterio de uso

- Usar v3 para el análisis actual y para comparar con el código del commit auditado.
- No mezclar energías, amplitudes o velocidades de v2 y v3.
- Si se necesita recuperar v2, documentar su escala y corregirla antes de comparar.
- No presentar v2 como “equivalente” a v3: los archivos no son intercambiables.

---

## 14. Limitaciones, contradicciones y puntos no verificables

### 14.1 Contradicciones e inconsistencias

| ID | Hallazgo | Evidencia | Clasificación | Tratamiento recomendado |
|---|---|---|---|---|
| C1 | La ayuda anuncia chequeo estático opcional, pero no se ven widgets para cargarlo. | `app.py:411-414`, `app.py:3847-3850`, `app.py:4028-4032` | Inconsistencia funcional | Aclarar en la defensa que la entrada estática no está disponible en la UI actual o completar los widgets. |
| C2 | `x_eq` usa `m` pero `k_con_mef`; el texto puede sugerir `m_ef`. | `main.py:735`, `main.py:1294-1296`, `calidad.py:63-65` | Ambigüedad física | Explicar que `k` es la constante del resorte y que la extensión bajo el peso colgante usa `m`; si se modela el peso propio del resorte, debería discutirse aparte. |
| C3 | v2 y v3 tienen la misma trayectoria en píxeles pero escalas incompatibles. | ZIP v2/v3, hash del `_px.csv`, tablas de la sección 13 | Contradicción de datos | Usar v3; no comparar energías sin corregir escala. |
| C4 | `version_formato` se escribe pero no se lee. | `main.py:1174`, `tracking.py:432`; ausencia de lectura en `app.py`/`chatbot/` | Deuda de compatibilidad | Validar versión antes de consumir JSON; migrar v2. |
| C5 | `incerteza_cruda()` existe, pero no se usa en el pipeline final. | `señal.py:164-168`; no hay llamadas en `main.py` | Cobertura incompleta | No afirmar que σv/σa se propagan completamente. |
| C6 | El panel usa accesos directos a `escala["sigma"]` y `escala["origen"]`; el chat es más tolerante. | `app.py:4282-4287` | Fragilidad de interfaz | Validar esquema antes de mostrar el panel. |
| C7 | `SIGMA_PX = 0.29` es un piso fijo; no mide todo el error visual. | `tracking.py:7`, `tracking.py:380` | Limitación metodológica | Presentarlo como piso, no como incertidumbre total de tracking. |
| C8 | No hay cota explícita de `ω > 0` en el ajuste. | `ajuste.py:36-40`, `ajuste.py:183-184` | Validación incompleta | Agregar cota o validación antes de `cantidades()`. |
| C9 | La ventana Savitzky-Golay no se fuerza impar. | `señal.py:147-150` | Robustez de entrada | Validar paridad y rango en UI/CLI. |

### 14.2 Limitaciones confirmadas por código

- No corrección de rotación, perspectiva ni distorsión de lente.
- No escalas separadas para `x` e `y`.
- No detección de liberación basada en evento físico; el inicio es heurístico.
- No re-identificación de la masa tras oclusión prolongada.
- No PTS variable ni FPS variable.
- No análisis de incertidumbre por resolución espacial más allá de `SIGMA_PX`.
- No propagación de `σv` y `σa` desde diferencias finitas al resultado final.
- No comparación automática con un modelo físico alternativo.
- No lectura de ZIP históricos.
- No validación de `version_formato` al consumir JSON.
- No uso de una base de datos para análisis; la sesión es efímera.

### 14.3 Puntos no verificados

- Comportamiento real de la interfaz en navegador y en 1920×1080.
- Funcionamiento de Ollama, `qwen2.5:7b` y BGE-M3 en un equipo limpio.
- Calidad del índice bibliográfico y de los PDF/OCR.
- Comportamiento con videos reales, mala iluminación, oclusiones y fondo no uniforme.
- Límite práctico de 200 MB y tiempos de espera.
- Persistencia tras reinicio de Streamlit.
- Compatibilidad real del panel con un JSON v2.
- Procedencia exacta de la calibración de v2 y v3 más allá de los metadatos.
- Que las 51 pruebas sigan pasando en el entorno actual; no se repitieron aquí.

---

## 15. Conclusiones y recomendaciones

### 15.1 Conclusiones

1. El agente tiene una arquitectura comprensible y defendible para un trabajo práctico de física experimental.
2. El pipeline distingue correctamente datos crudos, interpolados, filtrados y ajustados.
3. El ajuste robusto con covarianza y piso MAD es una decisión metodológica sólida.
4. La calidad no depende del χ² como prueba independiente: se usan pérdidas, ciclos, muestreo y residuo relativo; el χ² queda como diagnóstico condicionado por `sigma_extra`.
5. La incertidumbre relativa de escala se trata como sistemática común en posiciones, velocidades y energías; no se inyecta en `T`, `ω`, `γ` ni en la `k` dinámica.
6. La agregación separa dispersión entre repeticiones de errores comunes.
7. El chat numérico es determinista y trazable; el bibliográfico es acotado y basado en evidencia.
8. Las principales deudas son la compatibilidad de ZIP, la UI estática, la positividad de `ω`, la propagación de σv/σa y la documentación de `x_eq`.
9. v2 y v3 no son comparables sin corregir la escala; la misma trayectoria en píxeles produjo resultados en metros y joules incompatibles.
10. El sistema es útil como herramienta guiada, no como “caja negra” que reemplaza la validación experimental.

### 15.2 Recomendaciones técnicas

- Leer y validar `version_formato` antes de consumir un JSON.
- Implementar un importador de ZIP históricos o una migración explícita v2 → v3.
- Añadir widgets reales para masas y elongaciones estáticas o retirar la promesa de la ayuda.
- Validar `ω > 0` antes de calcular `T`, `k` y máximos.
- Propagar `σv` y `σa` desde `señal.py` o documentar formalmente por qué no se hace.
- Explicar en el informe que `SIGMA_PX` es un piso y que el error de tracking puede ser mayor.
- Validar la paridad y el rango de la ventana Savitzky-Golay.
- Incorporar una calibración de distorsión o, al menos, una advertencia si se detecta perspectiva.
- Unificar el acceso al JSON entre chat y panel.
- Añadir una prueba de integración con un ZIP v2 y otra con un JSON incompleto.
- Documentar la diferencia entre `x_eq = m·g/k` y una posible extensión con masa efectiva.

### 15.3 Recomendaciones de uso

- Usar un video con fondo uniforme, iluminación estable y masa claramente visible.
- Marcar puntos de regla bien separados (idealmente más de 80 px).
- Verificar FPS con LED si el tiempo es crítico.
- Revisar el estado de calidad antes de usar `k` o energías.
- No promediar repeticiones en estado `revisar`.
- Guardar el ZIP v3 y no mezclarlo con v2.
- En la exposición, separar claramente “lo que el código hace”, “lo que el modelo supone” y “lo que no se verificó”.

---

# Materiales didácticos A-F

## Material A. Glosario

| Término | Definición |
|---|---|
| Amplitud `A` | Máximo inicial de la oscilación ajustada, en metros. |
| Amortiguamiento `γ` | Tasa de decaimiento exponencial de la amplitud, en `1/s`. |
| Frecuencia angular `ω` | Frecuencia de la oscilación amortiguada, en `rad/s`. |
| Fase `φ` | Desfase inicial del coseno ajustado, en rad. |
| Equilibrio `C` | Centro de la oscilación ajustada, en metros. |
| `m_ef` | Masa efectiva `m + m_r/3`, en kg. |
| `k_con_mef` | Constante elástica calculada con masa efectiva, en N/m. |
| `k_sin_mef` | Constante elástica calculada solo con masa colgante, en N/m. |
| Escala `s` | Píxeles por metro, `px/m`; la conversión a metros usa su inversa, `1/s`. |
| `σ_s` | Incertidumbre de la escala; su efecto relativo es `σ_s/s`. |
| `SIGMA_PX` | Piso mínimo de incertidumbre de tracking, 0,29 px. |
| `σ_extra` | Ruido adicional estimado por MAD en el ajuste. |
| χ² reducido | Medida de bondad de ajuste ponderada; aquí es diagnóstico, no criterio único ni prueba independiente porque usa `sigma_extra` estimado de los residuos. |
| Estado `aceptable` | Cumple los criterios operativos de calidad. |
| Estado `revisar` | Ajuste existente pero con algún criterio incumplido. |
| Estado `inválido` | No hay ajuste confiable o faltan demasiados datos. |
| IC95 | Intervalo de confianza del 95 % de la media. |
| ZIP v2/v3 | Paquetes de salida de distintas versiones; no son intercambiables. |
| RAG | Recuperación de evidencia bibliográfica antes de generar una respuesta. |
| Ollama | Servicio local para ejecutar modelos de lenguaje. |

## Material B. Componentes, archivos y responsabilidades

| Componente | Archivo | Responsabilidad | Entradas | Salidas |
|---|---|---|---|---|
| Orquestador | `main.py` | Ejecuta el pipeline, valida argumentos, escribe informe y JSON. | Videos/CSV, masa, escala, opciones. | `informe.md`, `resultados.json`, PNG/CSV. |
| Tracking | `tracking.py` | Sigue la masa y genera trayectoria en píxeles. | Video, punto inicial, opciones. | CSV y JSON de tracking. |
| Calibración | `calibracion.py` | Convierte píxeles a metros y valida la escala. | Dos puntos, longitud, incertidumbres. | Escala `px/m` con metadatos. |
| Señal | `señal.py` | Interpola, deriva, filtra y detecta inicio. | Tiempo y posición. | `x`, `v`, `a` crudas/filtradas. |
| Ajuste | `ajuste.py` | Ajusta el modelo, calcula `T`, `k`, energías y máximos. | `t`, `x`, `sx`, masas. | Parámetros y magnitudes. |
| Calidad | `calidad.py` | Criterios, cruces, extensión estática e IC95. | Señales y métricas. | Estados y diagnósticos. |
| Interfaz | `app.py` | Chat, preparación, panel, descargas y ZIP. | Videos, datos del usuario. | Informe, JSON, ZIP, gráficos. |
| Chat bibliográfico | `chatbot/` | Índice, búsqueda, evidencia y generación. | Pregunta y PDF indexados. | Respuesta con fuentes. |

## Material C. Fórmulas, unidades y referencias

| Magnitud | Fórmula implementada | Unidad | Referencia |
|---|---|---|---|
| Modelo | `x(t) = A·exp(−γt)·cos(ωt+φ)+C` | m | `ajuste.py:10-12` |
| Período | `T = 2π/ω` | s | `ajuste.py:83` |
| Frecuencia natural | `ω0² = ω² + γ²` | rad²/s² | `ajuste.py:80` |
| Masa efectiva | `m_ef = m + m_r/3` | kg | `ajuste.py:81` |
| k dinámica | `k = m_ef·ω0²` | N/m | `ajuste.py:85` |
| k sin masa efectiva | `k = m·ω0²` | N/m | `ajuste.py:86` |
| Escala | `s = d_px/L` | px/m | `calibracion.py:357` |
| σ de escala | `σ_s = s·√[(σ_d/d)²+(σ_L/L)²]` | px/m | `calibracion.py:360` |
| Extensión estática | `x_eq = m·g/k` | m | `calidad.py:63-65` |
| Energía cinética | `Ec = ½·m_ef·v²` | J | `ajuste.py:168` |
| Energía potencial | `Ep = ½·k·(x−C)²` | J | `ajuste.py:169` |
| Energía total | `Et = Ec + Ep` | J | `ajuste.py:170` |
| v máxima | `A·√(ω²+γ²)·e^(−γt)` | m/s | `ajuste.py:193` |
| a máxima | `A·(ω²+γ²)·e^(−γt)` | m/s² | `ajuste.py:194` |

## Material D. Incertidumbres y propagación

| Fuente | Tratamiento | ¿Entra en el resultado final? | Comentario |
|---|---|---|---|
| Masa colgante | `ufloat`, etiqueta común | Sí | Afecta `m_ef`, `k`, energías. |
| Masa del resorte | `ufloat`, etiqueta común | Sí | Afecta `m_ef` y agregado. |
| Escala | Factor común `1 ± σ_s/s` | Sí, en `x`, `A`, `C`, `v` y energías (lineal en `x`/`v`; cuadrática en energías) | No altera `T`, `ω` ni `γ`; no entra en la `k` dinámica. |
| Clics de regla | `σ_d = √2·σ_click` | Sí, dentro de `σ_s` | Marcas cercanas aumentan la incertidumbre. |
| Longitud de regla | `σ_L` | Sí, dentro de `σ_s` | Requerida y positiva. |
| FPS LED | Factor común | Sí | Verdadero cuando hay video LED. |
| FPS declarado | Sin sigma | No | Se advierte que no está verificado; `fps_sigma = 0` significa no cuantificada, no error nulo. |
| Ajuste | Covarianza `lmfit` | Sí | Incluye correlaciones entre parámetros. |
| Ruido extra | MAD y `soft_l1` | Sí, en `sx_eff` | Evita χ² inflado por tracking imperfecto. |
| Tracking | Piso `0.29 px` | Parcial | No es una incertidumbre completa. |
| σv/σa finitas | `incerteza_cruda()` | No en pipeline | Función disponible, pero no integrada. |
| g en `x_eq` | `ufloat(9.81, 0.01)` | Sí, dentro de `x_eq` | No se usa para recalcular `k` ni otras magnitudes. |
| Repeticiones | σ_est, σ_sis, σ_tot | Sí | σ_sis no se divide por √N. |
| IC95 | t de Student | Sí, si `2 ≤ N < 10` | No se calcula para `N ≥ 10`. |

## Material E. Limitaciones y verificabilidad

| Tema | Confirmado | No verificado |
|---|---|---|
| Tracking | Flujo óptico + plantilla/MOG2. | Robustez con oclusiones reales. |
| Calibración | Fórmula y validaciones. | Distorsión de lente y perspectiva. |
| Ajuste | Modelo y covarianza. | Validez en videos con ruido no gaussiano. |
| Energías | Definiciones y factores. | Conservación experimental real. |
| Incertidumbres | Masa, escala, FPS, ajuste. | Propagación completa de σv/σa. |
| ZIP | Estructura y comparación v2/v3. | Compatibilidad automática. |
| Chat | Rutas y respuestas acotadas. | Comportamiento con modelos ausentes. |
| Bibliografía | Índice y evidencia. | Calidad de PDF/OCR en cada equipo. |
| UI | Flujo principal. | Navegador, límites de tamaño y persistencia. |

## Material F. Preguntas y respuestas para la exposición

| # | Pregunta | Respuesta breve |
|---:|---|---|
| 1 | ¿Qué hace el agente? | Convierte un video de un resorte en una trayectoria, calibra la escala, ajusta el modelo amortiguado y genera magnitudes, incertidumbres e informe. |
| 2 | ¿Cuál es el modelo físico? | `x(t)=A·e^(−γt)·cos(ωt+φ)+C`, un MAS amortiguado con posición de equilibrio `C`. |
| 3 | ¿Cómo se obtiene `T`? | `T=2π/ω`; además se compara con el período por cruces por cero. |
| 4 | ¿Cómo se calcula `k`? | `k=m_ef·(ω²+γ²)` con `m_ef=m+m_r/3`; también se reporta `k` sin masa efectiva. |
| 5 | ¿Por qué se usa `m_r/3`? | Es la fracción clásica de masa efectiva de un resorte uniforme en el modelo de oscilador. |
| 6 | ¿Qué pasa si no se conoce la masa del resorte? | Se puede usar 0, pero se advierte que el resultado y su incertidumbre quedan limitados. |
| 7 | ¿Cómo se calibra la escala? | `s=d_px/L` con dos clics sobre una regla y la longitud real; `σ_s` combina clic y longitud. |
| 8 | ¿Qué pasa si los clics están muy cerca? | Bajo 20 px se bloquea; entre 20 y 80 px se advierte por mayor incertidumbre. |
| 9 | ¿Qué significa que la escala sea sistemática común? | Que afecta a todos los videos por igual y no se reduce dividiendo por `√N`. |
| 10 | ¿El ajuste usa los datos interpolados? | No; usa solo cuadros con detección válida. La interpolación se usa para gráficos, cruces y energías. |
| 11 | ¿Cómo se detecta el inicio? | Con FFT de la frecuencia dominante, filtro Butterworth, envolvente Hilbert y umbral relativo sostenido. |
| 12 | ¿Qué es `σ_extra`? | Un piso de ruido estimado por MAD de los residuos; se suma en cuadratura a `σx` en el ajuste. |
| 13 | ¿Por qué refit robusto? | Para reducir el peso de outliers sin eliminar cuadros manualmente. |
| 14 | ¿Qué significa `aceptable`? | ≤5 % perdidos en el tramo, ≥5 ciclos, ≥10 cuadros por período y residuo ≤8 % de la amplitud. |
| 15 | ¿El χ² decide la calidad? | No; se muestra como diagnóstico condicionado por `sigma_extra`. El estado usa criterios independientes de ese umbral. |
| 16 | ¿Qué pasa si el amortiguamiento es compatible con cero? | Se advierte; el ajuste puede existir, pero la interpretación física debe ser cautelosa. |
| 17 | ¿Cómo se agregan repeticiones? | Solo las aceptables; σ_est mide dispersión, σ_sis errores comunes y σ_tot combina ambas. |
| 18 | ¿Qué es el IC95? | Intervalo de confianza de la media con t de Student, calculado si `2 ≤ N < 10`. |
| 19 | ¿Qué diferencia hay entre v2 y v3? | v3 tiene más trazabilidad y una escala 100× mayor; v2 produce amplitudes y energías incompatibles. |
| 20 | ¿Se pueden comparar energías v2 y v3? | No directamente; la misma trayectoria en píxeles da energías ~10 000× mayores en v2 por la escala. |
| 21 | ¿El chat lee ZIP históricos? | No; usa la corrida vigente en `st.session_state["ultimo_analisis"]`. |
| 22 | ¿El chat inventa resultados? | No para magnitudes: responde con valores literales del JSON vigente. |
| 23 | ¿Cómo responde bibliografía? | Con búsqueda local, evidencia seleccionada, citas y Ollama; si falla, puede mostrar una cita textual. |
| 24 | ¿Qué incertidumbres no se propagan completas? | σv y σa de `incerteza_cruda`, correlaciones de tracking y FPS declarado sin LED. |
| 25 | ¿Qué limitaciones físicas tiene? | No modela fricción no lineal, histéresis, rotación, perspectiva ni distorsión de lente. |
| 26 | ¿Qué pasa si `ω` sale negativa? | `maximos()` falla; el pipeline no impone una cota explícita de positividad. |
| 27 | ¿El sistema reemplaza la validación experimental? | No; es una herramienta de análisis guiada y trazable. |
| 28 | ¿Qué se puede defender como fortaleza? | Separación de etapas, covarianza, piso MAD, escala sistemática y calidad independiente del χ². |
| 29 | ¿Qué se debe mejorar primero? | Validar versión de JSON, migrar ZIP, corregir la UI estática y propagar σv/σa. |
| 30 | ¿Cuál es la conclusión? | El agente es útil y defendible si se explicitan sus límites y no se confunden ajuste, incertidumbre y validez física. |

## Guion breve de exposición (10 minutos)

1. **Problema y objetivo (1 min):** video → magnitudes físicas con trazabilidad.
2. **Arquitectura (2 min):** mostrar el diagrama y explicar los seis módulos.
3. **Calibración y tracking (2 min):** fórmula de escala, dos modos de seguimiento y límites.
4. **Ajuste y física (2 min):** modelo, `T`, `k`, energías y covarianza.
5. **Calidad e incertidumbres (1,5 min):** criterios, agregado y qué no se propaga.
6. **Demostración conceptual (1 min):** JSON, informe y ZIP; diferencia v2/v3.
7. **Cierre (0,5 min):** fortalezas, límites y mejoras.

---

## Declaración de alcance

Este documento se elaboró integrando las seis auditorías y contrastando el código actual. No se modificó el agente, no se alteraron archivos de configuración ni pruebas, no se ejecutaron análisis experimentales nuevos y no se realizaron commits. Las afirmaciones sobre comportamiento no verificado se indican como tales.
