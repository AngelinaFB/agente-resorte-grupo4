# Auditoría 01 — Arquitectura general del agente de oscilaciones amortiguadas

**Proyecto:** agente-resorte-grupo4
**Alcance:** inspección estática del repositorio (sin ejecutar análisis de video, sin modificar código).
**Fecha:** 2026-12-01
**Commit inspeccionado:** `1bb25ac` (rama `main`, árbol limpio al inicio).

> Criterio de lectura: cada afirmación se marca como **confirmada** cuando surge directamente del código inspeccionado; lo que no se pudo verificar en código se marca explícitamente como **no determinado** o **inferido**.

---

## 1. Descripción general

El proyecto es una aplicación de escritorio/Streamlit (no un servicio web ni un agente conversacional autónomo) que analiza videos de un sistema masa-resorte con oscilación amortiguada y entrega magnitudes físicas con incertidumbre, gráficos, un informe Markdown, un JSON estructurado y un ZIP descargable. La conclusión surge de:

- `agente-resorte/app.py:16` configura la página de Streamlit y `agente-resorte/app.py:4355-4380` compone el layout final.
- `agente-resorte/README.md:27-31` indica el comando de arranque: `python -m streamlit run .\app.py`.
- El pipeline declarado está en `agente-resorte/main.py:3`: `video(s) -> tracking -> calibración -> señal -> ajuste -> informe`.

La aplicación combina dos capacidades en una misma interfaz:

1. **Análisis físico de videos**: preparación (marcado de regla/masa), calibración, tracking, procesamiento de señal, ajuste, cálculos físicos, incertidumbres, gráficos, informe y ZIP.
2. **Chat**: por un lado recolecta los datos del experimento (longitud de regla, masa, masa del resorte, FPS); por otro responde consultas sobre los resultados numéricos y consultas bibliográficas con un módulo RAG local (`agente-resorte/chatbot/`).

No hay backend separado, API REST ni base de datos de análisis: el estado vive en `st.session_state` y los artefactos de una corrida se generan en un directorio temporal y se conservan en memoria dentro de la sesión.

---

## 2. Estructura del repositorio

Vista de primer nivel (confirmada por inspección):

```
agente-resorte-grupo4/
├─ agente-resorte/                 # código y datos de la aplicación
│  ├─ app.py                       # entrada Streamlit + chat + preparación + informe/ZIP
│  ├─ main.py                      # orquestador del pipeline y CLI
│  ├─ tracking.py                  # seguimiento de la masa en el video
│  ├─ calibracion.py               # calibración espacial y FPS
│  ├─ señal.py                     # derivadas, filtro Savitzky-Golay, inicio de oscilación
│  ├─ ajuste.py                    # modelo amortiguado, ajuste lmfit, energías, gráficos
│  ├─ calidad.py                   # criterios de calidad, masa, períodos por cruces, IC95
│  ├─ generador_sintetico.py       # generador de videos de prueba (no se ejecutó)
│  ├─ diag_tracking.py             # utilidad de diagnóstico (contenido mínimo)
│  ├─ selector_punto_tracking/     # componente HTML/JS de selección de puntos
│  │  └─ index.html
│  ├─ chatbot/                     # RAG bibliográfico local
│  │  ├─ cli.py, config.py, index.py, embeddings.py,
│  │  ├─ ingest.py, pdf_text.py, evidence.py, generation.py, evaluation.py
│  │  └─ README.md
│  ├─ Bibliografía/                # PDF fuente (y Ochoa.rar)
│  ├─ data/                        # corpus/índices generados (ignorados por Git)
│  ├─ datos/                       # videos de ejemplo (no versionar según README)
│  ├─ salidas/                     # resultados de corridas previas (no es código)
│  ├─ tests/                       # pruebas unitarias
│  ├─ requirements.txt             # dependencias del analizador
│  ├─ requirements-chatbot.txt     # dependencias del chatbot
│  ├─ setup-chatbot.ps1            # preparación de índices/embeddings
│  └─ RESUMEN_DEMO.md
├─ README.md
├─ ESTADO_*.md / INFORME_*.md / REPORTE_*.md   # documentación de estados previos
├─ Proyectos-Lineas_II_y_III.pdf
└─ *.zip                          # resultados históricos empaquetados
```

