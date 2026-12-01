# Auditoría 04 — Incertidumbres y calidad

**Proyecto:** agente de análisis de oscilaciones amortiguadas de un resorte (Grupo 4)  
**Alcance:** inspección estática del código y de la documentación existente. No se ejecutaron videos, no se reprocesaron datos, no se modificaron parámetros físicos ni código.  
**Fecha de la inspección:** 2026-12-01  
**Repositorio:** `C:\Users\crowl\agente-resorte-grupo4`  
**Código principal:** `agente-resorte\main.py`, `agente-resorte\app.py` y módulos `tracking.py`, `calibracion.py`, `señal.py`, `ajuste.py`, `calidad.py`.

Este informe distingue, cuando corresponde:

- **Confirmado:** comportamiento verificable directamente en el código inspeccionado.
- **Inferido:** consecuencia matemática o práctica de una implementación confirmada, sin una validación experimental propia.
- **No determinado:** aspecto que el código no implementa, no informa o no permite decidir sin ejecutar/medir.

La idea central es separar cuatro cosas que el programa a veces presenta juntas:

1. la **calidad del seguimiento** (cuánto y cómo se siguió la masa),
2. la **calidad del ajuste matemático** (residuos y convergencia),
3. la **incertidumbre de los parámetros** (covarianza y sistemáticas declaradas),
4. la **validez física** del resultado (si el modelo y las comparaciones independientes son razonables).

---

## Resumen ejecutivo

- El programa propaga incertidumbres con `uncertainties.ufloat`, pero no todas las fuentes entran en ese cálculo. La masa, la masa del resorte, la escala espacial, los FPS verificados y algunos parámetros del ajuste tienen propagación explícita. La incertidumbre de la posición por cuadro se usa en los pesos del ajuste; la de velocidad y aceleración **no** se propaga al pipeline, salvo mediante los parámetros ajustados y factores de corrección.
- La escala espacial se aplica como **sistemática común post-ajuste** para amplitud, posición de equilibrio, posiciones, velocidad y energías, pero **no** se propaga a período, frecuencia angular, amortiguamiento ni constante elástica. Esto está documentado en `main.py:40-92` y `main.py:732-746`.
- Los FPS declarados por el archivo se registran como **no verificados** y no tienen una incertidumbre numérica asignada; el código usa `sigma_fps=0.0` en ese camino. Eso no significa que la incertidumbre temporal sea cero: significa que no está cuantificada (`main.py:628-641`; `app.py:3670-3724`).
- El ajuste usa pesos `1/sx`, agrega un piso de ruido `sigma_extra` estimado con MAD de los residuos y vuelve a ajustar con pérdida robusta `soft_l1` fija (`f_scale=1.0`). El χ² reducido que se informa con `sx_eff` **no es un criterio independiente** de la calidad, porque `sigma_extra` se estima de los propios residuos (`ajuste.py:15-66`; `main.py:865-866`; `main.py:1395-1400`).
- La interpolación de cuadros perdidos se usa para construir señales filtradas, cruces por cero y energías, aunque el informe dice que «la interpolación se reserva para los gráficos». El ajuste sí usa solamente cuadros con detección válida. Es una discrepancia documental confirmada (`main.py:650-690`, `main.py:742`, `main.py:824`, `main.py:1301-1303`).
- El estado `Aceptable` se decide por porcentaje de perdidos en el tramo, ciclos observados, muestras por período y RMS del residuo relativo a la amplitud. No usa χ², saltos, candidatos múltiples, redetecciones ni alertas de cruces como criterios de estado (`calidad.py:140-175`; `main.py:536-547`).
- La agregación entre videos separa una componente estadística y una sistemática común, pero para `N >= 2` la componente estadística es la dispersión entre valores nominales dividida por `√N`, no la combinación de las incertidumbres individuales de cada ajuste (`main.py:948-985`).

---

## Parte A — Incertidumbres

### A.0. Mapa de propagación observado

Cadena declarada por el propio programa:

`video(s) -> tracking -> calibración -> señal -> ajuste -> informe` (`main.py:3`).

Cadena efectiva relevante para incertidumbres:

1. **Tracking:** posición en px por cuadro y una `sx/sy` por cuadro (`tracking.py:203`, `tracking.py:373-386`).
2. **Conversión espacial:** `x_m = (x_px - x0)/s`, `y_m = -(y_px - y0)/s`, `sx_m = sx_px/s` (`calibracion.py:485-504`).
3. **Corrección temporal:** `t_uso = t_archivo * fps_declarado / fps_uso` (`main.py:639-641`).
4. **Selección de eje y relleno:** el eje se elige por desvío; se rellena con interpolación lineal solo para las señales posteriores; el ajuste usa la serie cruda con detección válida (`main.py:642-690`).
5. **Ajuste:** modelo amortiguado, pesos iniciales `1/sx`, piso `sigma_extra`, segunda pasada robusta (`ajuste.py:10-66`; `main.py:701`).
6. **Cantidades derivadas:** `T`, `ω`, `γ`, `k`, `k_sin`, `A`, `C`, `φ`, energías y máximos (`ajuste.py:77-88`, `ajuste.py:150-170`, `ajuste.py:173-217`).
7. **Correcciones sistemáticas post-ajuste:** `corr_fps` para `ω` y `γ`; `corr_escala` para `A`, `C`, posiciones, velocidad y energías (`main.py:722-746`).
8. **Agregado:** solo videos aceptables; componentes común/no común e IC95 t (`main.py:948-985`, `main.py:988-993`).

### A.1. Masa colgante `m`

- **Qué representa:** masa de la pesa o masa colgante del sistema.
- **Cómo se determina:** entrada obligatoria del usuario, en gramos en la interfaz o con `--masa`/`--masa-g` en CLI. En la interfaz se guarda como masa confirmada y se convierte a kg (`app.py:3422-3478`, `app.py:3617-3626`; `main.py:1599-1603`, `main.py:1666-1669`).
- **Ecuación de entrada:** el valor se usa directamente como `m` en `m_ef = m + m_r/3`, en `k_sin = m(ω²+γ²)` y en `x_eq = m·g/k` (`ajuste.py:77-88`; `calidad.py:63-65`; `main.py:735`).
- **Incertidumbre informada:** `sigma_masa`, ingresada por el usuario. En CLI tiene un valor predeterminado de `0.001 kg` si no se indica (`main.py:1602-1603`). La interfaz exige que no sea negativa, pero permite cero (`app.py:651-656`).
- **Propagación:** se crea `ufloat(m, sigma_m)` con etiqueta común (`main.py:550-561`). Influye en `m_ef`, `k` con masa efectiva, `k_sin`, `x_eq` y `Ec`; también en el agregado de `k` como componente sistemática común.
- **Tipo:** instrumental y, en la práctica, sistemática común a todos los videos de una misma corrida. La incertidumbre declarada puede incluir resolución de balanza, pero el código no lo distingue.
- **Supuestos:** masa puntual; valor y sigma independientes; no hay correlación declarada entre masa colgante y masa del resorte; la masa de ganchos, hilo o soporte está incluida en `m` si el usuario así lo decide.
- **No contemplado:** calibración de la balanza, flotabilidad, masa del aire desplazado, corrosión, variación de masa durante el experimento, correlación entre masas, incertidumbre de la fracción efectiva del resorte.
- **No asumir cero:** si el usuario o el CLI dejan `sigma_masa=0`, el programa lo acepta o usa el default del CLI, pero `advertencias_masas` avisa que `k`, energías y promedio quedan subestimados (`calidad.py:35-39`). Un `sigma=0` declarado no es una medición de incertidumbre nula.

### A.2. Masa del resorte `m_r`

