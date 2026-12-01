# agente-resorte-grupo4

## Ejecutar la aplicación en Windows

Requisitos: Python 3.10 o posterior e Internet para la preparación inicial. Abrí PowerShell en la carpeta raíz del repositorio y ejecutá:

```powershell
cd .\agente-resorte
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-ExecutionPolicy -Scope Process Bypass
.\setup-chatbot.ps1
```

`setup-chatbot.ps1` instala las dependencias del chatbot, instala Ollama si hace falta, descarga BGE-M3 y prepara el índice y los embeddings locales desde los PDF. La descarga y la preparación pueden tardar. Hay que completar este paso para que el chat responda consultas bibliográficas; el analizador de videos puede ejecutarse sin el índice bibliográfico.

Para que el chat también genere respuestas con Qwen, al terminar el setup ejecutá:

```powershell
ollama pull qwen2.5:7b
```

Sin Qwen, el backend puede mostrar citas textuales verificadas, pero no generar una respuesta normal con el modelo. Cada integrante prepara estos datos localmente; no se suben los modelos ni las bases al repositorio. Más detalles en [agente-resorte/chatbot/README.md](agente-resorte/chatbot/README.md).

### Iniciar Streamlit

Desde la carpeta `agente-resorte`:

```powershell
.\.venv\Scripts\python.exe -m streamlit run .\app.py
```

Para reconstruir el índice después de cambiar los PDF, ejecutá `.\setup-chatbot.ps1 -RebuildIndex` desde esa misma carpeta.

## DATOS DE LA ESTRUCTURA GENERAL ##

