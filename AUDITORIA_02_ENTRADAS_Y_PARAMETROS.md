# AUDITORÍA 02 — Entradas y parámetros del agente

> **Etapa:** 2 de la auditoría (entradas, decisiones y parámetros).
> **Repositorio:** `C:\Users\crowl\agente-resorte-grupo4`
> **Commit inspeccionado:** `1bb25ac`
> **Método:** inspección estática del código y de la documentación. No se ejecutó ningún análisis de video, no se modificó código ni configuración y no se alteró ningún ZIP.
> **Complemento:** este documento continúa `AUDITORIA_01_ARQUITECTURA.md` (Etapa 1).

Las referencias `archivo:línea` corresponden a ese commit. Cuando una afirmación es una interpretación y no una lectura literal del código, se indica como **inferido**. Cuando el código no permite decidir un punto, se indica como **no determinado**.

---

## 0. Resumen ejecutivo

El agente tiene **dos rutas de entrada**:

1. **Interfaz Streamlit** (`agente-resorte/app.py`), que construye un `SimpleNamespace` con los datos del usuario (`app.py:4009-4068`) y llama directamente a las funciones de análisis de `main.py`. **No pasa por `argparse`.**
2. **CLI** (`agente-resorte/main.py:1596-1835`), que expone todos los flags. Varios flags del CLI **no tienen equivalente en la interfaz**.

Los datos que el usuario debe aportar son, en esencia:

- **video(s)** del experimento;
- **masa colgante** y **masa del resorte** con sus incertidumbres (o, alternativamente, una **k dinámica** para inferir la masa colgante);
- **dos marcas de la regla** sobre el primer cuadro y **longitud real** entre ellas (por etiquetas numéricas o por chat) con su incertidumbre;
- **incerteza del marcado** de cada extremo;
- **método de seguimiento** y, si es por punto, **punto inicial e instante** por video;
- **FPS**: declarados (confirmados como no verificados) o verificados con referencia temporal, valor e incertidumbre.

Parámetros que **no se solicitan en la interfaz** y quedan fijos o con valores por defecto: **ventana Savitzky–Golay (11)**, **eje (`auto`)**, **inicio/fin del tramo (automático/final)**, **masas y elongaciones del experimento estático**, **σ de g** y **σ de elongación estática**. Salvo la ventana y el eje, los demás sí existen en el CLI.

Hallazgo importante: las claves de sesión `ventana_analisis`, `eje_analisis`, `masas_estaticas_texto`, `elongaciones_estaticas_texto`, `usar_sigma_elongacion` y `sigma_elongacion_m` **se leen** (`app.py:3845-3850`, `app.py:511-512`, `app.py:801-806`) pero **ningún widget del `app.py` inspeccionado las escribe**. En la práctica quedan en sus valores por defecto; el chequeo estático y la σ de elongación **no son accesibles desde la UI** en este commit.

---

## 1. Alcance y convenciones

### 1.1 Qué se auditó

- Entrada de videos y metadatos automáticos.
- Datos de masas, calibración espacial y referencia temporal.
- Selección de método de seguimiento, punto inicial e instante.
- Definición del tramo de análisis.
- Parámetros del experimento estático y del ajuste.
- Uso real de cada dato en `tracking`, `calibracion`, `señal`, `ajuste`, `calidad` y `main`.

### 1.2 Qué no se auditó en esta etapa

- Bondad física de los modelos (corresponde a la Etapa 1 y a la bibliografía).
- Funcionamiento interno del componente HTML/JS `selector_punto_tracking` más allá de su interfaz Python.
- Contenido del ZIP de entrega, salvo su generación y descarga.
- Ejecución real del pipeline con videos.

### 1.3 Tres incertidumbres que no deben confundirse

| Incertidumbre | Símbolo | Origen | Dónde se ingresa |
|---|---|---|---|
| Incertidumbre de la **escala** | `σ_s` (px/m) | Propagación de la longitud de la regla y del marcado | Se calcula; no se ingresa directamente |
| Incertidumbre de la **posición** en cada cuadro | `sx_px`, `sy_px` | Algoritmo de tracking; piso `SIGMA_PX = 0.29 px` | Automática; no se ingresa |
| Incertidumbre del **marcado** de un clic | `σ_click` (px) | Criterio del usuario sobre sus propios clics | `app.py:3665-3669`; CLI `--sigma-click-px` |

La incertidumbre del marcado **no es** la incertidumbre de posición del tracking. La primera entra en `σ_s`; la segunda entra como peso del ajuste (`main.py:877`, `calibracion.py:494`).

---

## 2. Ruta de datos

### 2.1 Interfaz Streamlit