- **Qué representa:** masa del resorte que se incorpora al modelo mediante la aproximación de masa efectiva `m_r/3`.
- **Cómo se determina:** entrada del usuario; si se marca «desconozco la masa del resorte», se fija `m_r=0` y `sigma_mr=0` (`app.py:3418-3447`, `app.py:644-676`). En CLI el valor predeterminado es `0.0 kg` y `sigma_mr=0.0001 kg` (`main.py:1604-1610`).
- **Ecuación:** `m_ef = m + m_r/3`; la interfaz muestra explícitamente `(1/3)·m_r` (`app.py:3647-3655`).
- **Incertidumbre informada:** `sigma_masa_resorte`. Se propaga como `(1/3)·sigma_mr` dentro de `m_ef` (`main.py:95-116`; `app.py:3647-3655`).
- **Propagación:** afecta `m_ef`, `k` con masa efectiva, `x_eq` (a través de `k`), `Ep`/`Et` por `k`, y el agregado de `k` como sistemática común.
- **Tipo:** instrumental y sistemática común. La aproximación `1/3` es un supuesto de modelo, no una incertidumbre estadística.
- **Supuestos:** resorte uniforme, masa distribuida, modelo de masa efectiva de un resorte ideal con un extremo fijo y el otro con masa; se desprecia la masa de espiras activas no uniformes, la no linealidad y el amortiguamiento interno del resorte.
- **No contemplado:** incertidumbre del coeficiente `1/3`, masa de soportes, dependencia de la masa efectiva con la amplitud o con la frecuencia, masa del resorte fuera de la aproximación cuasiestática.
- **No asumir cero:** la opción «desconozco» fija `m_r=0` y `sigma_mr=0`; es una **decisión de modelo**, no una medición. El programa emite advertencia por `sigma_mr<=0`, pero no convierte esa ignorancia en una incertidumbre numérica (`calidad.py:40-44`).

### A.3. Masa efectiva `m_ef`

- **Qué representa:** masa inercial efectiva del oscilador.
- **Cómo se determina:** `m_ef = m + m_r/3` (`ajuste.py:77-88`; `main.py:95-116`).
- **Ecuación de incertidumbre:** si `m` y `m_r` se suponen independientes,
  \[
  \sigma_{m_{ef}} = \sqrt{\sigma_m^2 + \left(\frac{\sigma_{m_r}}{3}\right)^2}.
  \]
- **Tipo:** combinación de incertidumbres instrumentales/sistemáticas comunes.
- **Entra en:** `k_con_mef = m_ef(ω²+γ²)`, `Ec = ½ m_ef v²`, `Et`, `Ea`, y el agregado de `k`.
- **Supuestos:** independencia entre `m` y `m_r`; linealidad de la suma; la fracción `1/3` se trata como exacta. No hay término de covarianza porque el código no lo declara.
- **No contemplado:** incertidumbre del modelo de masa efectiva; correlación entre masas; masa efectiva dependiente de la frecuencia; efectos de la sujeción.

### A.4. Longitud de referencia de la regla `L`

- **Qué representa:** longitud física entre dos marcas o etiquetas de la regla usada para calibrar.
- **Cómo se determina:** el usuario ingresa dos etiquetas y su unidad (`cm`, `mm` o `m`), o una longitud total con su incertidumbre. La interfaz calcula la diferencia y la convierte a metros (`app.py:3489-3599`; `calibracion.py:131-189`).
- **Ecuación:** con etiquetas `l₁`, `l₂` y factor `f` de unidad,
  \[
  L = |l_2-l_1|\,f.
  \]
  Si se ingresan incertidumbres por etiqueta:
  \[
  \sigma_L = f\sqrt{\sigma_{l_1}^2+\sigma_{l_2}^2}.
  \]
  Si se ingresa la incertidumbre de la longitud total, se usa directamente `sigma_L` convertida a metros (`calibracion.py:154-176`).
- **Incertidumbre informada:** `sigma_L` o `sigma_etiqueta1/2`. No hay un valor predeterminado silencioso: si falta, la interfaz/CLI no permite continuar (`calibracion.py:161-167`; `main.py:1683-1685`).
- **Tipo:** instrumental (resolución de la regla, lectura de etiquetas), con posible componente sistemática por paralaje, alineación y perspectiva.
- **Supuestos:** las etiquetas son exactamente los extremos usados para la escala; las incertidumbres de etiqueta son independientes; no hay error de calibración de la regla ni de fabricación; la regla está en el mismo plano que el movimiento.
- **No contemplado:** error de calibración de la regla, dilatación térmica, perspectiva, rotación del plano, distorsión de lente, lectura analógica no lineal, marcas no coincidentes con los clics.
- **No asumir cero:** si no se informa, el programa no inventa un valor; bloquea o pide confirmación (`calibracion.py:161-167`; `main.py:1683-1685`).

### A.5. Selección de los puntos de calibración

- **Qué representa:** los dos clics que definen la distancia en píxeles entre las marcas de la regla.
- **Cómo se determina:** el usuario marca dos puntos en el primer cuadro del primer video; el código calcula la distancia euclídea. La interfaz exige que los dos puntos sean distintos (`app.py:3776-3784`, `app.py:3955-3956`; `calibracion.py:341-363`).
- **Ecuación:** para `p₁=(x₁,y₁)` y `p₂=(x₂,y₂)`,
  \[
  d = \sqrt{(x_2-x_1)^2+(y_2-y_1)^2}.
  \]
  Con una incertidumbre independiente `sigma_clic` por coordenada/punto,
  \[
  \sigma_d = \sqrt{2}\,\sigma_{\text{clic}}.
  \]
  El código usa `math.sqrt(2)*sigma_punto_px` (`calibracion.py:354-355`, `calibracion.py:266`).
- **Incertidumbre informada:** `sigma_clic` en píxeles. Interfaz: mínimo `0.1`, máximo `20.0`, valor inicial `1.0 px` (`app.py:3665-3669`). CLI: `--sigma-click-px`, default `1.0 px` (`main.py:1621-1622`).
- **Tipo:** instrumental/estadística de marcado, más una componente sistemática de selección (qué punto de la marca se elige).
- **Supuestos:** los dos clics son independientes y representan exactamente las marcas; no hay error de redondeo distinto al declarado; la incertidumbre se aplica igual en `x` e `y`; no hay correlación entre clics.
- **No contemplado:** error de selección del operador más allá de `sigma_clic`, efecto de zoom/pan, subpíxel real del marcado, distorsión local, clics sobre marcas de distinto grosor, repetibilidad entre personas.
- **Umbrales asociados:** distancia menor que `20 px` bloquea; menor que `80 px` genera advertencia; `sigma_clic>2 px` genera advertencia (`calibracion.py:6-11`, `calibracion.py:249-264`). Estos umbrales son criterios de calidad de la calibración, no incertidumbres del resultado.

### A.6. Escala espacial `s` (px/m)

- **Qué representa:** factor de conversión entre píxeles y metros.
- **Cómo se determina:** dos caminos:
  1. dos clics y longitud real: `s = d/L` (`calibracion.py:341-363`);
  2. escala informada directamente: `--px-por-m` con `--sigma-px-por-m` (`calibracion.py:395-423`; `main.py:1613-1620`).
- **Ecuación de incertidumbre:** para el camino de regla,
  \[
  \frac{\sigma_s}{s}
  =
  \sqrt{\left(\frac{\sigma_d}{d}\right)^2+
        \left(\frac{\sigma_L}{L}\right)^2}
  =
  \sqrt{\left(\frac{\sqrt{2}\,\sigma_{\text{clic}}}{d}\right)^2+
        \left(\frac{\sigma_L}{L}\right)^2}.
  \]
  El código implementa exactamente esa raíz de suma de cuadrados (`calibracion.py:357-363`).