La carpeta `salidas/` contiene cientos de artefactos de verificaciones previas; **no participa del runtime** salvo como destino por defecto del CLI (`main.py:1664`), mientras que la app usa un directorio temporal (`app.py:4086`).

---

## 3. Punto de entrada e interfaz

- **Entrada:** `agente-resorte/app.py` es el script de Streamlit. No tiene `main()`; se ejecuta de arriba hacia abajo. El bloque final `agente-resorte/app.py:4355-4380` decide el layout y llama a `mostrar_chat()` y, si corresponde, a `mostrar_panel_analisis()`.
- **Componente de selección:** `agente-resorte/app.py:31-34` declara el componente `selector_punto_tracking` apuntando a `selector_punto_tracking/`, usado para marcar la regla y la masa sobre el cuadro.
- **Layout:** dos columnas. El chat es un `@st.fragment` (`app.py:2400-2628`); el panel lateral derecho contiene la preparación y/o el informe (`app.py:2955-4350`). La proporción cambia según haya preparación, análisis en curso o informe (`app.py:4355-4378`).
- **Chat:** `mostrar_chat()` (`app.py:2401`) dibuja cabecera, tema claro/oscuro, historial con scroll propio, índice de preguntas, y el `st.chat_input` con adjuntos de video (`app.py:2527-2534`). Los videos adjuntos se guardan en `st.session_state["videos_experimento"]` (`app.py:2545-2547`).
- **Panel de preparación:** `mostrar_panel_analisis()` (`app.py:2955`) incluye vista previa del primer cuadro (`app.py:2969-2981`), selección de la regla (`app.py:3139-3201`), método de seguimiento (`app.py:3207-3215`), marcado de la masa por video e instante (`app.py:3228-3298`), previsualización del tracking (`app.py:3318-3368`), formulario de masas/incertidumbres (`app.py:3395-3487`) y calibración por etiquetas (`app.py:3489-3604`).
- **Panel de informe:** `app.py:4217-4350` muestra tabla de resultados, escala, advertencias, promedio de repeticiones, JSON, gráficos, informe completo y los botones de descarga (incluido el ZIP).

---

## 4. Componentes y responsabilidades

### 4.1 Lectura de videos

No hay un módulo dedicado: la lectura se hace con OpenCV.

- Preview/mapa de bits: `app.py:2969-3015` (`primer_cuadro_video`, `cuadro_video_en_t`, ambos cacheados).
- Metadatos (ancho, alto, cuadros, FPS): `app.py:2984-3000`.
- Apertura y recorrido de cuadros durante el tracking: `tracking.py:209-257` (`cv2.VideoCapture` y bucle `cap.read()`).
- En el CLI, los videos se pasan por argumento (`main.py:1598`) y se analizan en `main.py:1804-1815`.

### 4.2 Calibración espacial

Responsable: `agente-resorte/calibracion.py`.

- Cálculo `s = distancia_px / longitud_m` con propagación `σ_s`: `calibracion.py:341-392` (`escala_px_por_m`).
- Validación/bloqueo por errores o advertencias: `calibracion.py:216-339` (`validar_calibracion`), invocada por `escala_px_por_m`.
- Escala informada directamente por el usuario: `calibracion.py:395-423` (`escala_desde_valor`).
- Calibración por etiquetas numéricas de la regla: `calibracion.py:426-454` (`escala_desde_etiquetas`) y `main.py`/`app.py` para la UI.
- Construcción del objeto escala en la app: `app.py:683-702` (`_construir_escala`).
- Conversión de píxeles a metros: `calibracion.py:485-509` (`a_metros`), consumida en `main.py:639`.
- FPS real con LED: `calibracion.py:455-484` (`fps_real_con_led`).
- Dimensión del video: `calibracion.py:88-98` (`dimensiones_video`).