```text
chat_input (videos)                         app.py:2527-2534
  -> st.session_state["videos_experimento"] app.py:2547
  -> metadatos por video (OpenCV)           app.py:2984-3000
  -> selector de regla (2 puntos)           app.py:3139-3201
  -> método + punto + instante              app.py:3207-3303
  -> preview de tracking                    app.py:3018-3068, 3318-3357
  -> formulario de masas                    app.py:3422-3487
  -> calibración por etiquetas              app.py:3489-3606
  -> FPS declarados/verificados             app.py:3670-3724
  -> referencia externa (opcional)          app.py:3725-3760
  -> confirmación de advertencias           app.py:3764-3771
  -> SimpleNamespace(args)                  app.py:4009-4068
  -> variables_comunes / advertencias       app.py:4069-4072
  -> k_estatico (si hubiera datos)          app.py:4073-4082
  -> análisis por video                     app.py:4084-4212
  -> informe + ZIP                          app.py:4182-4185, 4328-4334
```

### 2.2 CLI

```text
main() / argparse                           main.py:1596-1665
  -> validaciones de flags                  main.py:1666-1703
  -> FPS por LED                            main.py:1705-1728
  -> masa_u, masa_resorte_u, corr_fps       main.py:1730
  -> puntos e instantes por video           main.py:1734-1785
  -> preparar_escala                        main.py:1789-1794
  -> k_estatico (opcional)                  main.py:1796-1801
  -> analizar por video/trayectoria         main.py:1803-1830
  -> escribir_informe + resultados.json     main.py:1832-1835
```

La UI **no usa** `--px-por-m`: siempre calibra con dos clics sobre el primer cuadro. La escala se calcula una vez y se aplica a todos los videos, asumiendo el mismo montaje (`main.py:1789-1794`, comentario en `main.py:550-558`).

---

## 3. Entradas solicitadas

### 3.1 Videos y metadatos

| Aspecto | Comportamiento confirmado |
|---|---|
| Formatos aceptados en la UI | `mp4`, `avi`, `mov`, `mkv` (`app.py:2527-2534`) |
| Cantidad | Uno o varios; `accept_file="multiple"` (`app.py:2530`) |
| Tamaño máximo | 200 MB por carga (`app.py:2532`) |
| Selección de archivos | Reemplaza los videos anteriores y limpia estado asociado (`app.py:2544-2548`) |
| Resolución | Se lee con OpenCV del primer cuadro y se usa como referencia de la regla (`app.py:2980-2981`, `app.py:3133-3137`) |
| FPS declarado | `CAP_PROP_FPS`; si no es positivo, se registra `None` (`app.py:2993-3000`) |
| Cantidad de cuadros | `CAP_PROP_FRAME_COUNT`; informativa (`app.py:2992`) |
| Rotación/orientación | **No se corrige**: no hay lectura de metadatos de rotación ni transposición en `app.py`, `main.py`, `tracking.py` o `calibracion.py` (búsqueda sin coincidencias) |
| Escala por video | Se usa la misma escala para todos los videos (`main.py:1789-1794`) |
| Videos heterogéneos | No se valida que compartan resolución, FPS o escala; solo se asume el mismo setup (`main.py:550-558`) |

Los metadatos de resolución y FPS se guardan para trazabilidad, pero **la resolución no entra en el cálculo** salvo en las advertencias de tamaño implícito del cuadro (`calibracion.py:294-303`).

### 3.2 Masas e incertidumbres

#### Ruta principal: formulario de preparación

- Masa colgante en **gramos** (`app.py:3425-3429`).
- Incertidumbre de la masa colgante en **gramos** (`app.py:3430-3434`).
- Masa del resorte en **gramos** (`app.py:3436-3441`).
- Incertidumbre de la masa del resorte en **gramos** (`app.py:3442-3447`).
- Casilla **“Desconozco la masa del resorte; aproximarla a cero”** (`app.py:3418-3421`): al marcarla, se envían `0.0 ± 0.0 g` (`app.py:658-660`) y se registra la aproximación (`app.py:3477`).

Validación del formulario (`app.py:644-676`):

- masa colgante > 0 y σ ≥ 0;
- masa del resorte ≥ 0 y σ ≥ 0, salvo la casilla de desconocida.

Conversión interna: gramos → kg dividiendo por 1000 (`app.py:3623-3626`). El CLI acepta kg (`--masa`, `--masa-resorte`) o gramos (`--masa-g`, `--masa-resorte-g`) (`main.py:1599-1610`).

#### Ruta alternativa: k dinámica para inferir la masa

El chat admite que el usuario informe una **k medida en N/m con su incertidumbre** (`app.py:2184-2196`). Con ella, la masa colgante se estima como:

```text
m = k / (ω² + γ²) − m_resorte/3
```

(`app.py:484-501`, fórmula en `app.py:491`).

