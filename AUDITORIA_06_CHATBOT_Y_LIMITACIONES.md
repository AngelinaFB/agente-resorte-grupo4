# Auditoría 06 — Chatbot, resultados históricos y limitaciones

Fecha: 2026-12-01  
Repositorio: `C:\Users\crowl\agente-resorte-grupo4`  
Rama/commit auditado: `main`, `1bb25ac`  
Alcance: chatbot de la aplicación, consultas de resultados, gráficos, informes, bibliografía, compatibilidad con ZIP v2/v3 y limitaciones verificables.

## 1. Alcance y método

Esta auditoría se hizo por inspección estática del código y por ejecución de pruebas unitarias existentes. No se ejecutaron videos, no se regeneraron análisis, no se abrió la interfaz en un navegador, no se consultó Ollama y no se modificaron código, pruebas, datos ni ZIP.

Se revisaron principalmente:

- `agente-resorte\app.py`
- `agente-resorte\main.py`
- `agente-resorte\tracking.py`
- `agente-resorte\chatbot\generation.py`
- `agente-resorte\chatbot\evidence.py`
- `agente-resorte\chatbot\cli.py`
- `agente-resorte\chatbot\config.py`
- `agente-resorte\chatbot\README.md`
- `agente-resorte\tests\test_chat_ui.py`
- los ZIP `resultados_resorte.zip` (v2) y `resultados_resorte (1).zip` (v3)

La auditoría 05 contiene el inventario completo de los ZIP y la comparación física detallada. Este informe se concentra en cómo los usa —o no los usa— el chatbot.

## 2. Resumen ejecutivo

1. **El agente no tiene un modo de consulta de ZIP históricos.** No hay importador de ZIP, selector de corridas anteriores ni lectura de `resultados.json` desde archivos subidos por el usuario.
2. **El chat de resultados solo consulta la corrida vigente.** La fuente es `st.session_state["ultimo_analisis"]`, generada por la corrida actual. Si cambian los videos, la calibración, las masas, los FPS o la ventana de análisis, la firma deja de coincidir y el chat rechaza el análisis anterior.
3. **`version_formato` se escribe, pero no se usa para decidir nada.** No se encontró ninguna lectura de ese campo en `app.py` ni en el paquete `chatbot`. No hay migración, adaptador ni rechazo explícito por versión.
4. **La compatibilidad v2/v3 es parcial y defensiva, no un flujo de producto.** El chat tolera algunos campos ausentes mediante valores de respaldo, pero no corrige la diferencia de escala de v2 ni puede cargar un ZIP histórico.
5. **La escala v2 está mal por un factor de 100.** Para el mismo tracking, v2 informa posiciones, amplitudes y velocidades 100 veces mayores que v3, y energías 10 000 veces mayores. `T`, `ω`, `γ` y `k` no se escalan de la misma forma.
6. **El chatbot numérico no usa un LLM.** Responde con valores literales del JSON y reglas de formato. La bibliografía sí puede usar Ollama, pero solo muestra citas textuales verificadas.
7. **Los gráficos no se generan a pedido.** Se muestran los PNG ya guardados en la corrida vigente: `*_senal.png` y `*_ajuste.png`.
8. **La bibliografía exige preparación local.** Necesita índice, embeddings, PDF fuente y, para generar, Ollama con `qwen2.5:7b`. No descarga modelos automáticamente.
9. **Las pruebas unitarias seleccionadas pasaron: 51 pruebas, 0 fallos.** Son pruebas con mocks, no una validación integral con videos, Ollama o navegador reales.

## 3. Funcionalidades verificadas del chatbot

### 3.1 Entrada y enrutamiento

La interfaz del chat está en `app.py:2401-2628`. La entrada acepta texto y archivos de video con `accept_file="multiple"` y tipos `mp4`, `avi`, `mov`, `mkv`, con límite de 200 MB (`app.py:2527-2534`). No hay entrada para ZIP ni para JSON de resultados.

Cuando se adjuntan videos:

- se reemplaza la lista anterior de videos (`app.py:2544-2548`);
- se limpia el estado asociado, incluido `ultimo_analisis` (`app.py:279-340`, en particular `app.py:292`);
- se pide calibración y datos obligatorios (`app.py:2553-2555`).