### 4.3 Seguimiento de la masa

Responsable: `agente-resorte/tracking.py`.

- Función principal `trackear(...)`: `tracking.py:193-475`. Devuelve una tabla `(N,5)`: `t_s, x_px, y_px, sx_px, sy_px` con NaN donde no detecta (`tracking.py:203-207`).
- Dos estrategias (confirmadas):
  - **Punto marcado + flujo óptico + plantilla**: `tracking.py:267-312` (inicializa flujo/plantilla con el punto y sigue por `_flujo_local` / `_match_plantilla`).
  - **MOG2 (detección de movimiento)**: `tracking.py:243-245`, activo cuando no hay punto inicial.
- Metadatos junto al CSV para reanalizar sin el video: `tracking.py:30-39` (`ruta_metadatos`, `guardar_metadatos`).
- Preanálisis reutilizable: `main.py:578-593` (`preanalizar_video`) y `main.py:905-914` (`analizar`), que evita re-seguir si ya hay `preanalisis`.
- En la app, previsualización del tracking: `app.py:3018-3068` (`crear_video_tracking`).

### 4.4 Procesamiento de señales

Responsable: `agente-resorte/señal.py`.

- Relleno de huecos: `señal.py:14-21` (`rellenar_nan`).
- Derivadas por diferencias centrales: `señal.py:142-144` (`derivar`).
- Filtro Savitzky-Golay: `señal.py:147-150` (`filtrar`).
- Pipeline crudo/filtrado de x, v, a: `señal.py:153-161` (`procesar`).
- Detección del inicio de la oscilación: `señal.py:47-135` (`detectar_inicio_detalle`) y alias `señal.py:137-139`.
- Propagación cruda de incertidumbre y comparación crudo/filtrado: `señal.py:164-189`.
- Gráfico de señal: `señal.py:192-206`.

### 4.5 Ajuste del modelo físico

Responsable: `agente-resorte/ajuste.py`.

- Modelo `x(t) = A e^(-γt) cos(ωt+φ) + C`: `ajuste.py:10-12`.
- Ajuste ponderado con `lmfit`, semilla por FFT, piso de ruido y refit robusto `soft_l1`: `ajuste.py:15-66`.
- Parámetros con correlaciones como `ufloat`: `ajuste.py:69-74`.
- Magnitudes físicas T, γ, k con/sin masa efectiva: `ajuste.py:77-88`.
- k estático por regresión F=mg vs elongación: `ajuste.py:91-111`.
- Energías y máximos: `ajuste.py:150-219`.
- Gráfico del ajuste: `ajuste.py:220-265`.

La orquestación del ajuste por video está en `main.py:596-902` (`analizar_desde_preanalisis`), en particular `main.py:701-730` (ajuste, corrección de FPS y cálculo de cantidades).

### 4.6 Cálculos físicos

Se reparten entre `ajuste.py` y `calidad.py`, coordinados por `main.py`:

- Masa efectiva `m_ef = m + m_r/3` y k: `ajuste.py:77-88`.
- Extensión estática esperada `x_eq = m·g/k`: `calidad.py:63-77`.
- Energía analítica: `calidad.py:130-139`.
- Período por cruces por cero: `calidad.py:79-129`.
- Agregado de repeticiones y variables agregadas: `main.py:948-993`, `main.py:514` (`VARIABLES_AGREGADAS`).
- Serialización de resultados: `main.py:1034-1249` (`resultados_json`).
- CLI con todos los parámetros físicos: `main.py:1596-1835`.

### 4.7 Incertidumbres