La k ingresada y la masa inferida quedan registradas en el informe (`main.py:1282-1290`, `app.py:2242-2248`). **El k que se reporta como resultado sigue siendo el del ajuste dinámico del video**; la k ingresada solo se usa para inferir la masa y como dato de trazabilidad.

#### Advertencias de masas

No bloquean el análisis (`calidad.py:27-60`):

- σ de masa colgante = 0;
- σ de masa del resorte = 0;
- masa colgante > 1 kg;
- masa colgante < 5 g;
- masa del resorte > masa colgante.

### 3.3 Calibración espacial

#### Dos marcas de la regla

- Se marcan **dos extremos** de una regla visible en el **primer cuadro del primer video** (`app.py:3133-3201`).
- Un tercer clic reinicia la selección (`app.py:3138-3141`).
- Los clics se guardan por `file_id` del primer video (`app.py:3150`, `app.py:3191-3192`).
- El selector se configura con el ancho y alto del cuadro original (`app.py:3171-3181`); las coordenadas recibidas se validan contra ese tamaño (`app.py:3182-3191`). El mapeo interno del componente no se auditó en detalle (ver sección 7).

#### Longitud real entre las marcas

Hay dos caminos:

1. **Etiquetas numéricas de la regla** (recomendado en la UI):
   - unidad `cm`, `mm` o `m` (`app.py:3495-3500`);
   - etiqueta del extremo 1 y etiqueta del extremo 2 (`app.py:3501-3510`);
   - la longitud es `|etiqueta2 − etiqueta1|` convertida a metros (`calibracion.py:147-150`);
   - la UI permite elegir entre **incertidumbre de la longitud total** o **incertidumbres por etiqueta** (`app.py:3523-3566`); el cálculo toma la primera o combina en cuadratura las de ambas etiquetas (`calibracion.py:154-176`);
   - en la UI, las etiquetas se convierten en longitud y σ, y se confirma la calibración (`app.py:3596-3606`).
2. **Longitud escrita por chat** con unidad explícita y su incertidumbre, por ejemplo `30 ± 0,1 cm` (`app.py:452-473`, `app.py:2140-2157`). El parser exige **exactamente una unidad** entre `mm`, `cm` y `m` (`app.py:457-463`).

Si existen etiquetas, tienen prioridad sobre la longitud escrita por chat (`app.py:683-700`).

#### Incertidumbre del marcado

- La UI pide **“Incerteza del marcado de cada extremo (px)”**, con rango 0.1–20 px y valor inicial 1.0 px (`app.py:3665-3669`).
- El CLI usa `--sigma-click-px`, valor por defecto 1.0 px (`main.py:1621-1622`).

#### Cálculo de la escala

```text
d_px   = distancia euclidiana entre los dos clics
s      = d_px / L_m                         [px/m]
σ_s/s  = sqrt( (√2·σ_click/d_px)² + (σ_L/L)² )
```

(`calibracion.py:341-363`). La dirección de `y` se invierte al pasar a metros (`calibracion.py:493`). La escala es **isotrópica**: un solo `px/m` para `x` e `y`.

#### Validaciones bloqueantes y advertencias

Constantes (`calibracion.py:6-15`):

| Constante | Valor | Efecto |
|---|---:|---|
| `MIN_DISTANCIA_CLIC_PX` | 20 px | Error bloqueante si los clics están más cerca |
| `ADVERTENCIA_DISTANCIA_CLIC_PX` | 80 px | Advertencia si están más cerca |
| `ADVERTENCIA_INCERTEZA_RELATIVA` | 0.05 (5 %) | Advertencia |
| `LIMITE_INCERTEZA_RELATIVA` | 20 % | Error bloqueante |
| `ADVERTENCIA_SIGMA_LARGO_RELATIVA` | 0.01 (1 %) | Advertencia |
| `ADVERTENCIA_SIGMA_CLICK_PX` | 2 px | Advertencia |
| `MIN_DIMENSION_CUADRO_M` / `MAX_DIMENSION_CUADRO_M` | 0.02 / 20 m | Advertencia si la escala implica un cuadro fuera de ese rango |

Lógica (`calibracion.py:216-338`):

- errores → `estado = "invalida"`, `bloquea = True`;
- advertencias sin confirmación → `"requiere_confirmacion"`, `bloquea = True`;
- advertencias confirmadas → `"confirmada_con_advertencias"`, `bloquea = False`;
- sin errores ni advertencias → `"valida"`.

La UI muestra el estado y exige la casilla **“Confirmo explícitamente la calibración pese a sus advertencias”** cuando corresponde (`app.py:3764-3771`, `app.py:3787-3837`).

#### Referencia externa (opcional)