El router principal es `responder_chat_inicial()` (`app.py:2035-2296`). El orden efectivo es:

1. respuestas sociales;
2. pedido de reformulación bibliográfica;
3. comandos de calibración;
4. pausa/cancelación;
5. protección de estados de carga de datos;
6. consultas numéricas de resultados;
7. pedidos de gráficos;
8. preguntas bibliográficas;
9. carga conversacional de datos;
10. pedido de análisis.

La distinción entre una consulta de resultado y una pregunta conceptual está en `_es_consulta_resultado_chat()` (`app.py:1278-1317`). La consulta numérica se reconoce por magnitudes y por fórmulas como “cuál fue”, “cuánto”, “resultado”, “mi análisis”, etc. Las preguntas que empiezan con “qué es”, “cómo se calcula”, “explicame” o que piden un gráfico se excluyen de esa ruta.

### 3.2 Análisis de videos por chat

El flujo conversacional permite:

- adjuntar uno o varios videos;
- marcar la regla;
- informar la longitud real y su incertidumbre;
- indicar masa colgante o una `k` medida;
- informar la masa del resorte;
- confirmar FPS declarados o aportar FPS verificados;
- pedir `analizar`;
- consultar qué datos faltan.

Las piezas principales son:

- `_mensaje_videos_recibidos_chat()` (`app.py:397-420`);
- `_pendientes_analisis_chat()` (`app.py:754-772`);
- `_preparar_analisis_chat()` (`app.py:423-438`);
- `_estado_preparacion_chat()` (`app.py:516-543`);
- `_obtener_diagnosticos_chat()` (`app.py:856-905`);
- `_resumen_analisis_chat()` (`app.py:372-394`).

El análisis real se dispara después de que `responder_chat_inicial()` deja `analisis_ocupado=True`, y la ejecución se hace en el bloque de `app.py:4150-4212`. Allí se escribe `informe.md`, `resultados.json`, se arma el ZIP en memoria y se guarda `ultimo_analisis` (`app.py:4169-4194`).

Verificación: las pruebas de `FirmasChatTests` confirman que cambios en calibración, masas, FPS, instante de tracking, ventana o eje invalidan el análisis anterior, y que el pedido “analizar” usa la misma validación que la preparación (`tests\test_chat_ui.py:436-565`).

### 3.3 Consulta de resultados numéricos

La función `responder_chat_resultados()` (`app.py:1320-1972`) responde con valores del JSON, no con bibliografía y no con un modelo generativo.

Puede informar, entre otros:

- período `T`;
- período por cruces;
- frecuencia angular `ω`;
- frecuencia ordinaria derivada como `f = 1/T`;
- amortiguamiento `γ`;
- constante elástica con y sin masa efectiva;
- amplitud, posición de equilibrio y fase;
- máximos `x_max`, `v_max`, `a_max`;
- energías `Ec`, `Ep`, `Et` y `ΔEt`;
- seguimiento, cuadros perdidos y tramo analizado;
- FPS declarados/usados y estado de verificación;
- escala espacial;
- χ², RMS, criterios de calidad y alertas;
- masa colgante, masa del resorte y masa efectiva;
- resultado agregado y cantidad de videos.

El formateo se hace con `medida()` y `agregar()` (`app.py:1343-1360`). Si un campo no existe, el chat responde “Ese dato no está disponible en los resultados de este análisis” en lugar de inventarlo.

Puede seleccionar un video por número (“video 2”) o por nombre (`app.py:1328-1341`). Si hay varios videos y no se indica ninguno, responde por todos.

La consulta solo llega a esta función si `_analisis_vigente_chat()` devuelve un análisis (`app.py:2118-2126`). Esa función exige que la firma guardada coincida con la firma de los videos y datos visibles (`app.py:1033-1039`).

### 3.4 Gráficos

La detección está en `_detectar_graficos_chat()` (`app.py:1054-1106`). Reconoce pedidos como:

- “Mostrame el gráfico de señal”;
- “Quiero ver posición, velocidad y aceleración”;
- “Mostrame el gráfico del ajuste”;
- “Quiero ver los residuos”;
- “Mostrame el gráfico de energía”.