- **Incertidumbre informada:** `sigma_s` se guarda y se convierte en `ufloat(1, sigma_s/s)` para la corrección sistemática (`main.py:40-50`).
- **Dónde entra:** `corr_escala` multiplica `A`, `C`, posiciones, velocidad y energías; en `p_datos`, `A` y `C` se multiplican después del ajuste (`main.py:732-746`; `ajuste.py:150-170`).
- **Dónde no entra:** por diseño, no modifica `T`, `ω`, `γ` ni `k`, porque esas cantidades dependen solo del tiempo y de masas, no de la escala espacial (`main.py:83-91`; `main.py:550-558`).
- **Tipo:** instrumental (regla y clic) y sistemática común. La componente de escala es común a todos los videos de la corrida porque se calcula una sola vez (`main.py:1789-1794`, `main.py:550-558`).
- **Supuestos:** mismo `setup` para todos los videos; escala constante en todo el cuadro; sin distorsión de lente ni perspectiva; la regla y el movimiento están en el mismo plano; el eje de calibración es paralelo al movimiento o la escala es isótropa.
- **No contemplado:** distorsión radial/tangencial, rotación del plano, cambio de zoom, relación de aspecto no cuadrada, error de calibración de la regla, efecto de la profundidad, escala variable con la posición.
- **Validación de calidad:** la incertidumbre relativa `sigma_s/s` se evalúa contra `5 %` (advertencia) y `20 %` (error/bloqueo); el tamaño implícito del cuadro se contrasta con `[0.02, 20] m`; las advertencias requieren confirmación explícita (`calibracion.py:6-13`, `calibracion.py:282-303`, `calibracion.py:305-316`).
- **No asumir cero:** si se usa `--px-por-m`, el CLI **obliga** a dar `--sigma-px-por-m`; con `--regla-m` obliga a `--sigma-regla-m` (`main.py:1679-1693`). Aun así, una `sigma_s` declarada por el usuario puede ser una estimación subjetiva; el código no la valida experimentalmente.

### A.7. Posición detectada de la masa

- **Qué representa:** posición del centro de la masa en cada cuadro, en píxeles, y su incertidumbre asociada.
- **Cómo se determina:** dos modos:
  - **MOG2** si no se da punto inicial: contornos de movimiento, se elige el más cercano al cuadro anterior, con umbral de salto (`tracking.py:344-371`).
  - **Punto seleccionado** si se da un punto: flujo óptico local con verificación hacia atrás y mediana robusta; plantilla solo si el flujo nunca se inicializó (`tracking.py:281-343`).
- **Ecuación de posición:** la tabla guarda `(t_i, x_i, y_i, sx_i, sy_i)`; para MOG2 `sigma=SIGMA_PX`; para flujo,
  \[
  \sigma_i = \max\left(\text{SIGMA\_PX},
  \frac{\operatorname{mediana}(\|\Delta_j-\Delta_{\text{med}}\|)}
       {\sqrt{n_{\text{consistentes}}}}\right),
  \]
  con `SIGMA_PX=0.29 px` (`tracking.py:7`, `tracking.py:168-183`).
- **Incertidumbre en metros:** después de la calibración,
  \[
  \sigma_{x,m}=\frac{\sigma_{x,px}}{s}.
  \]
  Se usa como `sx` en el ajuste: `weights=1/sx` y luego `sx_eff` (`calibracion.py:485-504`; `ajuste.py:42-54`).
- **Tipo:** estadística/empírica del tracking (dispersión de rasgos) e instrumental (píxel, plantilla, flujo). El piso `0.29 px` es una constante fija, no una incertidumbre calibrada para cada video.
- **Supuestos:** ruido de posición no correlacionado entre cuadros; la dispersión de rasgos representa el error de posición; el centroide/plantilla no tiene sesgo; el objeto es rígido y no rota; no hay oclusión; el piso `0.29 px` es representativo.
- **No contemplado:** error sistemático de centroide por iluminación, fondo, sombra o movimiento; correlación temporal del error; error por interpolación de cuadros perdidos; error por desenfoque o rolling shutter; error de asociación entre cuadros; incertidumbre por cambios de plantilla; sesgo por elegir el contorno más cercano.
- **Manejo de huecos:** los cuadros sin detección quedan `NaN`; el ajuste los descarta; las señales posteriores se rellenan por interpolación lineal (`señal.py:14-20`; `main.py:650-690`). La interpolación **no** agrega una incertidumbre formal y puede reducir artificialmente el peso aparente de los huecos en las señales derivadas.
- **No asumir cero:** `SIGMA_PX=0.29` es un piso; en videos reales el error puede ser varios píxeles, como el propio comentario del código reconoce (`ajuste.py:18-22`). El piso no debe interpretarse como error nulo ni como error real medido.

### A.8. Tiempo y FPS

- **Qué representa:** instante de cada cuadro y su incertidumbre.
- **Cómo se determina:** el tracking usa `t_i = i/fps` con el FPS declarado por `cv2.CAP_PROP_FPS` (`tracking.py:212-214`, `tracking.py:381`). En el análisis, el FPS de uso se elige con prioridad:
  1. FPS medido con LED (`fps_led`),
  2. `--fps-real` (valor informado a mano),
  3. FPS declarado por el video (`main.py:628-637`).
- **Corrección temporal:** si el FPS de uso difiere del declarado,
  \[
  t_{\text{uso}}=t_{\text{archivo}}\frac{fps_{\text{declarado}}}{fps_{\text{uso}}}.
  \]
  (`main.py:641`).
- **Incertidumbre informada:**
  - LED: `fps_sigma` calculado a partir de la dispersión de períodos entre picos y de la cuantización de cuadros:
    \[
    \sigma_{fps}=\sqrt{\left(f_{LED}\frac{\operatorname{std}(\Delta n)}{\sqrt{N}}\right)^2+
    \left(\frac{f_{LED}}{\sqrt{12N}}\right)^2},
    \]
    (`calibracion.py:455-482`). Se asume `f_LED` exacta; no se propaga una incertidumbre de la frecuencia del LED.
  - FPS verificado en la interfaz: valor y `sigma_fps` ingresados por el usuario, más una referencia temporal obligatoria (`app.py:3694-3717`).
  - FPS declarado: `sigma_fps=0.0` en el código; el estado se registra como `declarado_no_verificado` (`main.py:635-637`, `main.py:198-212`; `app.py:3683-3693`). Esto es una **ausencia de cuantificación**, no una incertidumbre nula.
- **Propagación a parámetros:** si `sigma_fps>0`, se construye
  \[
  corr_{fps}=1\pm\frac{\sigma_{fps}}{fps_{\text{uso}}}
  \]
  y se multiplican `ω` y `γ` por `corr_fps` (`main.py:722-730`). Por lo tanto:
  - `T = 2π/ω` cambia como `1/corr_fps`;
  - `k = m_ef(ω²+γ²)` cambia como `corr_fps²`;
  - la velocidad usada en energías se escala por `corr_v=corr_fps` (`ajuste.py:150-170`).
- **Tipo:** instrumental (reloj de cuadros, FPS del archivo), estadística (dispersión de picos del LED) y sistemática común (si el FPS es común a todos los videos).
- **Supuestos:** intervalo entre cuadros constante; FPS único para todo el video; LED con frecuencia conocida y estable; picos detectados correctamente; no hay cuadros duplicados/perdidos; no hay *variable frame rate*; el `fps` declarado no cambia durante el video.
- **No contemplado:** *jitter* temporal, *dropped frames*, *VFR*, *rolling shutter*, latencia de captura, error de la frecuencia del LED, incertidumbre del FPS declarado no verificada, diferencia entre FPS nominal y FPS real no medida.
- **No asumir cero:** en el camino declarado, `fps_sigma=0.0` pero el propio código advierte que no es una medición experimental (`main.py:211-212`); el estado `declarado_no_verificado` es una advertencia de calidad, no una incertidumbre numérica.

### A.9. Velocidad y aceleración