- La UI permite ingresar una **escala externa en px/m** y su incertidumbre (`app.py:3725-3760`).
- **Solo se usa para comparar**, no para calcular (`calibracion.py:385-387`, `app.py:3840-3843`, `main.py:1625-1628`).

### 3.4 Seguimiento

#### Método

La UI ofrece un control segmentado (`app.py:3207-3214`):

- **“Punto marcado · flujo óptico”** (`METODO_PUNTO`, `app.py:2965`);
- **“MOG2 · detección de movimiento”** (`METODO_MOG2`, `app.py:2966`).

En el CLI, el método se deduce de los datos: si hay punto inicial se usa punto + flujo óptico; si no, MOG2 (`main.py:1773-1781`, `tracking.py:193-312`).

#### Punto inicial e instante

- Para el método por punto, **cada video debe tener su propio punto**; no se reutiliza el de otro video (`app.py:3305-3316`, `app.py:528-536`).
- El usuario elige un **instante del clic (s)** (`app.py:3229-3231`); cambiar el instante borra el punto anterior (`app.py:3231`).
- El punto se marca sobre el cuadro de ese instante (`app.py:3232-3288`).
- El tracking arranca en ese píxel y continúa por flujo óptico (`app.py:3238-3241`).
- Para MOG2 no se marca punto (`app.py:3299-3303`).
- En el CLI: `--punto NOMBRE X Y` repetible, `--puntos` como JSON, `--desde`/`--t-punto` para el instante (`main.py:1635-1642`).

#### Métricas de tracking

El tracking devuelve `t_s, x_px, y_px, sx_px, sy_px` (`tracking.py:203`, `tracking.py:381`, `tracking.py:410`). La σ de posición tiene piso `SIGMA_PX = 0.29 px` (`tracking.py:7`, `tracking.py:380-381`). Una pérdida > 5 % genera advertencia en la UI (`app.py:3388-3392`).

### 3.5 Referencia temporal (FPS)

La UI ofrece dos fuentes (`app.py:3675-3682`):

1. **FPS declarados por el video (no verificados)**
   - Se muestran los FPS leídos con OpenCV (`app.py:3107-3116`).
   - El usuario debe confirmar con una casilla que no son FPS experimentales verificados (`app.py:3683-3693`, `app.py:749-750`).
2. **FPS medidos/verificados con referencia temporal**
   - Se piden **valor > 0**, **incertidumbre > 0** y **texto de referencia** no vacío (`app.py:3694-3713`, `app.py:740-748`).
   - En la UI, ese valor se pasa como `fps_led` y `fps_sigma`, y la referencia como `f_led` (`app.py:3990-3993`, `app.py:4016-4018`). No se mide automáticamente el LED desde la UI: el usuario aporta el valor.

En el CLI:

- `--fps-real` para un valor informado a mano (`main.py:1629`);
- `--video-led`, `--f-led`, `--roi` para medirlo automáticamente (`main.py:1630-1633`, `main.py:1705-1728`, `calibracion.py:455-482`).

Prioridad: **LED > `--fps-real` > FPS declarado** (`main.py:628-637`).

Efecto temporal: los tiempos del tracking se generan como `i/fps_declarado` (`tracking.py:381`); luego se reescalan por `fps_declarado/fps_uso` (`main.py:639-641`). Por eso un FPS mal informado afecta **todos** los tiempos y, con ellos, `T`, `ω`, `γ` y `k`.

### 3.6 Tramo de análisis

- La **detección de inicio** es automática: se calcula sobre la envolvente de la componente oscilatoria, con ventana 0.5 s y umbral 0.15 de la amplitud final (`main.py:654-658`, `señal.py:47-134`).
- En la UI no hay control de inicio/fin: se fija `inicio=None`, `fin=None`, `recorte_auto=True` (`app.py:4022-4026`).
- En el CLI:
  - `--inicio` manual;
  - `--fin` manual;
  - `--sin-recorte`;
  - `--ventana-inicio` y `--umbral-inicio` (`main.py:1648-1657`).
- Se exige que el tramo deje al menos 20 cuadros y al menos 20 válidos (`main.py:676-689`).

### 3.7 Parámetros de procesamiento y ajuste