- Propagación de la escala: `calibracion.py:354-363`.
- Ajuste y covarianza → `ufloat` correlacionados: `ajuste.py:69-74`.
- Corrección por incerteza de FPS y escala: `main.py:722-734`.
- Separación estadística/sistemática/total en el agregado: `main.py:948-985` (comentario y etiquetas `TAG_COMUN` en `main.py:965-985`).
- Criterios de calidad e IC95 de la media: `calidad.py:140-192`.
- Advertencias por masas: `calidad.py:27-62`.

### 4.8 Gráficos

- Señal cruda/filtrada: `señal.py:192-206`, invocada en `main.py:809`.
- Ajuste sobre datos: `ajuste.py:220-265`, invocada en `main.py:814`.
- Productos adicionales (espectro/residuo) existen en `salidas/` de verificaciones previas, pero su generación no forma parte del flujo principal confirmado de la app.
- Visualización en la app: `app.py:4336-4346` (imágenes `.png` del paquete).

### 4.9 Informes

- Generación Markdown: `main.py:1251-1595` (`escribir_informe`), con secciones de resumen, resultados por video, seguimiento, calidad, chequeos, calibración, entrada de usuario, FPS y limitaciones.
- En la app: `app.py:4169-4170` escribe `informe.md`; `app.py:4348-4349` lo muestra en un expander.
- Descarga directa del informe: `app.py:4313-4320`.

### 4.10 Generación del ZIP

- **Único lugar confirmado de creación del ZIP:** `app.py:4182-4185` (`zipfile.ZipFile` en memoria sobre `io.BytesIO`).
- Contenido: todos los archivos generados en el directorio temporal de salida (`app.py:4176-4180`), que incluyen por video los CSV en píxeles y metros, el JSON de metadatos del tracking, las imágenes de señal/ajuste, más `informe.md` y `resultados.json`.
- Descarga: `app.py:4328-4334` (`Descargar todos los resultados (ZIP)`).
- El CLI **no** genera ZIP (solo `informe.md` y `resultados.json`, `main.py:1832-1835`).

### 4.11 Chat y consultas de resultados

Todo el enrutamiento conversacional está en `app.py`:

- Enrutador principal: `app.py:2035-2297` (`responder_chat_inicial`).
- Recolección de datos del experimento (regla, masa, masa del resorte, k): `app.py:2140-2267`.
- Comandos de calibración/ocultar: `app.py:2089-2105`.
- Consultas sobre resultados del análisis: detección `app.py:2118-2126`, respuesta `app.py:1320-1974` (`responder_chat_resultados`).
- Gráficos dentro del chat: `app.py:1163-1229` (`responder_chat_graficos`), detección en `app.py:1054-1151`.
- Consultas bibliográficas: `app.py:2135-2138` → `app.py:1975-2032` (`responder_chat_bibliografia`).
- Independencia del análisis: el chat de resultados usa `st.session_state["ultimo_analisis"]["resultados"]` (JSON) y no recalcula física (`app.py:1033-1053`, `_analisis_vigente_chat`).

Módulo bibliográfico (`agente-resorte/chatbot/`):

- `generation.py:156` (`answer_question`) orquesta recuperación, evidencia, generación y validación.
- `evidence.py:379-448` (`select_evidence`), `evidence.py:526-582` (`validate_claims`), `evidence.py:583-...` (`extractive_answer`).
- `index.py:72` (`build_index`) y `index.py:180` (`search`, FTS5).
- `embeddings.py:222` (`build_embeddings`), `embeddings.py:397` (`semantic_search`), `embeddings.py:552` (`hybrid_search`).
- `ingest.py:246` (`ingest_bibliography`), `pdf_text.py:757` (`extract_pdf_bytes`).
- `config.py:5-35` centraliza rutas y parámetros (modelo `bge-m3`, Ollama, chunking).

---

## 5. Comunicación entre componentes

