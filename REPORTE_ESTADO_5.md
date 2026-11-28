# REPORTE_ESTADO_5 — Auditoría de estado (Grupo 4, Línea III, Resorte)

> **Documento histórico.** Los valores de escala y los comandos de calibración de este informe corresponden al estado auditado en su fecha; no deben ejecutarse como configuración vigente. La escala la ingresa el experimentador. Estado actual: [INFORME_ESTADO_2026-11-28.md](INFORME_ESTADO_2026-11-28.md).

- **Fecha:** 2026-11-26
- **Repo:** `C:\Users\crowl\agente-resorte-grupo4` (rama `main`, up to date with `origin/main`)
- **Alcance:** auditoría solicitada (tareas 0-10). No se modificó código ni datos experimentales; no se hicieron commits/push. Experimentos nuevos solo en `agente-resorte/salidas/verificacion/estado5/` (ignorada por `salidas/` en `.gitignore`).

## 1) Estado de git / workspace

- `git status -sb`: limpio antes de escribir este reporte (solo aparece este archivo tras guardarlo). Verificación final al pie.
- Últimos commits: `af3a397 2026-11-15 add: Informe del estado actual`; `03463ed 2026-11-15 fix: calidad.py; main.py (nuevos flags); Nuevos tests y artefactos de verificación`; `90f7f71 2026-11-14 fix: Tracking y validación de análisis`; `5354f67 2026-11-14 WIP`; `7251ffa 2026-11-13 Estado actual`.
- `git diff --name-status 5354f67..HEAD`: A `INFORME_ESTADO_2026-11-15.md`, M `README.md`, M `agente-resorte/app.py`, A `agente-resorte/calidad.py`, M `agente-resorte/main.py`, A `agente-resorte/tests/test_calidad.py`, M `agente-resorte/tracking.py`.
- Archivos no trackeados fuera de ignorados: ninguno (`git ls-files --others --exclude-standard` vacío). `agente-resorte/salidas/verificacion/estado5/` queda ignorado por `salidas/`.

## 2) Inventario y cambios desde 14/11