| Parámetro | UI | CLI | Default / valor fijo | Uso |
|---|---|---|---|---|
| Ventana Savitzky–Golay | No expuesta; se lee de sesión | `--ventana` | 11 (`app.py:3845`, `main.py:1634`) | Suavizado y derivadas (`main.py:742`) |
| Eje | No expuesto; se lee de sesión | `--eje` | `auto` (`app.py:3846`, `main.py:1646-1647`) | Elige `x` o `y` por mayor desvío (`main.py:644-648`) |
| Recorte inicial | No expuesto | `--inicio`, `--sin-recorte` | Automático (`app.py:4024`) | Define el tramo del ajuste |
| Fin | No expuesto | `--fin` | Final del registro (`main.py:670-671`) | Define el tramo del ajuste |
| Umbral de residuo | No expuesto | `--residuo-max-pct` | 8 % (`app.py:4038`, `main.py:1611-1612`) | Criterio Aceptable (`calidad.py:140-175`) |
| σ de g estático | No expuesto | `--sigma-g` | 0.01 m/s² (`app.py:4027`, `main.py:1662-1663`) | Solo `k` estático |
| Masas/elongaciones estáticas | No accesibles | `--masas-estaticas`, `--elongaciones` | Sin datos | `k_estatico` y chequeo de período |
| σ de elongación estática | No accesible | `--sigma-elongacion` | Sin datos | `k_estatico` |

La ventana y el eje son parámetros del análisis, pero en este commit **el usuario de la UI no puede cambiarlos**: las claves existen con default y no hay widget que las escriba.

### 3.8 Experimento estático

El CLI permite un chequeo independiente de `k`:

- `--masas-estaticas` y `--elongaciones` deben tener la **misma cantidad** y **al menos 3** puntos (`main.py:1796-1801`).
- Las masas están en kg y las elongaciones en metros (por la forma en que se pasan a `k_estatico`, `ajuste.py:91-109`).
- `k` se obtiene por regresión lineal de `F = m·g` contra elongación (`ajuste.py:91-109`).
- `--sigma-elongacion` agrega la incertidumbre de cada elongación; si falta, el informe lo declara como limitación (`main.py:1580-1581`).
- El resultado se usa para el chequeo de período con y sin masa efectiva (`ajuste.py:112-147`, `main.py:1504-1511`).

En la UI, estas claves se leen (`app.py:3847-3850`) y se usan para construir `args` (`app.py:4031-4032`) y calcular `k_e` (`app.py:4073-4082`), pero **no hay formulario que las complete**. Por lo tanto, en la práctica la UI no ofrece el experimento estático.

Además, el mensaje de ayuda inicial anuncia como “extras opcionales” los “datos de masas y elongaciones para una comprobación estática (al menos 3 pares)” (`app.py:411-413`), pero no se encontró ningún widget ni parser del chat que escriba esas listas. Es una **inconsistencia funcional** entre la ayuda y la entrada implementada en este commit.

---

## 4. Tabla obligatoria de datos