La comunicación es **por importación directa de funciones y por paso de estructuras de datos en memoria**; no hay mensajería, colas ni API.

```
app.py
  ├─ importa calibracion (escala_desde_etiquetas, escala_px_por_m, ...)   app.py:23-24
  ├─ importa main (advertencias_comunes, analizar, preanalizar_video,
  │        escribir_informe, resultados_json, variables_comunes)          app.py:25-27
  ├─ importa ajuste (k_estatico)                                          app.py:28
  ├─ importa tracking (trackear)                                          app.py:29
  └─ importa perezosamente chatbot.generation.answer_question             app.py:1977

main.py
  ├─ usa tracking.trackear + metadatos                                    main.py:17, 582
  ├─ usa calibracion.*                                                    main.py:18-19, 639, 1709
  ├─ usa señal.*                                                          main.py:20-21, 742, 809
  ├─ usa ajuste.*                                                         main.py:22-23, 701, 745, 814
  └─ usa calidad.*                                                        main.py:24-26, 735, 824

chatbot.generation.answer_question
  ├─ index.search / embeddings.hybrid_search
  ├─ evidence.select_evidence / validate_claims
  └─ (opcional) Ollama local para generación
```

Contratos de datos clave:

- `trackear()` → matriz `(N,5)` con NaN en fallos (`tracking.py:203`).
- `preanalizar_video()` → dict con `filas`, `seguimiento`, `metadatos`, `nombre`, `video` (`main.py:587-593`).
- `analizar()` → dict por video con `T`, `omega`, `gamma`, `k`, `A`, `x_eq`, `seguimiento`, `criterios_calidad`, etc. (`main.py:861-902`).
- `resultados_json()` → estructura versionada para humanos/programas (`main.py:1034-1249`).
- `st.session_state["ultimo_analisis"]` → `{firma, informe, resultados, archivos, zip, fallidos}` (`app.py:4186-4193`).

---

## 6. Flujo completo de ejecución (carga → ZIP)

```mermaid
flowchart TD
    A[Usuario abre la app<br/>streamlit run app.py] --> B[Se muestra chat + panel]
    B --> C[Adjunta uno o más videos<br/>chat_input accept_file]
    C --> D[videos_experimento en session_state]
    D --> E[Preparación: marcar extremos de la regla]
    E --> F[Elegir método: Punto+flujo óptico o MOG2]
    F --> G[Marcar masa por video e instante<br/>si método por punto]
    G --> H[Ingresar masa, incertidumbres,<br/>masa del resorte y/o k]
    H --> I[Ingresar longitud de regla y σ<br/>por chat o por etiquetas]
    I --> J[Confirmar marcado y analizar]
    J --> K{¿Datos completos<br/>y calibración válida?}
    K -- No --> L[Chat indica qué falta] --> J
    K -- Sí --> M[analisis_ocupado = True]
    M --> N[Escala: escala_px_por_m / escala_desde_valor]
    N --> O[Por cada video: preanalizar_video → trackear]
    O --> P[a_metros: px → m]
    P --> Q[detectar_inicio + recorte]
    Q --> R[ajustar: A,gamma,omega,phi,C]
    R --> S[cantidades: T,k,m_ef + energias]
    S --> T[procesar señal crudo/filtrado + gráficos]
    T --> U[calidad: estados, cruces, criterios]
    U --> V[resultados_json + escribir_informe]
    V --> W[Escribir CSV/PNG/MD/JSON en temp]
    W --> X[zipfile.ZipFile en memoria]
    X --> Y[ultimo_analisis en session_state]
    Y --> Z[Panel informe: tabla, gráficos,<br/>descargas MD/JSON/ZIP]
    Z --> AA[Chat: consultas de resultados<br/>y bibliografía]
```

**Detalle confirmado del tramo final (app):**