El chat no genera imágenes nuevas. Busca archivos ya presentes en `analisis["archivos"]`:

- `*_senal.png`;
- `*_ajuste.png`.

La respuesta se arma en `responder_chat_graficos()` (`app.py:1163-1227`), y las imágenes se resuelven y muestran en `_resolver_imagenes_chat()` y `_mostrar_imagenes_chat()` (`app.py:1240-1275`). Si el archivo no existe, se informa sin imagen. Si el análisis ya no es vigente, no se muestran imágenes.

Verificación: `GraficosChatTests` cubre detección, prioridad sobre bibliografía, archivos faltantes, invalidación por cambio de datos y uso de los bytes del análisis vigente (`tests\test_chat_ui.py:866-1080`).

### 3.5 Informe y descargas

Después de un análisis, `ultimo_analisis` contiene:

- `firma`;
- `informe`;
- `resultados`;
- `archivos`;
- `zip`;
- `fallidos`.

La interfaz permite abrir/cerrar el informe y descargar:

- `informe.md`;
- `resultados.json`;
- `resultados_resorte.zip`.

El panel de resultados está en `app.py:4217-4350`; las descargas están en `app.py:4313-4334`. El botón “Ver informe” de los mensajes del chat solo abre ese panel (`app.py:2494-2521`). El chat no analiza el texto de `informe.md` para responder preguntas narrativas.

### 3.6 Bibliografía

La ruta conceptual es `responder_chat_bibliografia()` (`app.py:1975-2032`). Llama a `chatbot.generation.answer_question()` con `limit=8` y maneja errores de dependencias, índice y ejecución.

El motor bibliográfico:

- recupera candidatos con búsqueda híbrida;
- selecciona evidencia con reglas deterministas (`chatbot\evidence.py`);
- usa Ollama con `qwen2.5:7b` y temperatura 0 (`chatbot\generation.py:21`, `94-118`);
- valida que la respuesta sean citas textuales exactas con referencias (`chatbot\generation.py:220-299`);
- si no hay evidencia aceptada, se abstiene;
- si Ollama falla pero hay evidencia, puede mostrar el fallback extractivo;
- muestra estado (“respaldada”, “parcial” o “evidencia insuficiente”) y fuentes.

La configuración local está en `chatbot\config.py`: `BIBLIOGRAFIA_DIR`, `INDEX_DIR`, `DB_PATH`, `OCHOA_ARCHIVE`, `OLLAMA_URL` (`http://127.0.0.1:11434`). La preparación y reconstrucción del índice se documentan en `chatbot\README.md`.

Verificación: `BibliografiaChatTests` confirma que se muestra la cita y el estado, que se guarda la última pregunta y los `chunk_id` para reformulación, y que se informa cuando falta el índice o SQLite (`tests\test_chat_ui.py:774-818`).

## 4. Manejo de versiones distintas de ZIP

### 4.1 Conclusión principal

**El agente no maneja versiones distintas de ZIP de resultados.**

No se encontró:

- importador de ZIP históricos;
- selector de “análisis vigente” frente a “análisis histórico”;
- lectura de `resultados.json` desde un ZIP subido;
- lista persistente de corridas;
- migración o validación de `version_formato`.

Lo que existe es un único análisis “vigente” en memoria:

- `st.session_state["ultimo_analisis"]` se crea al terminar un análisis (`app.py:4186-4194`);
- `_analisis_vigente_chat()` devuelve ese análisis solo si su `firma` coincide con los videos y datos actuales (`app.py:1033-1039`);
- si la firma no coincide, el chat responde que no hay corrida vigente o que el análisis guardado ya no corresponde;
- al subir nuevos videos se limpia `ultimo_analisis` (`app.py:279-340`);
- no hay almacenamiento en disco de `ultimo_analisis`; es estado de sesión.

La única lectura de ZIP en `app.py` es de escritura, para crear el paquete de descarga (`zipfile.ZipFile(paquete, "w", ...)` en `app.py:4183`). No hay una lectura equivalente con modo `"r"` para importar un ZIP.

`version_formato` se escribe en:

- `main.py:1174` para `resultados.json` (v3);
- `tracking.py:432` para el JSON de tracking (v1).