- **Qué representa:** derivadas de la posición usadas para energías y diagnósticos.
- **Cómo se determina:** `procesar()` calcula:
  - crudo: `v_c = gradiente(x,t)`, `a_c = gradiente(v_c,t)`;
  - filtrado: `x_f = Savitzky-Golay(x)`, `v_f = SG(gradiente(x_f))`, `a_f = SG(gradiente(v_f))`.
  (`señal.py:142-161`).
- **Ecuación de derivada:** `np.gradient` usa diferencias centrales en el interior y laterales en los bordes (`señal.py:142-145`).
- **Incertidumbre en el pipeline:** **no se propaga una incertidumbre de `v` o `a` como arreglo**. Existe una función `incerteza_cruda(dt, sx)` que estima
  \[
  \sigma_v\approx\frac{\sqrt{2}\,\sigma_x}{2\,dt},\qquad
  \sigma_a\approx\frac{\sqrt{2}\,\sigma_v}{2\,dt},
  \]
  pero solo se usa en el bloque `__main__` de `señal.py`, no en `main.py` ni en el informe (`señal.py:164-168`, `señal.py:209-219`).
- **Qué sí se propaga:** las energías usan `corr_escala` para `x` y `v`, y `corr_v` para `v`; los parámetros del ajuste (`ω`, `γ`, `k`, `C`) llevan sus incertidumbres de covarianza y correcciones. Pero la incertidumbre punto a punto de `x`, `v` y `a` no entra en `Ec`, `Ep` o `Et` como término independiente (`ajuste.py:150-170`; `main.py:742-746`).
- **Tipo:** estadística/numérica (derivada y filtro), instrumental (posición y tiempo), sistemática (filtro, borde, escala y FPS).
- **Supuestos:** ruido de posición independiente; muestreo uniforme; el filtro Savitzky-Golay preserva la dinámica; la ventana `11` y orden `3` son adecuados; los bordes se tratan con diferencias laterales.
- **No contemplado:** correlación del ruido después del filtrado, efecto de borde del SG en la velocidad, error de interpolación de huecos, incertidumbre de la ventana/orden, aliasing, derivadas de una señal suavizada que no conserva exactamente la dinámica.
- **Calidad asociada:** `comparar_crudo_filtrado` calcula el RMS de la diferencia crudo-filtrado para `x`, `v`, `a`; es un diagnóstico de cuánto mueve el filtro, no una incertidumbre (`señal.py:171-189`; `main.py:817-818`). El informe reconoce el efecto de borde y excluye medio ancho de ventana para `Et` inicial/final y `ΔEt` (`main.py:748-803`, `main.py:1460-1495`).

### A.10. Parámetros del ajuste `A`, `γ`, `ω`, `φ`, `C`

- **Qué representan:** parámetros del modelo de oscilador amortiguado:
  \[
  x(t)=A\,e^{-\gamma t}\cos(\omega t+\phi)+C,
  \]
  con `t` medido desde el inicio del tramo (`ajuste.py:10-12`; `main.py:699-701`).
- **Cómo se determinan:** ajuste por mínimos cuadrados ponderados con `lmfit`:
  1. semilla de `ω` por FFT;
  2. ajuste inicial con `weights=1/sx`;
  3. estimación de `sigma_extra = 1.4826·MAD(residuos)`;
  4. `sx_eff = sqrt(sx²+sigma_extra²)`;
  5. segunda pasada con `least_squares`, pérdida `soft_l1`, `f_scale=1.0`.
  (`ajuste.py:15-66`).
- **Incertidumbre informada:** `res.covar` se convierte en variables `ufloat` correlacionadas con `correlated_values` (`ajuste.py:69-74`). La covarianza incluye las correlaciones entre parámetros del ajuste, pero no las sistemáticas externas (escala y FPS) salvo que luego se apliquen los factores `corr_*`.
- **Qué otras incertidumbres intervienen:** `sx` (posición) en los pesos; `sigma_extra`; `corr_fps` para `ω` y `γ`; `m` y `m_r` para `k`; `corr_escala` para `A` y `C` en la salida de datos; no hay término de error en `t` (errores en la variable independiente).
- **Tipo:** incertidumbre de ajuste (covarianza), estadística (residuos) y sistemática (modelo, pérdida robusta, piso de ruido).
- **Supuestos:** el modelo es correcto; los residuos son aproximadamente independientes; `sx` representa la escala de error; `sigma_extra` captura el exceso de ruido; la pérdida `soft_l1` reduce el peso de outliers; los límites `A>=0`, `γ>=0` no sesgan la solución cerca de la frontera; la semilla FFT encuentra el modo dominante.
- **No contemplado:** error de modelo (resorte no lineal, fricción seca, amortiguamiento no viscoso, masa efectiva variable), correlación temporal de residuos, error en `t`, errores sistemáticos de posición, selección de la ventana de ajuste, incertidumbre por el recorte automático/manual, robustez frente a outliers no capturados por MAD.
- **Covarianza robusta:** el código conserva `res.covar` de `lmfit`; con pérdida `soft_l1` no se calcula una covarianza específica para el objetivo robusto. **Inferido:** la covarianza debe considerarse aproximada y no necesariamente equivalente a la de un ajuste cuadrático estándar. El propio código comenta que `res.redchi` con pérdida robusta no es un χ² comparable (`ajuste.py:59-65`).
- **Singularidad:** si `res.covar is None`, el resultado se marca inválido (`main.py:702-720`). No se intenta regularizar ni estimar una incertidumbre alternativa.

### A.11. Período `T`

- **Qué representa:** período del movimiento oscilatorio.
- **Cómo se determina:** a partir de la frecuencia angular ajustada:
  \[
  T=\frac{2\pi}{\omega}.
  \]
  (`ajuste.py:77-88`).
- **Incertidumbre informada:** se propaga por `ufloat` desde `ω` y su covarianza; si hay `corr_fps`, `ω` ya fue multiplicada por ese factor, por lo que `T` incorpora la sistemática temporal (`main.py:722-730`). La escala espacial no entra en `T`.
- **Chequeo independiente:** `periodo_por_cruces` calcula el período medio por cruces por cero ascendentes interpolados; si hay menos de dos cruces ascendentes usa todos los cruces y duplica el intervalo. Devuelve media, desvío por ciclo, `N_ciclos` y `sigma_T` (`calidad.py:79-127`; `main.py:824-840`).
- **Alerta:** se compara `T_cruces` con `T` ajustado; si
  \[
  |T_{\text{cruces}}-T|>\max\left(3\,\frac{\sigma_{T,\text{cruces}}}{\sqrt{N}},
  0.001\,T\right),
  \]
  se marca una alerta (`main.py:825-834`). Es un chequeo, no una corrección ni un término de incertidumbre del resultado final.
- **Tipo:** ajuste (T desde covarianza), estadística (dispersión entre cruces), sistemática (FPS y filtro).
- **Supuestos:** `ω` representa la frecuencia angular del modelo; la señal filtrada tiene cruces regulares; la interpolación de cruces es válida; los cruces no están sesgados por el filtro o por huecos.
- **No contemplado:** error de `T_cruces` combinado formalmente con `T`; dependencia de `T` con amplitud (no linealidad); deriva de frecuencia; incertidumbre por ventana de ajuste; cruces en señales con ruido no gaussiano.
- **No asumir cero:** `sigma_T_cruces` puede ser `0.0` si hay un solo período; eso no demuestra un período exacto (`calidad.py:120-123`).

### A.12. Frecuencia angular `ω`