| Dato solicitado | Unidad | Obligatorio u opcional | Por qué se solicita | Qué cálculos afecta | Consecuencia de ingresarlo mal |
|---|---|---|---|---|---|
| Video(s) del experimento | archivo (`mp4/avi/mov/mkv`) | Obligatorio (UI y CLI; en CLI puede reemplazarse por `--trayectoria`) | Es la fuente de la trayectoria | Tracking, `t`, `x`, `y`, ajuste, informe | Sin video no hay análisis; un video equivocado produce una trayectoria y un informe ajenos al experimento |
| Masa colgante | g en UI; kg o g en CLI | Obligatorio (o k dinámica para inferirla) | Entra en la masa efectiva y en `k` | `m_ef = m + m_r/3`; `k = m_ef(ω²+γ²)`; energías; `x_eq` | `k` escala proporcionalmente con la masa; energías y `x_eq` también. No cambia `T`, `ω` ni `γ` |
| Incertidumbre de la masa colgante | g en UI; kg en CLI | Obligatoria en UI; opcional con default 0.001 kg en CLI | Propagación de incertidumbre | σ de `m_ef`, `k`, energías y agregados | Si es 0, las incertidumbres quedan subestimadas (advertencia); si es demasiado grande, el resultado pierde precisión |
| Masa del resorte | g en UI; kg o g en CLI | Obligatoria salvo casilla “desconozco” | Corrige la masa efectiva | `m_ef = m + m_r/3`; `k`; predicción de `T`; energías | Un `m_r` erróneo sesga `k` y el chequeo de período; no afecta `T`, `ω` ni `γ` medidos |
| Incertidumbre de la masa del resorte | g en UI; kg en CLI | Obligatoria salvo casilla “desconozco” | Propagación de incertidumbre | σ de `m_ef` y `k`; agregados | Si es 0, la incerteza de la masa efectiva queda subestimada (advertencia) |
| Casilla “desconozco la masa del resorte” | booleano | Opcional | Permite aproximar `m_r = 0` sin inventar un valor | `m_ef = m`; `k` | Si se marca cuando el resorte no es despreciable, `k` y el chequeo de período quedan sesgados |
| Dos clics sobre la regla | píxeles | Obligatorio en UI; en CLI si se usa `--regla-m` | Define `d_px` de la escala | `s = d_px/L`; posiciones, amplitudes, energías | Clics sobre objetos equivocados o muy próximos producen una escala incorrecta o bloquean la calibración |
| Etiquetas de la regla (extremo 1 y 2) | `cm`, `mm` o `m` | Opcional; si se usan, reemplazan la longitud escrita | Calculan `L` y su incertidumbre a partir de marcas visibles | `L`, `σ_L`, `s`, `σ_s` | Una etiqueta mal leída o una unidad equivocada cambia `L` y por ende `s` (por ejemplo, cm vs mm = factor 10) |
| Unidad de las etiquetas | `cm`, `mm`, `m` | Obligatoria si se usan etiquetas | Convierte a metros | `L`, `σ_L`, `s` | Una unidad equivocada produce un error de escala de 10 o 1000 |
| Longitud real entre marcas | m internamente; se escribe con unidad | Obligatoria (por etiquetas o por chat) | Es la referencia física de la escala | `s = d_px/L`; posiciones, amplitudes, energías | Una longitud errónea cambia `s` de forma inversa; `cm` vs `mm` produce un factor 10 |
| Incertidumbre de la longitud | misma unidad que la longitud | Obligatoria | Propagación de `σ_s` | `σ_s/s`; incertidumbre de posiciones y energías | Si es 0, la incertidumbre de escala se subestima; si supera 20 % relativo, la calibración se bloquea |
| Incerteza del marcado de cada extremo | px | Obligatoria en UI; opcional con default 1 px en CLI | Cuantifica el error de los clics | `σ_s`; validación de distancia entre marcas | Si es 0 o negativa, se bloquea; si es grande, aumenta `σ_s` y puede advertir |
| Escala externa de referencia | px/m | Opcional | Comparación independiente | Solo comparación; no entra en el cálculo | Un valor mal ingresado genera una comparación engañosa, pero no altera resultados |
| Incertidumbre de la escala externa | px/m | Obligatoria si se usa la referencia | Comparación con incertidumbre | Solo comparación | Sin ella no se puede comparar; no altera el análisis |
| Confirmación de advertencias de calibración | booleano | Obligatoria solo si hay advertencias | Evita aceptar una calibración dudosa sin decisión explícita | Habilita o bloquea el análisis | Si se confirma una calibración mala, el análisis sigue con una escala sesgada |
| Método de seguimiento | `Punto marcado · flujo óptico` o `MOG2` | Obligatorio en UI | Define cómo se extrae la trayectoria | Posiciones, σ de posición, pérdidas | MOG2 puede seguir sombras u otros objetos; el punto puede perder la masa por oclusión |
| Punto inicial de la masa | píxeles | Obligatorio en método por punto, por video | Inicializa el flujo óptico | Trayectoria completa | Un punto fuera de la masa produce una trayectoria sin sentido físico |
| Instante del punto inicial | s | Obligatorio en método por punto | El punto debe pertenecer a ese cuadro | Inicio del tracking y tramo | Un instante equivocado hace que el punto no esté sobre la masa en ese cuadro |
| Fuente de FPS | declarado / verificado | Obligatoria | Define la base temporal | `t`, `T`, `ω`, `γ`, `k`, energías | Usar FPS declarados erróneos sesga todos los tiempos y `k` (aproximadamente `k ∝ fps²` si el tiempo se escala mal) |
| FPS verificados | Hz | Obligatorio si se elige “verificado” | Reemplaza al FPS declarado | `t`, `T`, `ω`, `γ`, `k` | Un valor o una unidad equivocados sesgan todo el análisis temporal |
| Incertidumbre de los FPS verificados | Hz | Obligatoria si se elige “verificado” | Propagación de la base temporal | σ de `T`, `ω`, `γ`, `k` | Si es 0 o negativa, no se acepta; si es irreal, las incertidumbres no son creíbles |
| Referencia temporal usada | texto | Obligatoria si se elige “verificado” | Trazabilidad del FPS | Metadatos del informe | Sin referencia, el FPS no se considera verificado |
| Confirmación de FPS declarados | booleano | Obligatoria si se usan declarados | Registra que no son una medición | Habilitación del análisis y metadatos | Sin confirmación no se analiza; confirmar no mejora la calidad del FPS |
| k dinámica medida | N/m | Opcional; alternativa para inferir la masa | Permite estimar `m` si no se pesó | `m = k/(ω²+γ²) − m_r/3`; luego `k` del ajuste y energías | Una `k` incompatible puede dar masa no positiva y bloquear la inferencia |
| Incertidumbre de k dinámica | N/m | Obligatoria si se usa k dinámica | Propagación a la masa inferida | σ de `m`, `k`, energías y agregados | Sin incertidumbre no se acepta la inferencia |
| Ventana Savitzky–Golay | cuadros | No configurable en UI; opcional en CLI | Suavizado y derivadas | `v`, `a`, energías y diagnóstico de bordes | Una ventana inadecuada sesga velocidades y aceleraciones; en la UI queda fija en 11 |
| Eje de oscilación | `auto`, `x`, `y` | No configurable en UI; opcional en CLI | Elige la componente a ajustar | Trayectoria usada, ajuste | Un eje equivocado ajusta ruido o el movimiento perpendicular |
| Inicio del tramo | s | No configurable en UI; opcional en CLI | Evita el transitorio previo a la liberación | `A`, `φ`, `C`, `γ`, calidad | Un inicio demasiado temprano incluye el transitorio; uno tardío deja pocos ciclos |
| Fin del tramo | s | No configurable en UI; opcional en CLI | Limita el ajuste | Ajuste y calidad | Un fin demasiado temprano deja pocos ciclos; uno tardío incluye ruido o choques |
| Masas estáticas | kg | Solo CLI, opcional; requiere elongaciones y ≥3 puntos | Chequeo independiente de `k` | `k_estatico`; chequeo de período | Masas o unidades erróneas dan una `k` estática y un veredicto falsos |
| Elongaciones estáticas | m | Solo CLI, opcional; requiere masas y ≥3 puntos | Chequeo independiente de `k` | `k_estatico`; chequeo de período | Elongaciones o unidades erróneas dan una `k` estática falsa |
| Incertidumbre de elongaciones estáticas | m | Solo CLI, opcional | Propagación en `k_estatico` | σ de `k_estatico` | Si falta, la incertidumbre de `k` estática queda subestimada y se declara en limitaciones |
| Incertidumbre de g (estático) | m/s² | Solo CLI, opcional; default 0.01 | Propagación en `k_estatico` | σ de `k_estatico` | Un valor irreal hace que la incertidumbre de `k` estática no sea creíble |