No se encontró ninguna lectura de `version_formato` en `app.py`. Tampoco se usa para decidir qué campos aceptar, qué escala corregir o qué mensaje mostrar.

### 4.2 Qué diferencias hay entre v2 y v3

La comparación siguiente es para los dos ZIP concretos del repositorio. No debe generalizarse sin verificar el `commit_git` y el `version_formato` de cada archivo.

| Aspecto | v2 (`resultados_resorte.zip`) | v3 (`resultados_resorte (1).zip`) | Impacto práctico |
|---|---|---|---|
| `version_formato` | `2` | `3` | El agente no lo lee; no hay migración |
| `commit_git` | `f798a0b` | `c8214e2` | Son corridas de versiones distintas |
| Escala | `21.5656269469433 ± 0.0362629402332903 px/m` | `2156.5626946943303 ± 4.276591946305244 px/m` | v2 produce longitudes 100× mayores para el mismo tracking |
| Metadatos de escala | 4 campos: `valor`, `sigma`, `unidad`, `origen` | 20 campos, incluidos `metodo`, `formula`, puntos, longitud, sigmas, validación y comparación | v2 tiene mucha menos trazabilidad de calibración |
| `escala.incerteza` | Ausente | Presente, además de `sigma` | El chat usa `sigma` y cae a `incerteza` si falta; el panel usa `sigma` |
| `masa_efectiva` | Ausente | Presente | v2 obliga a derivar `m + m_r/3` desde `masas` |
| `entrada_usuario` | Ausente | Presente | v2 no conserva la entrada original completa |
| `fps.estado` | Ausente | Presente | En v2 el chat asume “declarado no verificado” por defecto |
| `fps.referencia_temporal` | Ausente | Presente | v2 no permite auditar la referencia temporal |
| `fps.declarados_confirmados` | Ausente | Presente | v2 no distingue si el usuario confirmó los FPS |
| `ajuste.incerteza_relativa_escala` | Ausente | Presente | v2 no tiene ese detalle por video |
| `etiquetas_regla` / `m_por_px` en escala | Ausentes | Ausentes en este ZIP v3 | El código actual puede emitirlos, pero este artefacto v3 no los contiene |
| Resultados por video | Presentes y con las mismas claves principales | Presentes | El chat numérico puede leer la mayoría de los campos de ambos |
| `masas` | Presente | Presente | Permite derivar masa efectiva en v2 |
| `resultado_agregado` | Presente | Presente | El chat puede mostrar agregados de ambos, con las salvedades de escala |

### 4.3 Datos que faltan o cambian

**Faltan en v2:**

- `entrada_usuario`: no se puede reconstruir con el JSON la entrada original completa del usuario;
- `masa_efectiva`: el chat puede derivarla desde `masas`, pero no viene calculada ni con la procedencia de v3;
- metadatos ricos de escala: método, fórmula, puntos de la regla, longitud, sigmas, validación y comparación;
- `fps.estado`, `fps.referencia_temporal` y `fps.declarados_confirmados`;
- `ajuste.incerteza_relativa_escala`.

**Cambian entre v2 y v3:**

- la escala y, como consecuencia, las longitudes, amplitudes, velocidades, aceleraciones y energías;
- la posición de equilibrio: v2 `0.0251696 m`; v3 `0.0002516383 m`; la diferencia es consistente con el factor 100 de escala;
- la amplitud: v2 informa alrededor de `2.06 m`; v3 `0.0206069 m`;
- la energía cinética máxima: v2 `13.9205 J`; v3 `0.00139205 J`;
- la energía total inicial: v2 `13.5339 J`; v3 `0.00135339 J`;
- `T`, `ω`, `γ` y `k` cambian solo en dígitos menores, no por la escala: v2 `T=0.8147798936 s` y v3 `T=0.8147798701 s`; v2 `k=6.4121770256 N/m` y v3 `6.4121773956 N/m`.

**No cambia de significado:**

- `recorte.info_inicio.amplitud_final` está en metros en ambos ZIP. v2 da `2.008` y v3 `0.02008` por la escala, no porque uno esté en píxeles y el otro en metros.
- `extension_estatica_esperada` es `16.238 cm` en ambos y no debe confundirse con `posicion_de_equilibrio`.