En `agente-resorte/requirements.txt` están las dependencias:
instalación
```
cd .\agente-resorte
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

> Sin internet: `pip download -r requirements.txt -d wheels/` y luego `pip install --no-index --find-links wheels/ -r requirements.txt`.

## INTERFAZ PARA ANALIZAR VIDEOS

Desde la carpeta `agente-resorte`, arrancá la interfaz:
```
.\.venv\Scripts\python.exe -m streamlit run .\app.py
```

La interfaz combina el chat con un panel lateral de preparación o de informe. Adjuntá
uno o varios videos con el botón **➕** del cuadro de mensaje; la respuesta del chat
incluye el botón **Abrir preparación del video**. La preparación avanza por etapas:
calibrar la regla, configurar el seguimiento, ingresar las masas o una `k`
medida, confirmar los FPS y revisar el análisis. **Ampliar cuadro** abre una vista mayor
para marcar los extremos de la regla y, si elegís el seguimiento por punto, la masa en
cada video. También podés elegir MOG2, que no requiere marcar la masa.

En la etapa de datos, **Ingresar masas** abre el formulario para ingresar las masas y
sus incertezas; **Ingresar k** abre otro formulario para la constante elástica, su
incerteza y la masa del resorte opcional. Al guardar k, la masa colgante se estima a
partir del seguimiento de los videos; si desconocés la masa del resorte, podés
aproximarla a cero. La longitud real de la regla también se informa por chat, o se
calcula a partir de las etiquetas ingresadas en la preparación. Las masas o k se validan
y guardan al tocar **Confirmar etapa y continuar**; el panel se cierra y el chat indica
cuál es el paso siguiente. Al final, tocá **Confirmar marcado y analizar**. Si faltan
marcas o datos, el chat y el panel indican qué completar.
Escribí **calibrar** para volver a abrir la preparación si hace falta. Las opciones
avanzadas del análisis no se muestran.

Sin videos ni informe se muestra únicamente el chat. El historial tiene
desplazamiento propio, el cuadro para escribir queda integrado abajo dentro del
panel y los puntos de la izquierda permiten volver a preguntas anteriores. La
disposición está fijada para pantallas de 1920 × 1080: el ancho de la app es
1680 px; el chat mide 900 px cuando no hay panel, 700 px junto a la preparación y
560 px junto al informe, que recibe más espacio horizontal. El historial tiene 460 px
de alto. La preparación y el informe tienen desplazamiento vertical propio; sus
botones de cierre ocultan el panel y centran el chat. Al terminar, el informe queda
oculto y el mensaje del chat muestra el resumen y las acciones **Ver informe** y
**Volver a calibrar**. El detalle,
los gráficos y las descargas del informe, el JSON o un ZIP aparecen en un panel lateral.
Podés preguntar por cualquier magnitud (período, ω, γ, k, amplitudes, energías).
Las preguntas sobre física se responden con la bibliografía de la cátedra y sus citas.
Los videos se procesan desde una carpeta temporal; no los agregues al repositorio.

## CON RESPECTO A LOS VIDEOS ##
No suban videos al repo. Pesan mucho. Pónganlos en Google Drive y dejen el link en el README (agrego *.mp4 al .gitignore)


## RESPECTO A CADA ARCHIVO
# Calibracion
La escala espacial es un dato del experimento. No hay valor predeterminado para videos reales: se calcula como `s = distancia_px / longitud_real_m` a partir de dos clics sobre la regla y de la longitud real informada por quien filmó. La incerteza se propaga como `σ_s = s·√[(√2·σ_click/d)² + (σ_longitud/longitud)²]`.

El valor `2000 px/m` que aparece en `generador_sintetico.py` es la verdad del video sintético usada como prueba automatizada; nunca se usa como calibración de un video real. En el estado vigente del proyecto, `2262.44 px/m` es la escala declarada por el Grupo 8 para su análisis, no una constante del agente. El detalle completo está en [INFORME_ESTADO_2026-11-28.md](INFORME_ESTADO_2026-11-28.md).

`fps_real_con_led` solo se usa si se filma un LED o cronómetro con el mismo setup, como pide la receta. Si no hay LED, los FPS quedan marcados como declarados y sin verificar.

# Señal
>Cómo probarlo
Correr tracking.py y después calibracion.py para tener tabla_m.csv.
Correr python señal.py.
Mirar salidas/señal.png: la aceleración cruda debería ser ruido puro y la filtrada una cosenoide limpia. Si la filtrada se ve aplastada, la ventana es demasiado grande.

>Qué probar y reportar
Ventana: probar 7, 11, 21, 41. Muy chica no limpia el ruido, muy grande aplasta la amplitud de a(t). Elegir con un criterio explícito. Por ejemplo, la ventana más chica donde el error de a(t) respecto de la verdad sintética deja de bajar. Con datos sintéticos pueden calcularlo porque conocen a(t) exacta.
Orden: 3 es un buen punto de partida.
Comparación obligatoria: crudo vs filtrado para x, v y a (ya sale en el gráfico).
Limitación a anotar: incerteza_cruda asume ruido independiente entre cuadros. Después del filtrado, σv y σa ya no valen así. Para la incerteza final conviene usar el ajuste del paso siguiente (ajuste.py), que es donde sale k con su error.
No suban videos al repo. Pesan mucho. Pónganlos en Google Drive y dejen el link en el README (agrego *.mp4 al .gitignore)

# Generador Sintético
Con esto puedo generar diferentes ruidos
python generador_sintetico.py --semilla 1 --salida sint1.mp4
python generador_sintetico.py --semilla 2 --salida sint2.mp4

# Main
Prueba con el sintético (la escala es la verdad del generador, no una calibración real):
python generador_sintetico.py
python tracking.py sintetico.mp4 --ver

Con videos reales, calculando la escala desde la regla:
python main.py videos/*.mp4 --masa <kg> --sigma-masa <kg> --masa-resorte <kg> --sigma-masa-resorte <kg> \
  --regla-m <longitud_regla_m> --sigma-regla-m <sigma_m> --sigma-click-px <px> \
  --fps-real <fps_declarado> --eje y \
  --masas-estaticas <kg...> --elongaciones <m...>

O, si el experimentador ya informó la escala y su incerteza:
python main.py videos/*.mp4 --masa <kg> --sigma-masa <kg> \
  --px-por-m <px/m> --sigma-px-por-m <px/m> --eje y

`--px-por-m` y `--regla-m` son mutuamente excluyentes. Con videos reales, completá siempre la incerteza de la escala. Si la validación de calibración produce advertencias, el análisis se bloquea salvo que se agregue `--confirmar-calibracion-advertencias`; los errores no se pueden confirmar.

Argumentos de incerteza:
- `--px-por-m` / `--sigma-px-por-m`: escala declarada por el experimentador y su incerteza, en px/m. El segundo es obligatorio con el primero.
- `--regla-m` / `--sigma-regla-m`: longitud real de la regla y su incerteza, en metros; requiere marcar dos extremos.
- `--sigma-click-px`: incerteza del marcado de cada extremo, en píxeles; se guarda en `resultados.json` junto con los puntos usados.
- `--confirmar-calibracion-advertencias`: acepta explícitamente advertencias de calibración; no habilita calibraciones con errores.
- `--escala-referencia-px-por-m` / `--sigma-escala-referencia-px-por-m`: comparación informativa externa; nunca reemplaza la escala calculada.
- `--sigma-g`: incerteza de g para el k estático, en m/s² (default 0.01).
- `--sigma-elongacion`: incerteza de cada elongación para el k estático, en m (un valor o uno por punto); si no se da, el informe lo anota en limitaciones.

fps real medido con LED:
- `--video-led RUTA`: video corto de un LED que parpadea, filmado con el mismo setup que los videos del experimento; mide los fps reales y los usa en lugar de `--fps-real` (si se dan los dos, gana el LED).
- `--f-led HZ`: frecuencia conocida del parpadeo del LED en Hz (obligatorio junto con `--video-led`).
- `--roi X Y W H`: región del LED en el cuadro en píxeles; si no se da, se usa el brillo de todo el cuadro.
- La incerteza del fps medida con el LED se propaga a T, γ y k, y el informe indica qué fps se usó, de dónde salió y con qué error.
- El resultado agregado separa σ_est (dispersión entre videos/√N) de σ_sis (fps, masa y masa del resorte comunes, sin dividir por √N); `resultados.json` agrega `<variable>_est`, `<variable>_sis` y `<variable>_tot` sin cambiar las claves existentes.

>Si hay varias marcas del mismo color, `trackear()` sigue por continuidad la más cercana al cuadro anterior y descarta los saltos mayores al umbral adaptativo (`SALTO_*`), informando por `print` y en `trackear.ultimo_resumen` los cuadros descartados y los que tuvieron más de un candidato.
>Si la detección falla o se pega a otras cosas, los rangos HSV de COLORES son el primer lugar a ajustar. Con --ver ves enseguida si engancha el objeto correcto.
Los colores saturados (rojo, verde, azul) funcionan mejor que el negro o el blanco. Pinten o pongan una marca de color fuerte sobre la masa.
Si hay otros objetos del mismo color en la imagen (ropa, carteles), el filtro del contorno más grande puede engancharse al equivocado. Cuiden el fondo.

### Rastreo desde un instante

--desde T inicia la trayectoria en el cuadro correspondiente al instante T en segundos. Debe incluir un punto marcado en ese instante: --punto VIDEO X Y --desde T (o --t-punto T). Los cuadros anteriores no forman parte del CSV. Para varios videos, los objetos de --puntos pueden incluir punto: [x, y] y t_punto_s: T; los formatos anteriores siguen iniciando en t=0. La app ofrece el campo Instante del clic (s) por video y muestra el cuadro de ese instante.