---

## 5. Propagación de cada dato

### 5.1 Masa y masa efectiva

```text
m_ef = m + m_r/3
k    = m_ef · (ω² + γ²)
T    = 2π/ω
```

(`ajuste.py:77-88`).

- La masa **no interviene** en `T`, `ω` ni `γ`: estos salen del ajuste temporal.
- La masa **sí interviene** en `k`, energías y extensión estática esperada (`main.py:735`, `ajuste.py:150-170`).
- La incertidumbre de la masa y de la masa del resorte se propaga con `ufloat` y se etiqueta como componente común (`main.py:550-569`, `main.py:948-985`), por lo que no se reduce como `1/√N` al agregar repeticiones.

### 5.2 Escala espacial

- `s` convierte `x_px` a metros y `sx_px` a `sx_m` (`calibracion.py:488-494`).
- `σ_s` se propaga como factor sistemático común `1 ± σ_s/s` (`main.py:40-50`), aplicado a `A`, `C`, `x` y energías (`main.py:732-746`, `ajuste.py:158-167`).
- `σ_s` **no altera** `T`, `ω`, `γ` ni `k` (`main.py:83-90`, `main.py:550-558`).
- La escala es común a todos los videos (`main.py:1789-1794`).

### 5.3 Tiempo y FPS

- El tracking usa `t = i/fps_declarado` (`tracking.py:381`).
- Si hay FPS verificado, los tiempos se reescalan (`main.py:639-641`) y `ω`/`γ` se corrigen por el mismo factor (`main.py:722-729`).
- Consecuencia: un error relativo en el FPS se traslada a `T`, `ω`, `γ` y `k`. Si el tiempo queda multiplicado por un factor `f`, entonces `ω` y `γ` se multiplican por `1/f` y `k` por `1/f²` aproximadamente.
- La incertidumbre del FPS se propaga como componente común (`main.py:562-568`).

### 5.4 Posición, velocidad y aceleración

- `σ` de posición por cuadro entra como peso del ajuste (`main.py:684-690`, `main.py:877`).
- La ventana Savitzky–Golay produce `v` y `a` (`señal.py:137-152`, usado en `main.py:742`).
- Los bordes de la ventana se excluyen para `Et` inicial/final y `ΔEt` (`main.py:748-803`).

### 5.5 Tramo

- El inicio automático se basa en la envolvente, no en el desvío total (`señal.py:47-134`).
- El ajuste toma `t = 0` en el inicio del tramo (`main.py:700-701`).
- Si el tramo tiene menos de 20 cuadros o menos de 20 válidos, se aborta (`main.py:676-689`).
- La calidad exige ≥5 ciclos, ≥10 muestras por período, ≤5 % de cuadros perdidos y RMS ≤8 % de la amplitud (`calidad.py:140-175`).

---

## 6. Validaciones y bloqueos

### 6.1 Bloquean el análisis