1. Validaciones y armado de `args` (`SimpleNamespace`): `app.py:3954-4068`.
2. Variables comunes, advertencias y k estático: `app.py:4069-4082`.
3. Directorio temporal y copia de videos: `app.py:4086-4095`.
4. Bucle de videos con reutilización de trayectorias guardadas: `app.py:4099-4165`.
5. Informe y JSON: `app.py:4169-4175`.
6. Recolección de archivos y ZIP: `app.py:4176-4185`.
7. Publicación del resultado y mensaje de cierre: `app.py:4186-4200`.
8. Descargas en el panel: `app.py:4313-4334`.

---

## 7. Partes automáticas vs. intervención del usuario

| Etapa | Automática | Requiere usuario |
|---|---|---|
| Lectura de video | Sí (OpenCV) | Adjuntar archivos |
| Calibración espacial | Cálculo y validación | Marcar 2 extremos; informar longitud y σ; aceptar advertencias |
| Selección de método de tracking | No | Elegir Punto+flujo óptico o MOG2 |
| Seguimiento de la masa | Sí | Marcar el punto inicial y el instante (si método por punto) |
| Recorte del inicio de oscilación | Sí (envolvente) | Opcional fijar inicio/fin (`--inicio`, `--fin`) |
| Filtrado de señal | Sí (Savitzky-Golay) | Opcional ajustar ventana |
| Ajuste del modelo | Sí (lmfit) | Nada |
| Cálculos físicos e incertidumbres | Sí | Nada |
| Gráficos | Sí | Nada |
| Informe | Sí | Nada (salvo revisar) |
| ZIP | Sí | Presionar descarga |
| Chat de resultados | Sí | Formular la pregunta |
| Chat bibliográfico | Sí (si índice/Ollama listos) | Preguntar; preparar entorno con `setup-chatbot.ps1` |

Puntos de control de negocio confirmados:

- Sin todos los datos la app no analiza: `app.py:3861-3872` y `app.py:3939-3946`.
- Calibración bloqueante: `app.py:3967-3968`.
- Mínimo 3 puntos para el chequeo estático: `app.py:3974-3977`.

---

## 8. Tabla de funciones principales y archivos