- **Qué representa:** pulsación del modelo amortiguado.
- **Cómo se determina:** parámetro ajustado, con semilla FFT y refinamiento por mínimos cuadrados (`ajuste.py:31-42`). Luego se corrige por FPS si corresponde (`main.py:722-730`).
- **Incertidumbre informada:** covarianza del ajuste, más `corr_fps`; no incluye escala espacial. Se informa en `resultados_json` como `frecuencia_angular` (`main.py:1038-1047`).
- **Tipo:** ajuste/estadística y sistemática temporal.
- **Supuestos:** el pico dominante de la FFT es el modo físico; el modelo lineal amortiguado es válido; no hay modos acoplados.
- **No contemplado:** error de modelo, no linealidad, frecuencia dependiente de amplitud, aliasing, incertidumbre de la ventana de análisis, correlación entre `ω` y `γ` no capturada fuera de `res.covar`.

### A.13. Amortiguamiento `γ`

- **Qué representa:** tasa de decaimiento exponencial del modelo.
- **Cómo se determina:** parámetro ajustado con límite inferior `0` (`ajuste.py:36-40`). Se corrige por FPS si corresponde (`main.py:722-730`).
- **Incertidumbre informada:** covarianza del ajuste; puede ser asimétrica cerca del límite `γ=0`. El programa marca «amortiguamiento compatible con cero» cuando `γ.n < 2·γ.s` (`main.py:1068-1069`, `main.py:1536`).
- **Tipo:** ajuste/estadística, con posible sesgo sistemático por modelo y filtro.
- **Supuestos:** amortiguamiento viscoso lineal; decaimiento exponencial único; no hay fricción seca ni amortiguamiento dependiente de la velocidad de forma no lineal.
- **No contemplado:** incertidumbre del modelo de amortiguamiento, asimetría de la distribución, efecto del límite `γ>=0`, dependencia con amplitud, amortiguamiento interno del resorte, acoplamiento con masa efectiva.

### A.14. Constante elástica dinámica `k`

- **Qué representa:** constante elástica inferida del movimiento.
- **Cómo se determina:**
  \[
  k_{\text{con }m_{ef}}=m_{ef}(\omega^2+\gamma^2),
  \qquad
  k_{\text{sin }m_{ef}}=m(\omega^2+\gamma^2).
  \]
  (`ajuste.py:77-88`).
- **Incertidumbre informada:** `ufloat` que combina `m`/`m_r`, `ω` y `γ`, incluyendo covarianza del ajuste y `corr_fps`; no incluye escala espacial porque `k` no depende de ella (`main.py:722-730`, `main.py:83-91`).
- **Tipo:** ajuste + instrumental/sistemática de masa y tiempo.
- **Supuestos:** modelo masa-resorte amortiguado; `m_ef=m+m_r/3`; `ω²+γ²` representa `k/m_ef`; no hay corrección por masa del aire ni por rigidez del soporte.
- **No contemplado:** incertidumbre del modelo de masa efectiva, no linealidad del resorte, histéresis, masa de la sujeción, rigidez serie del soporte, dependencia de `k` con la amplitud.
- **Comparación estática:** `k_estatico` ajusta `F=mg` contra elongación; incluye la covarianza de la recta, `sigma_g` y opcionalmente `sigma_elongacion`. **No incluye** la incertidumbre de las masas estáticas ni una covarianza entre puntos; si `sigma_elongacion` es `None`, esa contribución queda fuera (`ajuste.py:91-109`). Es una comparación independiente, no una corrección de `k` dinámica.

### A.15. Energías `Ec`, `Ep`, `Et`

- **Qué representan:** energía cinética, potencial elástica y total del modelo medido.
- **Cómo se determinan:**
  \[
  E_c=\frac12 m_{ef}v_f^2,\qquad
  E_p=\frac12 k(x_f-C)^2,\qquad
  E_t=E_c+E_p.
  \]
  (`ajuste.py:150-170`).
- **Correcciones aplicadas:** `corr_escala` multiplica `x_f`, `C` y `v_f`; `corr_v` multiplica `v_f`. Luego `Ec`, `Ep` y `Et` quedan correlacionados por los mismos `ufloat` (`ajuste.py:162-170`; `main.py:742-746`).
- **Incertidumbre informada:** las energías son arreglos de `ufloat`; incluyen masa efectiva, `k`, `C`, `corr_fps` y `corr_escala`, según corresponda. No incluyen la incertidumbre punto a punto de `x`/`v`, ni el error de interpolación, ni el error de filtrado como término independiente.
- **Tipo:** ajuste + instrumental/sistemática (masa, escala, FPS), con contribución estadística de los parámetros.
- **Supuestos:** `v_f` es una derivada válida de la posición filtrada; `C` es el equilibrio correcto; las correcciones sistemáticas son multiplicativas y comunes; no hay otras fuerzas no conservativas además del amortiguamiento modelado.
- **No contemplado:** disipación no viscosa, energía del resorte no modelada, energía cinética de la masa del resorte distribuida, pérdidas por fricción, error de borde del filtro, error de interpolación, incertidumbre de la posición en cada punto.
- **Diagnóstico:** `energia_analitica` compara `Et` con la solución analítica usando valores nominales; `energia_borde` cuantifica el sesgo en los extremos del filtro (`calidad.py:130-137`; `main.py:748-803`). Es un chequeo de consistencia, no una validación experimental independiente.

### A.16. Extensión estática esperada `x_eq` y máximos

- **Extensión estática:** `x_eq = m·g/k` con `g=9.81±0.01 m/s²` (`calidad.py:63-65`; `main.py:735`). Se informa en cm y se compara con la extensión medida; no se usa para corregir el ajuste. **Observación de auditoría:** la llamada usa `m` (masa colgante) con `k_con_mef` (que incluye `m_ef`), de modo que el valor informado no es exactamente `m_ef·g/k`; es una decisión/posible inconsistencia de modelo, no una incertidumbre (`main.py:735`, `main.py:1291-1296`).
- **Máximos:** `maximos()` calcula máximos analíticos de `|x|`, `|v|` y `|a|` a partir de los parámetros ajustados y su covarianza (`ajuste.py:173-217`). Incluye la correlación del ajuste; `A` y `C` pueden llevar `corr_escala`; `ω` y `γ` llevan `corr_fps`. No incluye error de modelo ni error punto a punto.

### A.17. Propagación al resultado agregado

- Se agregan solo videos con estado `aceptable` (`main.py:988-993`).
- Para cada magnitud `T`, `ω`, `γ`, `k`, `k_sin`:
  - `σ_est` = desvío estándar de los valores nominales / `√N` si `N>=2`; con `N=1`, se usa la suma en cuadratura de las componentes **no comunes** del `ufloat` (`main.py:958-975`).
  - `σ_sis` = suma en cuadratura de las componentes etiquetadas como comunes (`masa`, `masa_resorte`, `fps`); no se divide por `√N` (`main.py:953-969`).
  - `σ_tot = sqrt(σ_est²+σ_sis²)` (`main.py:977-985`).
  - IC95 con t de Student solo para `2 <= N < 10` (`calidad.py:178-193`).
- **Supuestos:** las repeticiones son independientes; la dispersión entre videos representa variabilidad estadística; las sistemáticas comunes son las mismas para todos; no hay correlación entre repeticiones por compartir escala (la escala no entra en las magnitudes agregadas) ni por otros factores no etiquetados.
- **No contemplado:** ponderación por incertidumbre individual (para `N>=2` no se usan las `sigma` de cada ajuste), detección formal de outliers, componentes sistemáticas no etiquetadas, correlación entre videos por condiciones ambientales, reproducibilidad de la calibración entre videos (se usa una sola escala para todos).
- **No asumir cero:** con `N=1` no hay dispersión; el programa usa la incertidumbre del ajuste, pero eso no mide reproducibilidad. Con `N>=10` no se informa IC95 t aunque sí media y componentes.

---

## Parte B — Calidad

### B.1. Calidad del seguimiento

El resumen de tracking se construye en `tracking.py:414-427` y se conserva en los metadatos (`tracking.py:431-454`). Campos y significado:

| Campo | Qué mide | Cómo se calcula | Uso |
|---|---|---|---|
| `cuadros` | Cuadros leídos desde el primer cuadro usado | Longitud de la tabla | Denominador de pérdidas |
| `detectados` | Cuadros con posición válida | Contador de `x_y is not None` | Numerador de detección |
| `perdidos` | Cuadros sin posición | `cuadros - detectados` | Calidad global |
| `saltos_descartados` | Candidatos MOG2 rechazados por salto | Contador cuando `salto > umbral` | Solo MOG2 |
| `frames_con_multiples_candidatos` | Cuadros con más de un contorno | Contador `len(contornos)>1` | Ambigüedad potencial |
| `cuadros_con_flujo` | Cuadros resueltos por flujo óptico | Contador | Modo punto |
| `cuadros_con_plantilla` | Cuadros resueltos por plantilla | Contador | Modo punto, respaldo |
| `redetecciones` | Discrepancias flujo-plantilla contadas | Incremento cuando hay plantilla usable pero no coherente con el flujo | Diagnóstico, no re-identificación real |
| `metodo` | Modo de tracking | Texto fijo | Trazabilidad |

**Detalles confirmados:**

- **MOG2:** umbral de salto inicial `60 px`; después, `max(8 px, 4·mediana(saltos aceptados))`, con mediana de hasta 15 saltos y al menos 5 muestras (`tracking.py:10-14`, `tracking.py:186-191`, `tracking.py:344-371`). Un candidato que supera el umbral se descarta y el cuadro queda sin detección; no se intenta una re-identificación global.
- **Punto seleccionado:** el flujo óptico se prioriza; la plantilla solo se usa si el flujo **nunca** pudo inicializarse (`tracking.py:323-339`). Esto reduce el enganche al fondo, pero deja sin respaldo los cuadros donde el flujo falla después de haber funcionado.
- **Plantilla:** `UMBRAL_PLANTILLA=0.55`, actualización cada 30 cuadros con score `>=0.85` y coherencia con flujo dentro de `8 px` (`tracking.py:16-23`, `tracking.py:309-322`).
- **Flujo:** verificación hacia atrás, error máximo `40`, tolerancia de retorno `2 px`, mediana robusta y filtro de consistencia (`tracking.py:132-183`).
- **No hay re-identificación por apariencia, oclusión explícita, rotación, escala o múltiples objetos.** El contador de «redetecciones» no debe interpretarse como un algoritmo de re-ID.

**Limitación de interpretación:** los contadores de saltos, múltiples candidatos y redetecciones se informan, pero **no** entran en el estado `Aceptable` ni en la covarianza. Un video puede ser `Aceptable` con muchos candidatos múltiples si los otros criterios pasan.

### B.2. Calidad del ajuste matemático

Métricas y cálculo:

- **Residuos:** `residuos = x - res.best_fit` (`ajuste.py:62-63`).
- **RMS del residuo:** `rms_residuo = sqrt(mean(residuos²))` en metros (`ajuste.py:63`; `main.py:821`).
- **RMS relativo a la amplitud:** `100·rms_residuo/A` (`main.py:822`); si `A<=0` o el RMS no es finito, se usa `inf` (`main.py:821-822`, `calidad.py:147-150`).
- **χ² reducido estándar:** `sum((residuos/sx_eff)²)/dof`, con `dof=max(1, n−n_params)` (`ajuste.py:61-65`).
- **χ² sin piso de ruido:** `res0.redchi` del ajuste inicial con `sx` original (`ajuste.py:64`).
- **σ extra:** `1.4826·MAD(residuos del ajuste inicial)`; si no es finito o es negativo, se fija en `0.0` (`ajuste.py:43-47`). Se usa para `sx_eff`.
- **Ciclos observados:** `(t_rec[-1]−t_rec[0])/T` (`main.py:819`).
- **Muestras por período:** `T·fps_uso` (`main.py:820`).
- **Covarianza:** `res.covar`; si es `None`, el resultado es inválido (`main.py:702-720`).

**Interpretación:**

- El χ² con `sx_eff` no es una prueba independiente: `sigma_extra` se estima de los mismos residuos y se agrega para evitar χ² inflados por un piso de tracking subestimado (`ajuste.py:18-22`). Por eso el estado nuevo no usa χ² como criterio (`main.py:536-547`, `main.py:1395-1400`).
- Con pérdida `soft_l1`, `res.redchi` no es un χ² estándar; el código guarda `redchi_estandar` aparte y es el que se muestra en `resultado["redchi"]` (`ajuste.py:59-65`; `main.py:865`).
- Un RMS bajo puede convivir con un sesgo sistemático (por ejemplo, recorte, filtro o modelo incorrecto). Un RMS alto puede deberse a outliers o a una incertidumbre de tracking subestimada. El programa muestra ambos χ² y el RMS para diagnóstico, pero no demuestra que el modelo sea físicamente correcto.

### B.3. Criterios de estado y umbrales

**Criterio `Aceptable`** (`calidad.py:140-175`):

1. `perdidos_analisis <= 5 %`,
2. `ciclos >= 5`,
3. `muestras_T >= 10`,
4. `RMS residuo / amplitud <= residuo_max_pct` (por defecto `8 %`, configurable con `--residuo-max-pct`).

Si falla cualquiera, el estado es `Revisar` con motivos explícitos. El estado `Inválido` se aplica si:

- el resultado ya venía inválido,
- `perdidos_analisis > 30 %`,
- `ciclos < 5`,
- `singular=True` (covarianza nula),
(`main.py:536-547`).

**Criterio viejo, conservado solo para comparación:** `perdidos <=5 %`, `0.3 <= redchi <=3`, `ciclos>=5`, `muestras_T>=10`; se calcula en `estado_video_anterior` y se muestra junto al nuevo (`main.py:523-533`, `main.py:1369-1400`). **No decide** el estado actual.

**Umbrales adicionales que no cambian el estado pero generan advertencias/limitaciones:**

- `γ` compatible con cero (`γ.n < 2γ.s`) → advertencia (`main.py:1068-1069`, `main.py:1536`).
- `T_cruces` difiere de `T` más de `max(3·SEM, 0.1 % T)` → alerta (`main.py:825-834`).
- `RMS/A` por encima del umbral → limitación (`main.py:1537-1542`).
- más de 5 % de perdidos en el tramo → limitación (`main.py:1518-1528`).
- más de 50 % de perdidos → limitación explícita de no confiabilidad (`main.py:1524-1528`).
- χ² fuera de `0.3–3` → limitación diagnóstica, no estado (`main.py:1529-1533`).
- inicio manual que difiere del automático → limitación (`main.py:1550-1567`).
- `k` estática ausente o sin `sigma_elongacion` → limitación (`main.py:1580-1581`).
- menos de 5 repeticiones → limitación (`main.py:1577`).
- FPS no verificado → limitación (`main.py:1578`).

### B.4. Alertas y advertencias de calibración y masas

- **Calibración:** errores bloquean; advertencias requieren confirmación explícita. El estado puede ser `invalida`, `requiere_confirmacion`, `confirmada_con_advertencias` o `valida` (`calibracion.py:305-337`). Se informan distancia entre clics, σ de distancia, incertidumbre relativa, dimensiones implícitas del cuadro y comparación con referencia externa (`calibracion.py:325-337`; `main.py:119-182`).
- **Masas:** `advertencias_masas` avisa si `sigma_m<=0`, `sigma_mr<=0`, masa >1 kg, masa <5 g o resorte más pesado que la masa colgante (`calidad.py:27-60`). No aborta el análisis.
- **Referencia externa de escala:** se compara, no se usa para calcular ni corregir (`calibracion.py:99-119`; `main.py:168-176`). El `z` de comparación se informa solo si ambas incertidumbres son positivas.
- **FPS:** el estado `declarado_no_verificado` y la advertencia de que los FPS del archivo no son una medición experimental se registran en informe/JSON (`main.py:185-214`; `main.py:1198-1214`).