- Calibración inválida o con advertencias sin confirmar (`calibracion.py:305-323`, `main.py:363-365`, `app.py:3957-3968`).
- Menos de dos marcas, marcas iguales o distancia < 20 px (`calibracion.py:240-253`, `app.py:3955-3956`).
- Falta de longitud o de su incertidumbre (`app.py:3957-3961`, `main.py:1683-1685`).
- Falta de σ de escala cuando se usa `--px-por-m` (`main.py:1679-1682`).
- Falta de masas o incertidumbres requeridas (`app.py:617-641`, `app.py:765-770`).
- Falta de FPS declarados confirmados o de FPS verificados completos (`app.py:733-751`).
- Falta de punto en método por punto (`app.py:528-536`, `app.py:3949-3950`).
- Tramo con < 20 cuadros o < 20 válidos; fin ≤ inicio (`main.py:672-689`).
- Falta de FPS utilizables en la UI: declarados no confirmados o verificados incompletos (`app.py:733-751`). El CLI, en cambio, cae a 1 fps si no puede leer el declarado (`main.py:622-626`).

### 6.2 Advierten pero no bloquean

- Incertidumbre relativa de escala > 5 % (`calibracion.py:288-292`).
- Marcas a menos de 80 px (`calibracion.py:254-255`, `calibracion.py:192-213`).
- σ de marcado > 2 px (`calibracion.py:261-264`).
- σ relativa de longitud > 1 % (`calibracion.py:276-280`).
- Cuadro implícito fuera de 0.02–20 m (`calibracion.py:294-303`).
- Masas fuera de rango, σ cero o resorte mayor que la masa colgante (`calidad.py:27-60`).
- Pérdida de tracking > 5 % (`app.py:3388-3392`, `calidad.py:152-155`).
- FPS verificado que difiere > 10 % del declarado, solo en CLI con LED (`main.py:1719-1726`).

### 6.3 Criterio de estado del ajuste

- `Aceptable`: sin motivos de `criterios_calidad` (`calidad.py:140-175`).
- `inválido`: covarianza singular o pérdida > 30 % o < 5 ciclos (`main.py:702-720`, `main.py:897-901`).
- Otros estados intermedios se documentan en el informe (`main.py:891-896`).

---

## 7. Lo que no se pudo confirmar o no está implementado

1. **Rotación del video:** no se encontró corrección de orientación ni lectura de metadatos de rotación. Un video grabado en vertical puede quedar con ejes intercambiados. **No determinado** si Streamlit/OpenCV lo corrige aguas arriba en todos los casos.
2. **Escalas separadas para `x` e `y`:** solo existe un `px/m` isotrópico (`calibracion.py:493`). No se modelan píxeles no cuadrados ni distorsión de lente.
3. **Distorsión de lente:** no se encontró calibración intrínseca de cámara.
4. **Ventana y eje desde la UI:** las claves se leen pero no se escriben; quedan fijos en 11 y `auto` (`app.py:3845-3846`, `app.py:511-512`, `app.py:801-806`).
5. **Experimento estático desde la UI:** las claves se leen pero no hay formulario que las complete (`app.py:3847-3850`, `app.py:4031-4032`). En la práctica es una función del CLI. La ayuda inicial lo anuncia (`app.py:411-413`), pero no se encontró la entrada correspondiente.
6. **Videos con distinta escala o resolución:** no se valida; se asume un único setup (`main.py:550-558`, `main.py:1789-1794`).
7. **Medición automática de FPS desde la UI:** no se ofrece; el usuario ingresa el valor verificado. La medición automática con LED existe en el CLI (`calibracion.py:455-482`, `main.py:1705-1728`).
8. **Selector de puntos:** se inspeccionó su interfaz Python y el guardado de coordenadas, pero no se auditó en detalle el mapeo interno del componente HTML/JS. **No determinado** si hay correcciones de zoom o de relación de aspecto dentro del componente.
9. **Uso de la resolución del video:** se registra, pero no entra en el cálculo salvo advertencias de tamaño implícito del cuadro (`calibracion.py:294-303`).

---

## 8. Cierre de alcance

- Se inspeccionaron `app.py`, `main.py`, `tracking.py`, `calibracion.py`, `señal.py`, `ajuste.py` y `calidad.py`, además de la documentación del repositorio.
- No se modificó código, configuración, tests ni archivos experimentales.
- No se ejecutó ningún análisis de video.
- No se modificó ningún ZIP.
- El único archivo creado en esta etapa es este informe: `AUDITORIA_02_ENTRADAS_Y_PARAMETROS.md`.

**Pendiente para una etapa posterior (si se solicita):** contrastar estas entradas con el informe generado (`main.py:1251-1594`) y con el ZIP descargable, para verificar que cada dato quede trazado en la salida y que ninguna advertencia se pierda en el camino.