### 4.4 Cómo reaccionaría el chat ante un JSON v2

Hoy no hay forma de cargar un ZIP v2 por la interfaz. Si en el futuro se inyectara un JSON v2 directamente en `ultimo_analisis`, el comportamiento sería:

- `_analisis_vigente_chat()` lo rechazaría si no tiene una `firma` que coincida con los videos actuales;
- si se le agregara una firma ficticia, `responder_chat_resultados()` podría leer varios campos porque v2 conserva `videos`, `resultados`, `seguimiento`, `masas` y `resultado_agregado`;
- la masa efectiva se derivaría desde `masas` con la fórmula `m + m_r/3` (`app.py:1512-1542`), como ya prueba `test_resultado_deriva_masa_efectiva_si_falta_el_campo`;
- la escala se leería con `sigma` y, si faltara, con `incerteza` (`app.py:1544-1559`);
- los FPS faltantes se mostrarían con el estado por defecto “declarado no verificado” (`app.py:1825-1848`);
- **no se corregiría la escala v2**. El chat mostraría los valores v2 tal como están, sin advertir que son 100× mayores en longitudes y 10 000× mayores en energías.

Por lo tanto, “compatible” en este código significa solo “algunos campos tienen fallback”. No significa “los resultados v2 son equivalentes a v3” ni “el agente puede consultar un ZIP histórico”.

### 4.5 Precauciones

1. **No mezclar v2 y v3 en un mismo promedio, gráfico o conclusión.** La escala no es comparable.
2. **No interpretar un ZIP viejo como si fuera una corrida vigente.** El agente no tiene flujo de importación y `ultimo_analisis` no persiste.
3. **Verificar siempre `version_formato`, `commit_git` y `escala.valor` antes de comparar.**
4. **No normalizar a ciegas.** Para estos ZIP, los valores centrales de longitud/amplitud/velocidad de v2 son aproximadamente 100× los de v3, y las energías 10 000×. Pero las incertidumbres no escalan exactamente igual; una corrección manual debe documentarse y verificar la escala real.
5. **No confundir `sigma` con `incerteza` al escribir un adaptador.** v2 solo trae `sigma`; v3 trae ambos. El panel de informe usa `escala["sigma"]`, mientras que el chat tolera `incerteza`.
6. **No asumir que todo v3 tiene los campos del código actual.** El ZIP v3 auditado no incluye `etiquetas_regla` ni `m_por_px`, aunque el código actual pueda emitirlos.
7. **No usar `recorte.info_inicio.amplitud_final` como píxeles.** Está en metros en ambos ZIP.
8. **No comparar `posicion_de_equilibrio` con `extension_estatica_esperada`.** Son magnitudes distintas.

## 5. Limitaciones del chatbot

### 5.1 Limitaciones confirmadas por código

- **Solo análisis vigente.** No hay historial de corridas ni selector de análisis anteriores.
- **Sin persistencia en disco.** `ultimo_analisis` vive en `st.session_state`; se pierde al reiniciar la sesión o el servidor.
- **Sin lectura de ZIP históricos.** La única operación ZIP de la app es crear el ZIP de descarga.
- **Sin validación de versión.** `version_formato` se escribe pero no se lee.
- **Sin migración de esquema.** Los fallbacks son locales y no convierten un v2 completo a un formato canónico.
- **Sin advertencia de escala v2.** El chat no marca que un resultado v2 pueda ser 100× mayor en longitudes.
- **Resultados numéricos por reglas, no por lenguaje natural libre.** Una pregunta con sinónimos no previstos puede caer en “fuera de alcance” o en bibliografía.
- **El chat no analiza el texto del informe.** Responde desde el JSON, no desde `informe.md`.
- **Los gráficos son archivos estáticos.** No se generan nuevos gráficos a partir de una consulta.
- **Solo hay dos gráficos disponibles.** `*_senal.png` y `*_ajuste.png`.
- **La bibliografía no es un chatbot general.** Exige evidencia y citas exactas; puede abstenerse o responder parcialmente aunque “sepa” la respuesta.
- **La bibliografía no reemplaza una revisión académica.** Una cita literal no garantiza que la fuente sea correcta o suficiente.
- **Sin OCR integrado.** El ingest marca páginas que requieren OCR (`chatbot\ingest.py`), y la evidencia rechaza páginas con `needs_ocr`; no se encontró un paso de OCR que las recupere.
- **Dependencias locales para bibliografía.** Índice, embeddings, PDF y Ollama deben estar preparados; los modelos no se descargan automáticamente (`chatbot\README.md`, `requirements-chatbot.txt`).
- **Ochoa.rar depende de `tar.exe`.** La extracción usa `tar.exe` del sistema (`chatbot\ingest.py:76-98`).
- **La app no verifica que el ZIP descargado sea reimportable.** El ZIP se ofrece como descarga, pero no como formato de entrada.
- **El panel de informe es menos tolerante que el chat.** Usa `escala_json["sigma"]` y `escala_json["origen"]` directamente (`app.py:4282-4287`); un esquema futuro que solo traiga `incerteza` podría romper esa vista aunque el chat funcione.