### B.5. Calidad de la agregación

- Solo se promedian estados `aceptable`; los `Revisar` se excluyen (`main.py:988-993`).
- `σ_est` con `N>=2` es dispersión/`√N`, no la combinación de incertidumbres individuales; con `N=1` se usa la incertidumbre no común del ajuste (`main.py:958-975`).
- `σ_sis` se extrae de las componentes etiquetadas como comunes y no se divide por `√N` (`main.py:953-969`).
- IC95 t solo si `2 <= N < 10`; con `N>=10` no se calcula (`calidad.py:178-193`).
- Si no hay ningún video aceptable, no se calcula agregado y se informa el motivo (`main.py:1221-1247`).
- **Limitación:** no hay prueba de homogeneidad entre repeticiones ni detección de outliers más allá del estado; la reproducibilidad se describe, no se valida estadísticamente.

### B.6. Calidad de la calibración frente a calidad del resultado

La calibración puede ser `valida` y el ajuste puede ser `Revisar`, o al revés. Son controles separados:

- la calibración evalúa clics, longitud, escala relativa y dimensiones;
- el estado del video evalúa pérdida de cuadros, ciclos, muestreo y RMS;
- ninguno de los dos evalúa por sí solo la validez física del modelo.

---

## Parte C — Separación de conceptos

### C.1. Calidad del seguimiento

**Qué es:** cuánto y cómo se siguió la masa en la imagen.  
**Indicadores confirmados:** porcentaje de perdidos en todo el video y en el tramo, saltos descartados, candidatos múltiples, redetecciones, cuadros con flujo/plantilla, `sx` mediana.  
**Qué no prueba:** que la posición corresponda al centro de masa, que no haya sesgo por iluminación/fondo, que el movimiento sea rígido o que el eje elegido sea el físico.

### C.2. Calidad del ajuste matemático

**Qué es:** qué tan bien el modelo elegido describe los datos usados.  
**Indicadores confirmados:** RMS del residuo, RMS/A, χ² estándar, χ² sin piso, `sigma_extra`, covarianza no singular, ciclos y muestras por período.  
**Qué no prueba:** que el modelo sea el correcto físicamente; un ajuste con residuos pequeños puede estar sesgado por el recorte, el filtro o una sistemática no modelada.

### C.3. Incertidumbre de los parámetros

**Qué es:** dispersión estimada de `A`, `γ`, `ω`, `φ`, `C` y de las cantidades derivadas.  
**Qué incluye:** covarianza del ajuste, propagación de masas, FPS verificado, escala en las magnitudes que dependen de ella, correlaciones declaradas por `ufloat`.  
**Qué no incluye:** error de modelo, error de posición no capturado por `sx`, error de interpolación, error de filtro, sistemáticas no declaradas, FPS declarado sin sigma, incertidumbre de la masa del resorte cuando se fija en cero.

### C.4. Validez física

**Qué es:** si los resultados son interpretables como un oscilador masa-resorte amortiguado real.  
**Chequeos disponibles:** `γ` positivo/compatible con cero, comparación de `T` por cruces, `x_eq` esperada, comparación con `k` estática, diagnóstico de borde de energías, `RMS/A`, ciclos y muestreo.  
**Qué falta:** validación del modelo de amortiguamiento, linealidad del resorte, masa efectiva real, independencia de la masa, ausencia de fricción seca, calibración trazable, verificación experimental de la escala y de los FPS.  
**No determinado:** el código no emite un veredicto automático de «válido físicamente»; emite estados de calidad y comparaciones diagnósticas.

### C.5. Reproducibilidad entre videos

**Qué es:** consistencia de los resultados al repetir el experimento.  
**Cómo se evalúa:** agregado de videos aceptables, dispersión entre valores nominales, `σ_est`, IC95 t, comparación de estados.  
**Limitaciones:** una sola escala para todos los videos; no se recalibra por video; no hay prueba formal de homogeneidad; la exclusión de videos `Revisar` puede ocultar dispersión; con `N=1` no hay reproducibilidad estimada.

### C.6. Validación experimental independiente

**Qué hay:** comparación con `k` estática si el usuario carga masas y elongaciones; comparación de `T` con la predicción usando `k` estática; referencia externa de escala solo informativa; `x_eq` esperada.  
**Qué no hay:** patrón de longitud trazable, medición independiente de masa, sensor de fuerza, medición independiente de posición, verificación del FPS con instrumento externo dentro del pipeline, validación cruzada con otro método de análisis.  
**Conclusión:** el programa tiene chequeos de consistencia, pero no una validación experimental independiente completa.

---

## Parte D — Tabla solicitada