| Etapa | Función | Archivo:línea |
|---|---|---|
| Entrada / layout | bloque final Streamlit | `agente-resorte/app.py:4355` |
| Chat | `mostrar_chat` | `agente-resorte/app.py:2401` |
| Enrutador del chat | `responder_chat_inicial` | `agente-resorte/app.py:2035` |
| Consultas de resultados | `responder_chat_resultados` | `agente-resorte/app.py:1320` |
| Consultas de gráficos | `responder_chat_graficos` | `agente-resorte/app.py:1163` |
| Consultas bibliográficas | `responder_chat_bibliografia` | `agente-resorte/app.py:1975` |
| Preparación / panel | `mostrar_panel_analisis` | `agente-resorte/app.py:2955` |
| Construir escala | `_construir_escala` | `agente-resorte/app.py:683` |
| Ejecutar análisis | bloque `if st.session_state.analisis_ocupado` | `agente-resorte/app.py:3936` |
| Crear ZIP | `zipfile.ZipFile` | `agente-resorte/app.py:4182` |
| Descargar ZIP | `download_button` | `agente-resorte/app.py:4328` |
| Leer video / tracking | `trackear` | `agente-resorte/tracking.py:193` |
| Metadatos tracking | `guardar_metadatos` | `agente-resorte/tracking.py:35` |
| Preanálisis | `preanalizar_video` | `agente-resorte/main.py:578` |
| Análisis por video | `analizar_desde_preanalisis` | `agente-resorte/main.py:596` |
| Interfaz de análisis | `analizar` | `agente-resorte/main.py:905` |
| Diagnóstico de trayectoria | `diagnosticar_trayectoria` | `agente-resorte/main.py:917` |
| Agregado estadístico | `agregado` / `calcular_agregados` | `agente-resorte/main.py:948` / `988` |
| JSON de resultados | `resultados_json` | `agente-resorte/main.py:1034` |
| Informe Markdown | `escribir_informe` | `agente-resorte/main.py:1251` |
| CLI | `main` | `agente-resorte/main.py:1596` |
| Calibración | `escala_px_por_m` | `agente-resorte/calibracion.py:341` |
| Validación calibración | `validar_calibracion` | `agente-resorte/calibracion.py:216` |
| Escala por etiquetas | `escala_desde_etiquetas` | `agente-resorte/calibracion.py:426` |
| px → metros | `a_metros` | `agente-resorte/calibracion.py:485` |
| FPS con LED | `fps_real_con_led` | `agente-resorte/calibracion.py:455` |
| Señal cruda/filtrada | `procesar` | `agente-resorte/señal.py:153` |
| Filtro | `filtrar` | `agente-resorte/señal.py:147` |
| Inicio de oscilación | `detectar_inicio_detalle` | `agente-resorte/señal.py:47` |
| Gráfico de señal | `graficar` | `agente-resorte/señal.py:192` |
| Modelo físico | `modelo` | `agente-resorte/ajuste.py:10` |
| Ajuste | `ajustar` | `agente-resorte/ajuste.py:15` |
| Magnitudes físicas | `cantidades` | `agente-resorte/ajuste.py:77` |
| k estático | `k_estatico` | `agente-resorte/ajuste.py:91` |
| Energías | `energias` | `agente-resorte/ajuste.py:150` |
| Gráfico del ajuste | `graficar` | `agente-resorte/ajuste.py:220` |
| Criterios de calidad | `criterios_calidad` | `agente-resorte/calidad.py:140` |
| Período por cruces | `periodo_por_cruces` | `agente-resorte/calidad.py:79` |
| Extensión estática | `extension_estatica` | `agente-resorte/calidad.py:63` |
| IC95 de la media | `ic95_media_t` | `agente-resorte/calidad.py:178` |
| RAG: respuesta | `answer_question` | `agente-resorte/chatbot/generation.py:156` |
| RAG: evidencia | `select_evidence` | `agente-resorte/chatbot/evidence.py:379` |
| RAG: validación de citas | `validate_claims` | `agente-resorte/chatbot/evidence.py:526` |
| RAG: índice FTS | `build_index` / `search` | `agente-resorte/chatbot/index.py:72` / `180` |
| RAG: embeddings híbridos | `hybrid_search` | `agente-resorte/chatbot/embeddings.py:552` |
| RAG: ingesta | `ingest_bibliography` | `agente-resorte/chatbot/ingest.py:246` |
| Config del RAG | constantes de rutas/modelo | `agente-resorte/chatbot/config.py:5` |

---

## 9. Conclusiones sobre la arquitectura

1. **Monolito Streamlit con separación funcional por módulos**, no por capas/servicios. Los módulos de cálculo (`tracking`, `calibracion`, `señal`, `ajuste`, `calidad`) son independientes de la UI y reutilizables desde el CLI (`main.py`), lo que es una decisión acertada: la app y la línea de comandos comparten exactamente el mismo pipeline.
2. **`main.py` es el orquestador del cálculo** y `app.py` es a la vez UI, orquestador de la corrida y capa de empaquetado (informe/JSON/ZIP). Esta doble responsabilidad de `app.py` (≈4.400 líneas) es el principal punto de acoplamiento y la mayor deuda arquitectónica visible: chat, preparación, análisis, informe y descargas conviven en un solo archivo.
3. **El estado es efímero y de sesión**: `st.session_state` + directorio temporal + ZIP en memoria. No hay persistencia de análisis en el repositorio, lo que evita contaminar el proyecto pero impide reabrir una corrida pasada sin volver a procesar (salvo las trayectorias cacheadas en la sesión).
4. **Trazabilidad y honestidad metodológica**: la calibración exige datos del usuario y propaga incertidumbre; el ajuste estima un piso de ruido; el agregado separa σ_est de σ_sis; el informe y el JSON documentan origen de escala, FPS, recortes y limitaciones. Esto es consistente y está confirmado en código.
5. **El chat no es un "agente libre"**: es un enrutador determinista por reglas (`responder_chat_inicial`) con tres salidas (datos del experimento, resultados numéricos, bibliografía). La generación con Ollama solo se usa en el tramo bibliográfico y con validación de citas.
6. **Costo de mantenimiento**: `app.py` y `main.py` concentran la mayor complejidad; una refactorización natural sería extraer de `app.py` la preparación, la ejecución del análisis y el empaquetado, y de `main.py` la serialización/informe, sin cambiar el comportamiento.