### 5.2 Limitaciones no verificadas

No deben asumirse como funcionando ni como rotas sin una prueba adicional:

- ejecución real de Ollama con el modelo `qwen2.5:7b`;
- existencia y calidad del índice bibliográfico local;
- comportamiento con PDFs escaneados o con OCR pendiente;
- tiempos reales de recuperación/generación y comportamiento ante timeout;
- carga de videos grandes cerca del límite de 200 MB;
- estabilidad de la interfaz en navegador durante todo el flujo;
- procesamiento real de videos, calibración y tracking;
- compatibilidad con ZIP futuros o con versiones distintas de las dos auditadas;
- persistencia de `st.session_state` entre reinicios;
- recuperación ante ZIP o JSON corruptos;
- calidad de las respuestas bibliográficas más allá de las pruebas unitarias con mocks.

### 5.3 Verificación ejecutada

Se ejecutaron las pruebas unitarias seleccionadas de `tests\test_chat_ui.py`:

```text
python.exe -m unittest -v \
  tests.test_chat_ui.FirmasChatTests \
  tests.test_chat_ui.RespuestasChatTests \
  tests.test_chat_ui.BibliografiaChatTests \
  tests.test_chat_ui.EnrutadoChatTests \
  tests.test_chat_ui.GraficosChatTests
```

Resultado: **51 pruebas ejecutadas, 0 fallos**. Streamlit emitió advertencias de `missing ScriptRunContext` por ejecutarse fuera de `streamlit run`; no implican fallo de las pruebas.

Estas pruebas usan objetos simulados para la bibliografía y para partes de Streamlit. No prueban el flujo completo con videos reales, Ollama real ni un navegador.

## 6. Recomendaciones

Si el producto necesita consultar resultados históricos, no alcanza con “hacer más tolerante” el chat. Se necesita un flujo explícito:

1. permitir subir un ZIP o un `resultados.json` histórico;
2. leer y validar `version_formato`;
3. aplicar un adaptador por versión;
4. conservar el archivo original y su `commit_git`;
5. mostrar una advertencia si la escala es sospechosa o incompatible;
6. impedir mezclar corridas v2 y v3 en agregados;
7. mantener separado el “análisis vigente” del “análisis histórico”;
8. agregar pruebas de integración con los ZIP reales, no solo con JSON sintéticos.

Para la bibliografía, las pruebas faltantes más importantes son: índice ausente, SQLite inaccesible, Ollama apagado, modelo no instalado, página con OCR pendiente y timeout.

## 7. Conclusión

El chatbot funciona como asistente de la **corrida vigente**: puede guiar la carga de datos, disparar el análisis, responder valores del JSON, mostrar los gráficos guardados, abrir el informe y responder preguntas bibliográficas con evidencia citada.

No funciona como visor de resultados históricos. No hay importación de ZIP, no hay selección entre versiones y `version_formato` no se usa. La compatibilidad v2/v3 es solo parcial a nivel de campos; la diferencia de escala de v2 sigue presente y no se corrige ni se advierte. Cualquier conclusión que compare v2 con v3 debe tratar a v2 como un artefacto heredado con escala defectuosa, no como una corrida equivalente.