| Magnitud | Incertidumbre informada | Cómo se calcula | Contribuciones incluidas | Contribuciones ausentes |
|---|---|---|---|---|
| Masa colgante `m` | `sigma_masa` (CLI default `0.001 kg`; UI g) | Entrada del usuario; `ufloat(m, sigma_m)` | Resolución/estimación declarada; se propaga a `m_ef`, `k`, `k_sin`, `x_eq`, `Ec` y agregado | Calibración de balanza, flotabilidad, masa de soportes, correlación con `m_r`; el default no es una medición |
| Masa del resorte `m_r` | `sigma_masa_resorte` (CLI default `0.0001 kg`; UI g) | Entrada; `ufloat(m_r, sigma_mr)`; opción «desconocido» fija `0/0` | Incertidumbre declarada; `(1/3)sigma_mr` en `m_ef`; sistemática común en `k` | Incertidumbre del modelo `1/3`, masa de soportes, no linealidad del resorte; «desconocido» no cuantifica ignorancia |
| Masa efectiva `m_ef` | `sigma_ef` derivada | `m_ef=m+m_r/3`; `sigma_ef=sqrt(sigma_m²+(sigma_mr/3)²)` | Masas y sus sigmas, independencia supuesta | Covarianza `m`-`m_r`, error del coeficiente `1/3`, efectos dinámicos |
| Longitud de regla `L` | `sigma_L` o `sigma_etiqueta1/2` | `L=abs(l2-l1)f`; `sigma_L` ingresada o `f·sqrt(s1²+s2²)` | Lectura de etiquetas, resolución de regla, independencia supuesta | Calibración de la regla, paralaje, perspectiva, alineación, dilatación |
| Puntos de calibración | `sigma_clic` (default `1.0 px`) | `d=||p2-p1||`; `sigma_d=sqrt(2)sigma_clic` | Marcado de cada extremo, independencia supuesta | Selección del punto exacto, zoom, distorsión local, repetibilidad del operador |
| Escala `s` | `sigma_s` o `sigma_s/s` | `s=d/L`; `sigma_s/s=sqrt((sigma_d/d)²+(sigma_L/L)²)` | Clics, longitud, regla; sistemática común post-ajuste | Distorsión de lente, perspectiva, rotación, escala no isótropa, zoom |
| Posición detectada `x_i` | `sx_i`/`sy_i` por cuadro | MOG2: `SIGMA_PX=0.29`; flujo: mediana robusta de rasgos / `√n` con piso `0.29`; luego `/s` | Ruido de flujo/plantilla/píxel; se usa como peso `1/sx` | Sesgo de centroide, correlación temporal, error de interpolación, error de asociación, calibración real del piso |
| Tiempo / FPS | `fps_sigma` si LED o FPS verificado; `0.0` si declarado | `t=i/fps`; `t_uso=t·fps_decl/fps_uso`; LED: dispersión de períodos + cuantización | FPS verificado/LED, corrección `corr_fps` en `ω` y `γ` | FPS declarado no verificado, jitter, dropped frames, VFR, rolling shutter, error de `f_LED` |
| Velocidad `v` | No hay arreglo de incertidumbre en el pipeline | `gradient(x,t)`; `SG` posterior | Solo a través de `corr_fps`, `corr_escala` y parámetros del ajuste | `sigma_v` formal de `incerteza_cruda`, correlación del filtro, error de borde, interpolación |
| Aceleración `a` | No hay arreglo de incertidumbre en el pipeline | `gradient(v,t)`; `SG` posterior | Solo a través de `corr_fps` (y `corr_escala` en comparaciones) | `sigma_a` formal, correlación del filtro, error de borde, aliasing |
| `A`, `φ`, `C` | Covarianza del ajuste; `A`,`C` con `corr_escala` en salida | `lmfit` + `correlated_values`; `p_datos[A,C]=p[A,C]·corr_escala` | Covarianza, `sx_eff`, `sigma_extra`, escala para `A`,`C`; no FPS para `A/C` | Error de modelo, error de posición, escala en la covarianza del ajuste, filtro |
| `ω` | Covarianza del ajuste y `corr_fps` | Parámetro de `lmfit`; luego `ω·corr_fps` | Ajuste, `sigma_extra`, FPS verificado | FPS declarado, error de modelo, no linealidad, ventana |
| `γ` | Covarianza del ajuste y `corr_fps` | Parámetro de `lmfit` con `γ>=0`; luego `γ·corr_fps` | Ajuste, `sigma_extra`, FPS verificado | Modelo de amortiguamiento, asimetría cerca de cero, límite inferior, error de filtro |
| `T` | Propagada desde `ω` | `T=2π/ω` | Covarianza de `ω`; `corr_fps`; chequeo por cruces | Escala (no influye), error de modelo, incertidumbre de `T_cruces` combinada |
| `k` dinámica | `ufloat` de `m_ef(ω²+γ²)` | `k_con_mef=m_ef(ω²+γ²)`; `k_sin=m(ω²+γ²)` | Masas, covarianza de `ω`,`γ`, `corr_fps` | Escala, modelo de masa efectiva, no linealidad, rigidez del soporte |
| `k` estática | `sigma_k` de la regresión | `np.polyfit(F=mg vs e)`; `sigma_g`; `sigma_elongacion` opcional | Covarianza de la recta, `sigma_g`, sigmas de elongación si se dan | Incertidumbre de masas estáticas, correlación entre puntos, calibración de `g`, modelo de resorte |
| `Ec`, `Ep`, `Et` | Arreglos `ufloat` | `Ec=½m_ef v²`; `Ep=½k(x-C)²`; `Et=Ec+Ep`; con `corr_escala`/`corr_v` | Masa, `k`, `C`, `corr_fps`, `corr_escala`, correlaciones de `ufloat` | `sigma_x`/`sigma_v` punto a punto, interpolación, filtro, borde, disipación no modelada |
| `x_eq` | Propagada desde `m`, `k`, `g` | `x_eq=m·g/k`; `g=9.81±0.01` | Masa, `k`, `g` fijo | Consistencia `m` vs `m_ef`, modelo estático, rigidez del soporte |
| Agregado | `sigma_est`, `sigma_sis`, `sigma_tot`, IC95 t | Dispersión/`√N`; componentes comunes; `sqrt(est²+sis²)`; t si `2<=N<10` | Repeticiones aceptables, componentes comunes etiquetadas, dispersión | Incertidumbres individuales para `N>=2`, outliers, homogeneidad, sistemáticas no etiquetadas, escala común |

---

## Cierre de la etapa

### Incertidumbres efectivamente implementadas

1. Masa colgante y masa del resorte, con `m_ef=m+m_r/3` y propagación en cuadratura (`main.py:95-116`, `main.py:550-569`).
2. Longitud de regla y clics, con `sigma_d=√2·sigma_clic` y `sigma_s/s=sqrt((sigma_d/d)²+(sigma_L/L)²)` (`calibracion.py:341-363`).
3. Escala espacial como sistemática común post-ajuste en `A`, `C`, posiciones, velocidad y energías; no en `T`, `ω`, `γ`, `k` (`main.py:40-92`, `main.py:732-746`).
4. Posición por cuadro como `sx`/`sy`, usada en los pesos del ajuste y en `sigma_tracking_px` (`tracking.py:168-183`, `ajuste.py:42-54`, `main.py:877`).
5. FPS verificado/LED, con `corr_fps` aplicado a `ω` y `γ`; FPS declarado sin sigma numérica (`main.py:628-641`, `main.py:722-730`, `calibracion.py:455-482`).
6. Covarianza del ajuste y correlaciones entre parámetros (`ajuste.py:69-74`).
7. `sigma_extra` por MAD y `sx_eff` para el refit robusto (`ajuste.py:43-57`).
8. Incertidumbre de `k` estática por covarianza de la recta, `sigma_g` y `sigma_elongacion` opcional (`ajuste.py:91-109`).
9. Propagación a energías y máximos mediante `ufloat` (`ajuste.py:150-170`, `ajuste.py:173-217`).
10. Agregado con componentes estadística/sistemática e IC95 t (`main.py:948-985`, `calidad.py:178-193`).

### Incertidumbres o contribuciones no confirmables con el código actual

- La incertidumbre del **FPS declarado** no existe numéricamente; `0.0` significa no cuantificada, no error nulo.
- La incertidumbre de la **posición real** no está validada experimentalmente; `SIGMA_PX=0.29` es un piso fijo y el flujo produce una estimación robusta interna, no una calibración trazable.
- La incertidumbre de **velocidad y aceleración** no se propaga punto a punto en el pipeline; `incerteza_cruda` existe pero no se usa fuera del `__main__` de `señal.py`.
- La incertidumbre del **modelo** (resorte no lineal, fricción seca, amortiguamiento no viscoso, masa efectiva real) no se cuantifica.
- La incertidumbre de la **escala** no entra en la covarianza del ajuste de `A`/`C`; se aplica después como factor común.
- La incertidumbre de las **masas estáticas** no entra en `k_estatico`; solo la pendiente y, opcionalmente, las elongaciones y `g`.
- La incertidumbre de `x_eq` usa `g=9.81±0.01` fijo y `m` en lugar de `m_ef` en la llamada; es una decisión de modelo, no una propagación experimental completa.
- La **reproducibilidad** entre videos se estima con dispersión/`√N` para `N>=2`, pero no hay prueba formal de homogeneidad ni detección de outliers.
- La **validez física** no se decide automáticamente; solo se informan estados de calidad y chequeos de consistencia.
- No se pudo confirmar experimentalmente nada de lo anterior porque esta etapa fue solo de inspección: no se ejecutaron videos, no se reprocesaron datos y no se corrieron pruebas.

### Inspeccionado / no inspeccionado

**Inspeccionado en esta etapa:** `main.py` (propagación de masa, escala, FPS, ajuste, calidad, agregado, JSON e informe), `app.py` (masas, etiquetas/calibración, clics, FPS, confirmaciones, ejecución), `tracking.py` (resumen, σ, saltos, candidatos, redetecciones), `calibracion.py` (longitud, clics, escala, validación, LED, `a_metros`), `señal.py` (relleno, filtro, derivadas, `incerteza_cruda`, comparación crudo-filtrado), `ajuste.py` (modelo, ajuste, covarianza, `k` estática, energías, máximos) y `calidad.py` (masas, cruces, criterios, IC95, `x_eq`).

**No inspeccionado a fondo:** pruebas automatizadas, notebooks, videos, salidas experimentales y documentación externa distinta de los informes de auditoría previos. No se abrió ni modificó el ZIP del proyecto.

### Cumplimiento de restricciones

- No se modificó código, configuración, tests ni archivos experimentales.
- No se ejecutaron videos ni se reprocesaron datos.
- No se modificaron parámetros físicos ni el ZIP.
- No se instalaron dependencias.
- No se hizo commit ni push.
- El único archivo nuevo de esta etapa es este informe.