| Ruta | Rol | Estado actual | Cambio desde 14/11 (`5354f67`) |
|---|---|---|---|
| `agente-resorte/main.py` | CLI/orquestación análisis | flags masas g/kg, `--px-por-m`+sigma, `--desde`, `--punto/--puntos/--trayectoria`, `--residuo-max-pct`, metadatos/JSON v2, calidad, IC95 N<10 | Modificado |
| `agente-resorte/app.py` | UI Streamlit | masas en g, instante clic por video, tracking/metadata, advertencias | Modificado |
| `agente-resorte/tracking.py` | Tracking punto/flujo óptico+plantilla | `desde_s`, metadatos JSON junto a CSV, resúmenes | Modificado |
| `agente-resorte/calidad.py` | Validaciones/calidad/estadística | **nuevo**: conversión masas, avisos, `x_eq`, cruces por cero, IC95 t, criterios calidad, energía analítica | Añadido |
| `agente-resorte/tests/test_calidad.py` | Tests calidad | **nuevo**, 23 tests de conversión/avisos/x_eq/cruces/energía/criterios/IC95 | Añadido |
| `agente-resorte/señal.py` | Filtrado/derivada/inicio | sin cambios funcionales en diff | Sin cambio |
| `agente-resorte/ajuste.py` | Ajuste MAS amortiguado | sin cambios en diff | Sin cambio |
| `agente-resorte/calibracion.py` | Escala px/m, fps LED | sin cambios en diff | Sin cambio |
| `agente-resorte/dcl.py` | DCL | **no existe** | N/A |
| `agente-resorte/assets/` | Activos UI | **no existe** | N/A |
| `agente-resorte/salidas/verificacion/masas_varias/` | Verificación pendiente | **no existe** | N/A |
| `agente-resorte/datos/` | Videos locales | contiene `Video Project 3.mp4`, `Video1_R1_P2.mp4`, `Video1_R1_P3.mp4`, `Video2/3/4_R1_P1.MOV` | Datos locales (ignorados por git) |
| `C:\Users\crowl\Downloads\resorte\` | Copia externa videos R1_P1 | contiene Video2/3/4_R1_P1.MOV (55.7/86.9/156.0 MB) | Externo al repo |

## 3) Ejecución/verificación técnica

| Comando | Resultado | Evidencia |
|---|---|---|
| `py -3 -m py_compile agente-resorte\main.py ... diag_tracking.py` | OK | salida vacía / exit 0 |
| `py -3 -m unittest discover -s agente-resorte\tests -v` | **82 tests, OK (2.502 s)** | tail incluye `test_calidad`/`test_agente`/chatbot; `Ran 82 tests ... OK` |
| `main.py --help` | OK | confirma flags `--masa-g`, `--masa-resorte-g`, `--px-por-m`, `--sigma-px-por-m`, `--desde`, `--t-punto`, `--trayectoria`, `--punto`, `--puntos`, `--residuo-max-pct`, `--sin-recorte` |

## 4) Reanálisis / regresiones (estado5)

Todas las salidas nuevas en `agente-resorte/salidas/verificacion/estado5/`.

| Corrida | Tipo | Comando/resumen | Resultado | Clasificación |
|---|---:|---|---|---|
| Reales G8 Video2/3/4 R1_P1 | Real, reanálisis `--trayectoria` | `main.py --trayectoria .../reales/Video{2,3,4}_R1_P1_px.csv --masa-g 64.55 --masa-resorte-g 9.73 --sigma-masa 0.000014 --sigma-masa-resorte 0.00001 --px-por-m <px/m> --sigma-px-por-m <px/m> --salidas salidas/verificacion/estado5/reales_g8` | 3/3 aceptables. T: 0.642883±?, 0.642034, 0.641280 s; k_mef: 6.47565, 6.49280, 6.50806 N/m. Agregado: T=0.642066±0.000463 s (stat), IC95 t semiancho 0.001992 s; k=6.49217±0.009462 N/m; x_eq=9.754±0.010 cm. | **Real, reanálisis desde CSV existente** |
| Sintético G8 (k=6.49) | Sintético | Generado con `generador_sintetico.py` (k=6.49, m=0.06779333, γ=0.01, A=0.06, 60 fps, 30 s, 2000 px/m, ruido 0, blur 1, vertical, seed 1), T verdad 0.6422 s; analizado con punto (320,360), masas G8, `--sin-recorte` | Aceptable. T=0.64217179±0.00000112 s; k_mef=6.49000±0.00138 N/m; x_eq=9.757±0.010 cm. | **Sintético, corrida nueva estado5** |
| Sintético clásico k=12 | Sintético | `generador_sintetico.py` default (k=12, m=0.2, γ=0.15, A=0.05, 30 fps, 8 s, 2000 px/m, ruido 4, blur 5, seed 1), T verdad 0.8113 s; punto (420,240), m=0.2 kg, m_resorte=0 | Aceptable. T=0.81130691±0.00003588 s; k_mef=12.00013±0.06001 N/m; x_eq=16.350±0.017 cm. Advertencia esperada: sigma masa resorte 0. | **Sintético, corrida nueva estado5** |
| Sintético G8 10x masas | Sintético | Mismo video G8, masas 645.5 g / 97.3 g, punto (320,360) | Aceptable por criterios calidad; T igual (0.64217179±0.00000112 s) porque depende de trayectoria; k_mef escala a 64.90001±0.01378 N/m; x_eq=9.757±0.010 cm; **sin aviso de extensión** (no escala con m/k cuando ambas escalan igual). | **Sintético, evidencia de regla de masas incompleta** |

**Nota de ejecución:** dos intentos iniciales con punto equivocado/aliasing (320,240 en G8; 320,240 en clásico) dieron “muy pocos cuadros por período”/pérdidas; se corrigió el punto y se registran en `estado5/sint_g8`, `sint_g8_10x`, `sint_clasico` como corridas fallidas/no concluyentes. Las corridas válidas son `*_fix`.

## 5) Tabla de requisitos

| Ítem / requisito | Estado | Evidencia (archivo:línea/artefacto) | Qué falta / nota |
|---|---|---|---|
| Masas en gramos | **IMPLEMENTADO** | `main.py:1180` (`--masa-g`), `main.py:1182` (`--masa-resorte-g`), `calidad.py:15` `convertir_masa_a_kg`, `app.py:496` “Masa colgante (g)”, tests `tests/test_calidad.py:25-33` | CLI también conserva kg; unidad aceptada g/kg. |
| Avisos masa sospechosa | **IMPLEMENTADO (aviso, no bloqueo)** | `calidad.py:27` `advertencias_masas` (>1 kg, <5 g, resorte>masa, sigma 0), `main.py:40` usa avisos; tests `test_calidad.py:38-56`; corridas sintéticas muestran advertencias | No aborta análisis; regla física plausible parcial. |
| Extensión estática `x_eq=m*g/k` | **IMPLEMENTADO (calculada/avisada)** | `calidad.py:63` `extension_estatica`, `calidad.py:68` `aviso_extension_estatica` [0.5,50] cm; `main.py:397-399,710,785,836`; `app.py:832`; tests `test_calidad.py:59-67` | Es **esperada**, no medida; 10x masas G8 no dispara aviso porque x_eq queda ~9.76 cm. |
| Metadatos en `resultados.json` | **IMPLEMENTADO** | `main.py:24-27` imports calidad, `main.py:503-521` guarda metadatos tracking, `main.py` v2 incluye `version_formato`, comando, commit, python/plataforma, versiones, escala origen/sigma, masas, fps por video; ejemplo `salidas/verificacion/estado5/reales_g8/resultados.json` | Commit git en estado5 quedó `af3a397` (HEAD al ejecutar) — correcto para esa ejecución. |
| T por cruces por cero | **IMPLEMENTADO** | `calidad.py:79` `periodo_por_cruces`; `main.py:485,718` incluye en resultados; test `test_calidad.py:70-83` | Comparación ΔT/T disponible en resultados; útil como chequeo independiente. |
| Nuevo criterio “Aceptable” sin χ² | **IMPLEMENTADO** | `calidad.py:140` `criterios_calidad` (perdidos≤5%, ciclos≥5, muestras/T≥10, RMS/A≤umbral configurable, default 8%); `main.py:212,553,693,733,893`; tests `test_calidad.py:103-122` | χ² sigue reportado pero no decide aceptación. |
| IC95% para N<10 | **IMPLEMENTADO** | `calidad.py:178` `ic95_media_t` (t Student, 2≤N<10); `main.py:613`; test `test_calidad.py:125-135`; reales_g8 agregado N=3 incluye `ic95_media` | Para N>=10 devuelve None por diseño. |
| Corrección Et en bordes | **IMPLEMENTADO (diagnóstico/exclusión)** | `calidad.py:130` `energia_analitica`; `main.py:414` usa energía analítica y bordes Savitzky-Golay excluidos en diagnóstico (ver `estado5/reales_g8/resultados.json` `energia_borde`/nota) | Es corrección de interpretación de borde, no cambia física medida. |
| Tests | **IMPLEMENTADO** | `agente-resorte/tests/test_calidad.py`, `test_agente.py`, + suite chatbot; `unittest discover`: 82 OK | Cobertura no medida; no pytest configurado. |
| `dcl.py` | **NO IMPLEMENTADO** | ausencia: `agente-resorte/dcl.py` no existe | Falta módulo DCL solicitado previamente. |
| Analizar videos otras masas | **NO VERIFICADO / NO HECHO** | no hay `salidas/verificacion/masas_varias/`; datos solo R1_P1/P2/P3 | Requiere videos reales con otras masas. |
| T² contra masa | **NO IMPLEMENTADO** | no se encontró código/artefacto dedicado | Se puede derivar de resultados existentes, pero no hay script/informe específico. |
| k estático / x_eq medida | **NO HECHO (físico)** | `ajuste.py` tiene `k_estatico` (histórico), pero no hay datos/medición en repo | Pendiente experimento físico. |
| LED fps / ancho recipiente px / escala confirmada | **NO HECHO (físico)** | `calibracion.py` tiene `fps_real_con_led`; escala usada 2262±20 px/m es argumento | Pendiente confirmación independiente. |
| Más repeticiones / resultados Grupo 8 | **NO HECHO (físico/datos)** | solo 3 videos R1_P1 | Pendiente adquisición. |

## 6) Baseline 15/11 vs evidencia actual

| Afirmación baseline 15/11 | Estado | Evidencia |
|---|---|---|
| Masas G8 64.55 g y resorte 9.73 g | **Consistente en datos usados** | `resultado_masas_g8/resultados.json`, `estado5/reales_g8/resultados.json`; no hay hoja de medición física en repo. |
| k ≈ 6.49 N/m, T no cambia por convención de masa | **Consistente (sintético/real)** | estado5 sint_g8_fix: k=6.49000±0.00138 N/m, T=0.64217179 s; reales_g8: k=6.49217±0.00946 N/m, T=0.642066±0.000463 s. |
| Video2/3/4 R1_P1 desde 37 s dan T ~0.64288/0.64203/0.64128 s, k ~6.4757/6.4928/6.5081 N/m | **Confirmado por reanálisis** | `estado5/reales_g8/resultados.json` reproduce los mismos valores; puntos/inicios en tracking JSON. |
| Agregado T 0.64207±0.00046 s, k 6.492±0.009 N/m | **Confirmado** | `estado5/reales_g8/resultados.json` `resultado_agregado`. |
| Escala conflictiva | **Sigue conflictiva** | G8 usa 2262±20 px/m (argumento); corridas antiguas 6397±12 px/m y 2000 px/m supuestos (`resultado_3videos`, históricos). No hay calibración independiente cerrada. |
| χ²≈1 no independiente | **Se mantiene criterio nuevo** | `criterios_calidad` no usa χ²; χ² sigue reportado. |
| MOG2 falla en videos reales | **No reprobado aquí** | No se ejecutó MOG2 en esta auditoría; baseline previo lo reporta. |
| `--punto/--puntos/--desde` funciona | **Parcialmente confirmado** | `--punto` y reanálisis `--trayectoria` usados OK; `--desde` visible en tracking JSON Video4 (37.001 s) y CLI help. No se hizo prueba interactiva UI. |
| Sensibilidad clic Video2 12/12, Video3 9/12 | **No reprobado** | Requiere prueba manual/visual; no ejecutada. |

## 7) Hallazgos / discrepancias relevantes

1. **Regla de masas/x_eq incompleta para escalado proporcional**: en `estado5/sint_g8_10x_fix`, masas ×10 dan T igual y k×10, pero `x_eq` queda ~9.76 cm (m/k constante) y no hay aviso; el caso pasa como “Aceptable”. Evidencia: `estado5/sint_g8_10x_fix/resultados.json`. Esto contradice la expectativa de detectar “masas 10x”.
2. **Incertidumbres subestimadas por escala/fps supuestos**: escala 2262±20 px/m y fps declarado sin verificación LED; resultados se reportan con σ estadística/sistemática de modelo, pero dependen de supuestos externos.
3. **Calidad de tracking sensible al punto inicial**: corridas estado5 con punto mal ubicado/aliasing produjeron trayectorias inválidas; el pipeline puede dar “OK” de tracking con señal física equivocada si no se revisa. Las corridas válidas usan puntos sobre la masa.
4. **N<10**: agregado real tiene N=3; IC95 t se reporta, pero sigue siendo evidencia estadística limitada.
5. **No existe `dcl.py` ni verificación `masas_varias`**.

## 8) No verificado / preguntas para Brian

- Confirmar medición física de masas G8 (64.55 g, 9.73 g) con hoja/foto/registro.
- Confirmar escala px/m con regla/ancho recipiente y su σ; validar la escala declarada por el experimentador, sin reutilizar valores históricos como constantes.
- Medir fps real con LED o referencia temporal.
- Obtener k estático y x_eq medida para misma configuración.
- Conseguir videos/repeticiones con otras masas para “T² contra masa”.
- Definir regla esperada para masas escaladas ×10 cuando `m/k` no cambia: ¿debe bloquearse por magnitud absoluta de masa/resorte, por rango de k, o por ambos?
- ¿Se desea implementar `dcl.py` y comparación T² vs masa en este repo?

## 9) Verificación final

- Comandos ejecutados: `py_compile` OK; `unittest discover` **82 OK**; reanálisis reales G8 OK; sintéticos G8/clásico/10x válidos en `*_fix`.
- `git status -sb` tras escribir reporte: solo `?? REPORTE_ESTADO_5.md` (este archivo). `estado5/` no aparece por estar bajo `salidas/` ignorado.
- Archivos modificados por esta auditoría: **solo** `REPORTE_ESTADO_5.md` (reescrito). No se modificó código ni datos. No se hicieron commits ni push.
- Fuentes principales: `INFORME_ESTADO_2026-11-15.md`, `main.py`, `calidad.py`, `app.py`, `tracking.py`, `ajuste.py`, `señal.py`, `calibracion.py`, `tests/test_calidad.py`, `README.md`, `agente-resorte/salidas/resultado_masas_g8/resultados.json`, `agente-resorte/salidas/verificacion/mejoras/reales/*`, `agente-resorte/salidas/verificacion/estado5/*`.