---

## 10. Confirmado, inferido y no determinado

**Confirmado en código**

- Punto de entrada y arranque por Streamlit (`app.py:16`, `README.md:27-31`).
- Pipeline y dependencias entre módulos (`main.py:1-26`, imports de `app.py:23-29`).
- Calibración con propagación de incertidumbre y bloqueo (`calibracion.py:216-392`).
- Tracking por punto+flujo óptico y por MOG2 (`tracking.py:243-312`).
- Ajuste amortiguado con lmfit y modelo `A e^{-γt} cos(ωt+φ)+C` (`ajuste.py:10-66`).
- Separación σ_est/σ_sis/σ_tot (`main.py:948-985`).
- Construcción del ZIP exclusivamente en `app.py:4182-4185`.
- Chat de resultados sobre el JSON de la última corrida (`app.py:1033-1053`, `1320`).

**Inferido (razonable, no ejecutado)**

- Que el flujo real de una sesión completa produce los artefactos por video (`_px.csv`, `_m.csv`, `_px_tracking.json`, `_senal.png`, `_ajuste.png`) más `informe.md` y `resultados.json`, a partir de las rutas escritas en `main.py:603-609`, `main.py:809-814`, `main.py:860` y la recolección en `app.py:4176-4180`. No se ejecutó un análisis para verificarlo en esta auditoría.
- Que el chat bibliográfico responde sin Ollama mostrando solo citas verificadas, según `chatbot/README.md:41-50` y `app.py:2027-2031`; no se ejecutó el RAG.

**No determinado**

- Comportamiento en videos reales concretos (precisión, pérdidas de tracking, calidad del ajuste): fuera del alcance (no se ejecutó análisis).
- Estado efectivo de los índices/embeddings y disponibilidad de Ollama/`qwen2.5:7b` en esta máquina: no se inspeccionó ni se ejecutó.
- Rol de `diag_tracking.py` (11 bytes, contenido mínimo) y de los scripts dentro de `salidas/verificacion/experimentos/`: son utilidades históricas, no parte del pipeline de la app.
- Métricas de rendimiento y consumo de memoria del ZIP en memoria para muchos videos grandes.

---

## Anexo — Qué se inspeccionó

- Estructura completa de `agente-resorte/` excluyendo `.venv`, `venv`, `__pycache__`, `salidas/` y `tests/` para el mapeo de código.
- Lectura de `app.py` (entrada, chat, preparación, ejecución, informe/ZIP), `main.py` (pipeline, JSON, informe, CLI), `tracking.py`, `calibracion.py`, `señal.py`, `ajuste.py`, `calidad.py` y el paquete `chatbot/` (estructura y funciones principales + `README.md` y `config.py`).
- `README.md`, `requirements.txt`, `.gitignore` y verificación del estado de Git (`git status` limpio, sin commits realizados).

**Confirmación de alcance:** no se modificó código, configuración, pruebas ni archivos experimentales; no se ejecutaron análisis de video; no se alteraron ZIP; no se instalaron dependencias; no se hicieron commits ni push. El único archivo creado por esta tarea es `AUDITORIA_01_ARQUITECTURA.md`.
