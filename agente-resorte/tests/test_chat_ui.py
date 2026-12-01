import logging
import sqlite3
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

logging.getLogger("streamlit").setLevel(logging.ERROR)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402


class IdentidadInterfazTests(unittest.TestCase):
    def test_paletas_claro_y_oscuro(self):
        claro = app._variables_tema_interfaz("claro")
        oscuro = app._variables_tema_interfaz("oscuro")
        self.assertIn("--app-bg: #f6f7f9 !important;", claro)
        self.assertIn("--background-color: #f6f7f9 !important;", claro)
        self.assertIn("--app-bg: #000000 !important;", oscuro)
        self.assertIn("--background-color: #000000 !important;", oscuro)
        self.assertIn("--text-color: #f2f2f2 !important;", oscuro)
        self.assertIn("--primary-color: #4fd1c5 !important;", oscuro)

    def test_estilos_tema_alcancen_body(self):
        estilos = app._estilos_tema_interfaz("claro")
        self.assertIn(":root, body, .stApp", estilos)
        self.assertIn("--text-color: #14171c !important;", estilos)

    def test_selector_tema_tiene_marca_y_botones(self):
        codigo = Path(app.__file__).read_text(encoding="utf-8")
        self.assertIn("marca-laboratorio", codigo)
        self.assertIn('"Claro"', codigo)
        self.assertIn('"Oscuro"', codigo)
        self.assertNotIn('gap="tiny"', codigo)
        self.assertNotIn('st.rerun(scope="fragment")', codigo)

    def test_contraste_controles_analizador(self):
        codigo = Path(app.__file__).read_text(encoding="utf-8")
        self.assertIn('data-testid="stSegmentedControl"', codigo)
        self.assertIn("input::placeholder", codigo)
        self.assertIn('"app-muted": "#46505c"', codigo)

    def test_cambio_de_tema_no_rompe_el_fragment(self):
        from streamlit.testing.v1 import AppTest

        aplicacion = AppTest.from_file(
            str(Path(app.__file__)), default_timeout=60
        ).run()
        self.assertEqual(len(aplicacion.exception), 0)
        aplicacion.button(key="tema_oscuro_chat").click().run()
        self.assertEqual(len(aplicacion.exception), 0)
        aplicacion.button(key="tema_claro_chat").click().run()
        self.assertEqual(len(aplicacion.exception), 0)

    def test_bienvenida_sin_emojis(self):
        self.assertNotIn("➕", app.BIENVENIDA_CHAT)
        self.assertIn("bibliografía", app.BIENVENIDA_CHAT)


ANALISIS = {
    "resultados": {
        "videos": [
            {
                "video": "Video2_R1_P1",
                "estado": "Aceptable",
                "resultados": {
                    "periodo": {"valor": 0.642, "incerteza": 0.0004, "unidad": "s"},
                    "frecuencia_angular": {"valor": 9.78, "incerteza": 0.01, "unidad": "rad/s"},
                    "constante_elastica_con_masa_efectiva": {
                        "valor": 6.49, "incerteza": 0.01, "unidad": "N/m"
                    },
                    "energia": {
                        "Et media (J)": {"valor": 0.01, "incerteza": 0.001, "unidad": "J"}
                    },
                },
                "seguimiento": {"cuadros_detectados": 1237, "cuadros_totales": 1237},
                "alertas": ["sin alertas"],
            }
        ]
    }
}


ANALISIS_COMPLETO = {
    "resultados": {
        "escala": {
            "valor": 2156.56,
            "sigma": 4.27659,
            "unidad": "px/m",
            "origen": "regla",
        },
        "masas": {
            "colgante_kg": 0.10614,
            "sigma_colgante_kg": 1e-05,
            "colgante_g": 106.14,
            "sigma_colgante_g": 0.01,
            "resorte_kg": 0.00506,
            "sigma_resorte_kg": 1e-05,
            "resorte_g": 5.06,
            "sigma_resorte_g": 0.01,
        },
        "masa_efectiva": {
            "colgante_kg": 0.10614,
            "sigma_colgante_kg": 1e-05,
            "resorte_kg": 0.00506,
            "sigma_resorte_kg": 1e-05,
            "total_kg": 0.10782666666666667,
            "total_g": 107.82666666666667,
            "sigma_total_kg": 1.0540925533894598e-05,
            "sigma_total_g": 0.010540925533894598,
        },
        "fps": {
            "declarado": 120.0,
            "usado": 120.0,
            "sigma": 0.0,
            "origen": "declarado por el video",
            "estado": "declarado_no_verificado",
            "referencia_temporal": None,
        },
        "resultado_agregado": {
            "cantidad_repeticiones": 2,
            "repeticiones_excluidas": 0,
            "magnitudes": {
                "periodo": {
                    "valor": 0.8147798936,
                    "incerteza_estadistica": 1e-05,
                    "incerteza_sistematica": 2e-05,
                    "incerteza_total": 2.23607e-05,
                    "unidad": "s",
                },
                "constante_elastica_con_masa_efectiva": {
                    "valor": 6.41218,
                    "incerteza_estadistica": 0.001,
                    "incerteza_sistematica": 0.0004,
                    "incerteza_total": 0.001077,
                    "unidad": "N/m",
                },
            },
        },
        "videos": [
            {
                "video": "Video2_R1_P1",
                "estado": "aceptable",
                "resultados": {
                    "periodo": {
                        "valor": 0.8147798936,
                        "incerteza": 7.96e-05,
                        "unidad": "s",
                    },
                    "periodo_por_cruces": {
                        "T_s": 0.8144302479,
                        "sigma_T_s": 0.0017,
                        "N_ciclos": 8,
                        "delta_T_s": -0.00035,
                        "metodo": "cruces ascendentes interpolados",
                    },
                    "frecuencia_angular": {
                        "valor": 7.71151,
                        "incerteza": 0.00076,
                        "unidad": "rad/s",
                    },
                    "amortiguamiento": {
                        "valor": 0.0051535618,
                        "incerteza": 0.0006225988,
                        "unidad": "1/s",
                    },
                    "constante_elastica_con_masa_efectiva": {
                        "valor": 6.41218,
                        "incerteza": 0.0014,
                        "unidad": "N/m",
                    },
                    "constante_elastica_sin_masa_efectiva": {
                        "valor": 6.31188,
                        "incerteza": 0.00137,
                        "unidad": "N/m",
                    },
                    "amplitud": {"valor": 0.045, "incerteza": 0.001, "unidad": "m"},
                    "posicion_de_equilibrio": {
                        "valor": 0.3,
                        "incerteza": 0.001,
                        "unidad": "m",
                    },
                    "fase_inicial": {
                        "valor": 0.1,
                        "incerteza": 0.01,
                        "unidad": "rad",
                    },
                    "maximos": {
                        "x_max (m)": {
                            "valor": 0.045,
                            "incerteza": 0.001,
                            "unidad": "m",
                        },
                        "posición en x_max (m)": {
                            "valor": -0.045,
                            "incerteza": 0.001,
                            "unidad": "m",
                        },
                        "t en x_max (s)": {
                            "valor": 0.3,
                            "incerteza": 0.002,
                            "unidad": "s",
                        },
                        "v_max (m/s)": {
                            "valor": 0.35,
                            "incerteza": 0.002,
                            "unidad": "m/s",
                        },
                        "posición en v_max (m)": {
                            "valor": 0.0,
                            "incerteza": 0.001,
                            "unidad": "m",
                        },
                        "t en v_max (s)": {
                            "valor": 0.1,
                            "incerteza": 0.002,
                            "unidad": "s",
                        },
                        "a_max (m/s²)": {
                            "valor": 1.2,
                            "incerteza": 0.004,
                            "unidad": "m/s²",
                        },
                        "posición en a_max (m)": {
                            "valor": -0.045,
                            "incerteza": 0.001,
                            "unidad": "m",
                        },
                        "t en a_max (s)": {
                            "valor": 0.3,
                            "incerteza": 0.002,
                            "unidad": "s",
                        },
                    },
                    "chi_cuadrado_reducido": {"valor": 1.2, "unidad": ""},
                    "chi_cuadrado_sin_piso_de_ruido": {"valor": 1.5, "unidad": ""},
                    "rms_residuo": {"valor": 0.0004, "unidad": "m"},
                    "energia": {
                        "Et media (J)": {
                            "valor": 0.01,
                            "incerteza": 0.001,
                            "unidad": "J",
                        },
                        "ΔEt (J)": {
                            "valor": -0.002,
                            "incerteza": 0.0002,
                            "unidad": "J",
                        },
                    },
                },
                "seguimiento": {
                    "cuadros_totales": 920,
                    "cuadros_detectados": 920,
                    "cuadros_perdidos": 0,
                    "porcentaje_perdido": 0.0,
                    "porcentaje_perdido_analisis": 0.0,
                    "tramo": {
                        "inicio_s": 0.5,
                        "fin_s": 8.2,
                        "origen": "automático",
                    },
                },
                "fps": {
                    "declarados": 120.0,
                    "usados": 120.0,
                    "incerteza": 0.0,
                    "origen": "declarado por el video",
                },
                "ajuste": {
                    "ciclos_observados": 9.4,
                    "cuadros_por_periodo": 97.77,
                    "rms_residuo_px": 0.86,
                    "rms_residuo_pct_amplitud": 0.9,
                },
                "criterios_calidad": {
                    "aceptable": True,
                    "motivos": [],
                    "perdidos_analisis": 0.0,
                    "ciclos": 9.4,
                    "muestras_T": 97.77,
                    "rms_residuo": 0.0004,
                    "amplitud": 0.045,
                    "residuo_pct_amplitud": 0.9,
                    "residuo_max_pct": 8.0,
                },
                "alertas": [],
            }
        ],
    }
}


class ClasificacionChatTests(unittest.TestCase):
    def test_distingue_pregunta_bibliografica(self):
        self.assertTrue(app._es_pregunta_bibliografica("¿Qué es el período?"))
        self.assertFalse(app._es_pregunta_bibliografica("hola"))

    def test_no_confunde_definicion_con_resultado(self):
        self.assertFalse(app._es_consulta_resultado_chat("¿Qué es el período?"))
        self.assertTrue(app._es_consulta_resultado_chat("¿Cuál fue el período de mi análisis?"))

    def test_reconoce_consultas_de_metadatos_y_convenciones(self):
        for pregunta in (
            "¿Cuál fue la masa efectiva?",
            "¿Cuáles fueron las masas?",
            "¿Cuántos cuadros se perdieron?",
            "¿Qué FPS se utilizó?",
            "¿Qué escala se usó?",
            "¿Qué incertidumbre tuvo k?",
            "¿Cuál es la calidad del ajuste?",
            "¿Cuál fue la frecuencia ordinaria?",
            "¿Cuál fue el resultado agregado?",
            "¿Cuántos videos se analizaron?",
            "¿Cuál fue el tramo analizado?",
            "¿Cuál fue el error de k?",
        ):
            with self.subTest(pregunta=pregunta):
                self.assertTrue(app._es_consulta_resultado_chat(pregunta))

    def test_no_envia_conceptos_ni_graficos_a_resultados(self):
        for pregunta in (
            "¿Qué es la masa efectiva?",
            "¿Cómo se calcula la frecuencia ordinaria?",
            "¿Qué relación hay entre masa y período?",
            "¿Cuál es la definición de masa efectiva?",
            "¿Cuál es el error de la fórmula?",
            "¿Mostrame el gráfico de posición?",
        ):
            with self.subTest(pregunta=pregunta):
                self.assertFalse(app._es_consulta_resultado_chat(pregunta))

    def test_reconoce_pedido_de_otra_respuesta(self):
        self.assertTrue(app._es_pedido_de_reformulacion("Tienes otra respuesta?"))
        self.assertTrue(app._es_pedido_de_reformulacion("Explícame de otra forma"))
        self.assertFalse(app._es_pedido_de_reformulacion("¿Qué es el período?"))

    def test_lee_datos_con_incerteza(self):
        self.assertEqual(app._leer_longitud_chat("30 ± 0,1 cm"), (0.3, 0.001, "cm"))
        self.assertEqual(app._leer_medida_chat("64,55 ± 0,014 g"), (64.55, 0.014))
        self.assertEqual(app._leer_medida_chat("0.06455 kg"), (64.55, None))

    def test_saludo_y_fuera_de_alcance(self):
        self.assertIn("física mecánica", app._respuesta_social_chat("Hola"))
        self.assertIsNone(app._respuesta_social_chat("periodo"))
        self.assertIn("física mecánica", app._mensaje_fuera_de_alcance())

    def test_indice_preguntas_numera_y_escapa(self):
        salida = app._indice_preguntas_chat([
            {"role": "assistant", "content": "Hola"},
            {"role": "user", "content": "¿Qué <es> el período?"},
            {"role": "assistant", "content": "Respuesta"},
            {"role": "user", "content": "Tienes otra respuesta?"},
        ])
        self.assertIn('href="#pregunta-chat-1"', salida)
        self.assertIn('aria-label="Ir a la pregunta 1"', salida)
        self.assertIn(">1</a>", salida)
        self.assertIn('href="#pregunta-chat-3"', salida)
        self.assertIn('aria-label="Ir a la pregunta 2"', salida)
        self.assertIn("&lt;es&gt;", salida)


class LongitudesChatTests(unittest.TestCase):
    def test_acepta_unidades_pegadas_y_separadas(self):
        casos = {
            "30cm": (0.3, None, "cm"),
            "30 cm": (0.3, None, "cm"),
            "30mm": (0.03, None, "mm"),
            "30 mm": (0.03, None, "mm"),
            "0,30m": (0.3, None, "m"),
            "0.30 m": (0.3, None, "m"),
            "30±0,1cm": (0.3, 0.001, "cm"),
            "30 cm +/- 0,1": (0.3, 0.001, "cm"),
        }
        for mensaje, esperado in casos.items():
            with self.subTest(mensaje=mensaje):
                self.assertEqual(app._leer_longitud_chat(mensaje), esperado)

    def test_rechaza_unidad_omitida_y_unidades_ambiguas(self):
        for mensaje in ("30", "30 ± 0,1", "0.30", "30 pulgadas", "30 cm ± 0,1 mm"):
            with self.subTest(mensaje=mensaje):
                self.assertIsNone(app._leer_longitud_chat(mensaje))


class GuiaCargaVideoTests(unittest.TestCase):
    def test_separa_requisitos_de_extras_al_recibir_videos(self):
        archivo = SimpleNamespace(name="oscilacion.mp4")

        mensaje = app._mensaje_videos_recibidos_chat([archivo])

        self.assertIn("**Obligatorio para analizar:**", mensaje)
        self.assertIn("marcar dos puntos de la regla", mensaje)
        self.assertIn("masa colgante **o**", mensaje)
        self.assertIn("confirmar los FPS", mensaje)
        self.assertIn("**Extras opcionales:**", mensaje)
        self.assertIn("comprobación estática", mensaje)
        self.assertIn("escala externa para comparar", mensaje)
        self.assertIn("Abrir preparación del video", mensaje)
        self.assertIn("completar la masa colgante", mensaje)


class MasasPreparacionTests(unittest.TestCase):
    def test_lee_masas_y_uncertainties_con_coma_decimal(self):
        resultado = app._validar_masas_preparacion(
            "64,5", "0,1", "9,7", "0,2"
        )

        self.assertEqual(
            resultado,
            {
                "masa_g": 64.5,
                "sigma_masa_g": 0.1,
                "masa_resorte_g": 9.7,
                "sigma_masa_resorte_g": 0.2,
            },
        )

    def test_masa_resorte_desconocida_se_aproxima_a_cero(self):
        resultado = app._validar_masas_preparacion(
            "64.5", "0.1", "", "", masa_resorte_desconocida=True
        )

        self.assertEqual(resultado["masa_resorte_g"], 0.0)
        self.assertEqual(resultado["sigma_masa_resorte_g"], 0.0)

    def test_rechaza_masa_colgante_vacia_o_no_positiva(self):
        for masa in ("", "0", "-2"):
            with self.subTest(masa=masa):
                with self.assertRaises(ValueError):
                    app._validar_masas_preparacion(
                        masa, "0.1", "9.7", "0.2"
                    )


class FirmasChatTests(unittest.TestCase):
    def setUp(self):
        self.video = SimpleNamespace(
            file_id="R2P3", name="R2 P3 - 10 oscil.mp4", size=100, type="video/mp4"
        )
        self.estado = {
            "videos_experimento": [self.video],
            "puntos_regla_R2P3": [{"x": 100, "y": 200}, {"x": 900, "y": 200}],
            "punto_tracking_R2P3": {"x": 500, "y": 400},
            "instante_punto_R2P3": 0.0,
            "longitud_regla_chat_m": 0.3,
            "sigma_longitud_regla_chat_m": 0.001,
            "longitud_unidad_chat": "cm",
            "sigma_click_calibracion_chat": 1.0,
            "usar_referencia_calibracion_chat": False,
            "escala_referencia_chat_texto": "",
            "sigma_escala_referencia_chat_texto": "",
            "confirmar_calibracion_advertencias_chat": False,
            "masa_chat_analisis_g": 75.24,
            "sigma_masa_chat_analisis_g": 0.01,
            "masa_resorte_chat_analisis_g": 5.06,
            "sigma_masa_resorte_chat_analisis_g": 0.01,
            "masas_confirmadas_chat": True,
            "longitud_confirmada_chat": True,
            "fps_declarados_chat": [{"video": self.video.name, "fps": 120.0}],
            "fps_origen_chat": "declarado_no_verificado",
            "fps_declarados_confirmados_chat": True,
            "fps_verificado_valor_chat": None,
            "fps_verificado_sigma_chat": None,
            "fps_verificado_referencia_chat": "",
            "ventana_analisis": 11,
            "eje_analisis": "auto",
        }

    def test_firma_calibracion_guarda_estado_incompleto_y_cambia_al_completar(self):
        with patch.object(app.st, "session_state", self.estado):
            self.estado["puntos_regla_R2P3"] = []
            incompleta = app._firma_calibracion_datos_chat([self.video])
            self.estado["firma_regla_confirmada_chat"] = incompleta
            self.estado["puntos_regla_R2P3"] = [
                {"x": 100, "y": 200}, {"x": 900, "y": 200}
            ]
            completa = app._firma_calibracion_datos_chat([self.video])
            self.assertNotEqual(incompleta, completa)
            for clave, valor in (
                ("longitud_regla_chat_m", 0.31),
                ("sigma_longitud_regla_chat_m", 0.002),
                ("sigma_click_calibracion_chat", 2.0),
            ):
                original = self.estado[clave]
                self.estado[clave] = valor
                self.assertNotEqual(completa, app._firma_calibracion_datos_chat([self.video]))
                self.estado[clave] = original

    def test_cambios_relevantes_invalidan_analisis_anterior(self):
        cambios = (
            ("puntos_regla_R2P3", [{"x": 120, "y": 200}, {"x": 920, "y": 200}]),
            ("longitud_regla_chat_m", 0.31),
            ("sigma_longitud_regla_chat_m", 0.002),
            ("sigma_click_calibracion_chat", 2.0),
            ("instante_punto_R2P3", 2.5),
            ("masa_chat_analisis_g", 75.25),
            ("sigma_masa_resorte_chat_analisis_g", 0.02),
            ("fps_verificado_valor_chat", 119.0),
            ("fps_origen_chat", "verificado_con_referencia"),
            ("ventana_analisis", 9),
            ("eje_analisis", "y"),
        )
        with patch.object(app.st, "session_state", self.estado):
            firma = app._firma_analisis_chat([self.video])
            self.estado["ultimo_analisis"] = {"firma": firma}
            self.assertIsNotNone(app._analisis_vigente_chat([self.video]))
            for clave, valor in cambios:
                with self.subTest(cambio=clave):
                    original = self.estado.get(clave)
                    self.estado[clave] = valor
                    self.assertIsNone(app._analisis_vigente_chat([self.video]))
                    self.estado[clave] = original
    def test_fps_declarados_confirmados_no_se_vuelven_verificados(self):
        with patch.object(app.st, "session_state", self.estado):
            self.assertEqual(app._pendientes_fps_chat(), [])
            self.assertEqual(self.estado["fps_origen_chat"], "declarado_no_verificado")
            self.estado["fps_declarados_confirmados_chat"] = False
            self.assertTrue(app._pendientes_fps_chat())
            self.estado["fps_declarados_confirmados_chat"] = True
            self.estado["fps_verificado_valor_chat"] = 119.5
            self.estado["fps_verificado_sigma_chat"] = 0.2
            self.estado["fps_verificado_referencia_chat"] = "LED 60 Hz"
            self.estado["fps_origen_chat"] = "verificado_con_referencia"
            self.assertEqual(app._pendientes_fps_chat(), [])

    def test_pendientes_de_analisis_incluyen_calibracion_y_confirmaciones(self):
        with patch.object(app.st, "session_state", self.estado):
            self.assertEqual(app._pendientes_analisis_chat([self.video]), [])
            bloqueados = app._pendientes_analisis_chat(
                [self.video], True, "hay advertencias sin confirmar"
            )
            self.assertTrue(any("calibración" in dato for dato in bloqueados))
            self.estado["longitud_confirmada_chat"] = False
            self.assertTrue(any("longitud" in dato for dato in app._pendientes_analisis_chat([self.video])))
            self.estado["longitud_confirmada_chat"] = True
            self.estado["masas_confirmadas_chat"] = False
            self.assertTrue(any("masa" in dato for dato in app._pendientes_analisis_chat([self.video])))

    def test_cambio_instante_tracking_invalida_analisis_y_descargas(self):
        with patch.object(app.st, "session_state", self.estado):
            firma = app._firma_analisis_chat([self.video])
            self.estado["ultimo_analisis"] = {"firma": firma, "informe": b"informe"}
            self.assertIsNotNone(app._analisis_vigente_chat([self.video]))
            self.estado["instante_punto_R2P3"] = 3.25
            self.assertIsNone(app._analisis_vigente_chat([self.video]))
            self.assertNotEqual(firma, app._firma_analisis_chat([self.video]))

    def test_preparar_analisis_bloquea_fps_sin_confirmar(self):
        with patch.object(app.st, "session_state", self.estado):
            self.estado["fps_declarados_confirmados_chat"] = False
            mensaje = app._preparar_analisis_chat([self.video])
            self.assertIsNotNone(mensaje)
            self.assertIn("fps", mensaje.lower())
            self.assertFalse(self.estado.get("analisis_ocupado", False))

    def test_pedido_analizar_por_chat_usa_la_misma_validacion(self):
        with patch.object(app, "_obtener_diagnosticos_chat", return_value=([], [])), patch.object(
            app.st, "session_state", self.estado
        ):
            self.estado["fps_declarados_confirmados_chat"] = False
            salida = app.responder_chat_inicial("analizar")
            self.assertIn("fps", salida.lower())
            self.assertFalse(self.estado.get("analisis_ocupado", False))

    def test_preparar_analisis_bloquea_calibracion_y_masas_incompletas(self):
        with patch.object(app.st, "session_state", self.estado):
            self.estado["sigma_longitud_regla_chat_m"] = None
            self.estado["masa_chat_analisis_g"] = None
            mensaje = app._preparar_analisis_chat([self.video])
            self.assertIsNotNone(mensaje)
            self.assertIn("incerteza de la longitud", mensaje)
            self.assertIn("masa colgante", mensaje)
            self.assertFalse(self.estado.get("analisis_ocupado", False))

    def test_alternar_modo_fps_reinicia_confirmacion(self):
        with patch.object(app.st, "session_state", self.estado):
            self.estado["fps_modo_chat"] = "verificado"
            self.estado["fps_origen_chat"] = "verificado_con_referencia"
            self.estado["fps_declarados_confirmados_chat"] = True
            self.estado["fps_verificado_valor_chat"] = 119.5
            self.estado["fps_verificado_sigma_chat"] = 0.2
            self.estado["fps_verificado_referencia_chat"] = "LED 60 Hz"
            app._aplicar_modo_fps_chat("declarado")
            self.assertEqual(self.estado["fps_origen_chat"], "declarado_no_verificado")
            self.assertFalse(self.estado["fps_declarados_confirmados_chat"])
            self.assertEqual(self.estado["fps_verificado_valor_chat"], 0.0)
            self.assertEqual(self.estado["fps_verificado_referencia_chat"], "")
            self.assertTrue(app._pendientes_fps_chat())
            self.estado["fps_declarados_confirmados_chat"] = True
            app._aplicar_modo_fps_chat("verificado")
            self.assertFalse(self.estado["fps_declarados_confirmados_chat"])


class RespuestasChatTests(unittest.TestCase):
    def test_resultado_devuelve_solo_la_magnitud_preguntada(self):
        salida = app.responder_chat_resultados("¿Cuál fue el período?", ANALISIS)
        self.assertIn("Período T: 0.642 ± 0.0004 s", salida)
        self.assertNotIn("Constante elástica", salida)
        self.assertIn("datos del informe, no bibliografía", salida)

    def test_resultado_muestra_energia_y_seguimiento(self):
        energia = app.responder_chat_resultados("¿Cuál es la energía total?", ANALISIS)
        seguimiento = app.responder_chat_resultados("¿Cómo fue el seguimiento?", ANALISIS)
        self.assertIn("Et media (J)", energia)
        self.assertIn("1237/1237 cuadros detectados", seguimiento)

    def test_resultado_marca_video_invalido_y_sin_corrida(self):
        invalido = {"resultados": {"videos": [{"video": "Video4", "estado": "invalido", "motivo": "ajuste singular"}]}}
        salida = app.responder_chat_resultados("¿Cuál fue el período?", invalido)
        self.assertIn("ajuste singular", salida)
        sin_videos = app.responder_chat_resultados("¿Cuál fue el período?", {"resultados": {"videos": []}})
        self.assertIn("Escribí «analizar»", sin_videos)

    def test_resultado_informa_masa_efectiva_y_convencion(self):
        salida = app.responder_chat_resultados(
            "¿Cuál fue la masa efectiva?", ANALISIS_COMPLETO
        )
        self.assertIn("Masa efectiva", salida)
        self.assertIn("m_ef = m + m_r/3", salida)
        self.assertIn("0.107827", salida)
        self.assertIn("kg", salida)
        self.assertNotIn("Constante elástica", salida)

    def test_resultado_informa_componentes_de_masa(self):
        salida = app.responder_chat_resultados(
            "¿Cuáles fueron las masas?", ANALISIS_COMPLETO
        )
        self.assertIn("Masa colgante", salida)
        self.assertIn("Masa del resorte", salida)
        self.assertIn("Masa efectiva", salida)

    def test_resultado_deriva_masa_efectiva_si_falta_el_campo(self):
        analisis = {
            "resultados": {
                "masas": {
                    "colgante_kg": 0.10614,
                    "sigma_colgante_kg": 1e-05,
                    "resorte_kg": 0.00506,
                    "sigma_resorte_kg": 1e-05,
                },
                "videos": ANALISIS["resultados"]["videos"],
            }
        }
        salida = app.responder_chat_resultados("¿Cuál fue la masa efectiva?", analisis)
        self.assertIn("derivada de m_ef = m + m_r/3", salida)
        self.assertIn("0.107827", salida)
        self.assertIn("kg", salida)

    def test_resultado_no_inventa_masa_ausente(self):
        salida = app.responder_chat_resultados("¿Cuál fue la masa efectiva?", ANALISIS)
        self.assertIn("Ese dato no está disponible", salida)

    def test_resultado_distingue_k_con_y_sin_masa_efectiva(self):
        con = app.responder_chat_resultados(
            "¿Cuál fue la constante elástica?", ANALISIS_COMPLETO
        )
        sin = app.responder_chat_resultados(
            "¿Cuál fue la constante elástica sin masa efectiva?", ANALISIS_COMPLETO
        )
        self.assertIn("Constante elástica k con masa efectiva", con)
        self.assertIn("Constante elástica k sin masa efectiva", con)
        self.assertIn("6.41218", con)
        self.assertIn("6.31188", con)
        self.assertIn("Constante elástica k sin masa efectiva", sin)
        self.assertNotIn("con masa efectiva", sin)
        self.assertIn("6.31188", sin)
        self.assertNotIn("6.41218", sin)

    def test_resultado_informa_periodo_por_cruces(self):
        salida = app.responder_chat_resultados(
            "¿Cuál fue el período por cruces?", ANALISIS_COMPLETO
        )
        self.assertIn("Período T", salida)
        self.assertIn("Período por cruces", salida)
        self.assertIn("0.81443", salida)
        self.assertIn("N = 8", salida)
        self.assertIn("cruces ascendentes interpolados", salida)

    def test_resultado_deriva_frecuencia_ordinaria(self):
        salida = app.responder_chat_resultados(
            "¿Cuál fue la frecuencia ordinaria?", ANALISIS_COMPLETO
        )
        self.assertIn("Frecuencia ordinaria f", salida)
        self.assertIn("derivada de f = 1/T", salida)
        self.assertIn("1.2273", salida)
        self.assertIn("Hz", salida)

    def test_resultado_informa_fps_sin_afirmar_verificacion(self):
        salida = app.responder_chat_resultados(
            "¿Qué FPS se utilizó?", ANALISIS_COMPLETO
        )
        self.assertIn("FPS declarados: 120", salida)
        self.assertIn("FPS usados: 120", salida)
        self.assertIn("declarado no verificado experimentalmente", salida)
        self.assertNotIn("verificado con referencia temporal", salida)

    def test_resultado_informa_cuadros_y_tramo(self):
        salida = app.responder_chat_resultados(
            "¿Cuántos cuadros se perdieron?", ANALISIS_COMPLETO
        )
        self.assertIn("920/920 cuadros detectados", salida)
        self.assertIn("Cuadros perdidos: 0", salida)
        self.assertIn("Porcentaje perdido", salida)
        self.assertIn("Tramo analizado", salida)

    def test_resultado_filtra_maximos_por_magnitud(self):
        velocidad = app.responder_chat_resultados(
            "¿Cuál fue el máximo de velocidad?", ANALISIS_COMPLETO
        )
        self.assertIn("v_max", velocidad)
        self.assertIn("0.35", velocidad)
        self.assertNotIn("x_max", velocidad)
        self.assertNotIn("a_max", velocidad)

        todos = app.responder_chat_resultados(
            "¿Cuál fue el máximo?", ANALISIS_COMPLETO
        )
        self.assertIn("x_max", todos)
        self.assertIn("v_max", todos)
        self.assertIn("a_max", todos)

    def test_resultado_no_confunde_equilibrio_con_maximos(self):
        salida = app.responder_chat_resultados(
            "¿Cuál fue la posición de equilibrio?", ANALISIS_COMPLETO
        )
        self.assertIn("Posición de equilibrio", salida)
        self.assertNotIn("x_max", salida)

    def test_resultado_informa_escala_y_agregado(self):
        escala = app.responder_chat_resultados(
            "¿Qué escala se usó?", ANALISIS_COMPLETO
        )
        agregado = app.responder_chat_resultados(
            "¿Cuál fue el resultado agregado?", ANALISIS_COMPLETO
        )
        self.assertIn("2156.56", escala)
        self.assertIn("px/m", escala)
        self.assertIn("Resultado agregado", agregado)
        self.assertIn("2 repeticiones", agregado)
        self.assertIn("estadística", agregado)
        self.assertIn("sistemática", agregado)

    def test_resultado_muestra_calidad_del_ajuste(self):
        salida = app.responder_chat_resultados(
            "¿Cuál es la calidad del ajuste?", ANALISIS_COMPLETO
        )
        self.assertIn("Estado del análisis: aceptable", salida)
        self.assertIn("χ² reducido", salida)
        self.assertIn("χ² sin piso de ruido", salida)
        self.assertIn("RMS del residuo", salida)
        self.assertIn("Criterio de calidad: aceptable", salida)

    def test_resultado_informa_cantidad_de_videos(self):
        salida = app.responder_chat_resultados(
            "¿Cuántos videos se analizaron?", ANALISIS_COMPLETO
        )
        self.assertIn("Videos analizados: 1", salida)
        self.assertIn("con resultado aceptable: 1", salida)

    def test_resultado_pide_incertidumbres_de_las_magnitudes(self):
        salida = app.responder_chat_resultados(
            "¿Qué incertidumbres tienen los resultados?", ANALISIS_COMPLETO
        )
        for etiqueta in (
            "Período T",
            "Frecuencia angular ω",
            "Amortiguamiento γ",
            "Amplitud A",
        ):
            self.assertIn(etiqueta, salida)


class BibliografiaChatTests(unittest.TestCase):
    def test_muestra_cita_y_estado(self):
        resultado = {
            "status": "respaldada",
            "answer": "T = 2π√(m/k)",
            "references": [{"id": "R1", "document": "Sears", "page": 468}],
        }
        modulo = SimpleNamespace(answer_question=lambda pregunta, limit=8, **kwargs: resultado)
        with patch.dict(sys.modules, {"chatbot.generation": modulo}):
            salida = app.responder_chat_bibliografia("¿Qué es el período?")
        self.assertIn("respuesta respaldada", salida)
        self.assertIn("Sears, p. 468", salida)

    def test_guarda_pregunta_y_chunk_para_reformulacion(self):
        resultado = {
            "status": "respaldada",
            "answer": "T = 2π√(m/k)",
            "references": [{"id": "R1", "chunk_id": "c1", "document": "Sears", "page": 468}],
        }
        modulo = SimpleNamespace(answer_question=lambda pregunta, limit=8, **kwargs: resultado)
        estado = {}
        with patch.object(app.st, "session_state", estado), patch.dict(
            sys.modules, {"chatbot.generation": modulo}
        ):
            app.responder_chat_bibliografia("¿Qué es el período?")
        self.assertEqual(estado["ultima_pregunta_bibliografica_chat"], "¿Qué es el período?")
        self.assertEqual(estado["ultimos_chunk_ids_bibliografia_chat"], ("c1",))

    def test_indica_indicesin_preparar(self):
        def falla(*args, **kwargs):
            raise FileNotFoundError()

        modulo = SimpleNamespace(answer_question=falla)
        with patch.dict(sys.modules, {"chatbot.generation": modulo}):
            salida = app.responder_chat_bibliografia("¿Qué es k?")
        self.assertIn("setup-chatbot.ps1", salida)

    def test_indica_indice_sqlite_inaccesible(self):
        def falla(*args, **kwargs):
            raise sqlite3.OperationalError("unable to open database file")

        modulo = SimpleNamespace(answer_question=falla)
        with patch.dict(sys.modules, {"chatbot.generation": modulo}):
            salida = app.responder_chat_bibliografia("¿Qué es k?")
        self.assertIn("setup-chatbot.ps1", salida)


class EnrutadoChatTests(unittest.TestCase):
    def test_sin_corrida_no_inventa_resultados(self):
        estado = {"videos_experimento": []}
        with patch.object(app.st, "session_state", estado):
            salida = app.responder_chat_inicial("¿Cuál fue el período de mi análisis?")
        self.assertIn("No encuentro una corrida vigente", salida)

    def test_saludo_no_consulta_backend(self):
        estado = {"videos_experimento": []}
        with patch.object(app.st, "session_state", estado), patch.object(
            app, "responder_chat_bibliografia", side_effect=AssertionError("no debía consultar")
        ):
            salida = app.responder_chat_inicial("Hola")
        self.assertIn("física mecánica", salida)

    def test_reformulacion_reutiliza_pregunta_anterior(self):
        estado = {
            "videos_experimento": [],
            "ultima_pregunta_bibliografica_chat": "¿Qué es el período de oscilación?",
            "ultimos_chunk_ids_bibliografia_chat": ("c1",),
        }
        llamadas = []

        def responder(pregunta, **kwargs):
            llamadas.append((pregunta, kwargs))
            return "otra respuesta bibliográfica"

        with patch.object(app.st, "session_state", estado), patch.object(
            app, "responder_chat_bibliografia", side_effect=responder
        ):
            salida = app.responder_chat_inicial("Tienes otra respuesta?")
        self.assertEqual(llamadas[0][0], "¿Qué es el período de oscilación?")
        self.assertTrue(llamadas[0][1]["reformulacion"])
        self.assertEqual(llamadas[0][1]["evitar_chunk_ids"], ("c1",))
        self.assertEqual(salida, "otra respuesta bibliográfica")

    def test_reformulacion_sin_pregunta_anterior_no_consulta(self):
        estado = {"videos_experimento": []}
        with patch.object(app.st, "session_state", estado), patch.object(
            app, "responder_chat_bibliografia", side_effect=AssertionError("no debía consultar")
        ):
            salida = app.responder_chat_inicial("Tienes otra respuesta?")
        self.assertIn("No tengo una respuesta bibliográfica anterior", salida)


class GraficosChatTests(unittest.TestCase):
    def setUp(self):
        self.video = SimpleNamespace(
            file_id="R2P3", name="R2 P3 - 10 oscil.mp4", size=100, type="video/mp4"
        )
        self.estado = {"videos_experimento": [self.video]}
        with patch.object(app.st, "session_state", self.estado):
            self.firma = app._firma_analisis_chat([self.video])
        self.senal = b"PNG-SENAL"
        self.ajuste = b"PNG-AJUSTE"
        self.analisis = {
            "firma": self.firma,
            "archivos": {
                "0_R2 P3 - 10 oscil_senal.png": self.senal,
                "0_R2 P3 - 10 oscil_ajuste.png": self.ajuste,
                "informe.md": b"# informe",
            },
            "resultados": {"videos": []},
        }
        self.estado["ultimo_analisis"] = self.analisis

    def _responder(self, consulta, estado=None):
        with patch.object(app.st, "session_state", estado or self.estado):
            return app.responder_chat_inicial(consulta)

    def test_detecta_senal_y_paneles_compuestos(self):
        consultas = (
            "Mostrame el gráfico de señal.",
            "Quiero ver el gráfico de posición.",
            "Mostrame el gráfico de velocidad.",
            "Mostrame el gráfico de aceleración.",
            "Mostrame posición, velocidad y aceleración.",
            "Dibujame la señal.",
        )
        for consulta in consultas:
            with self.subTest(consulta=consulta):
                self.assertEqual(app._detectar_graficos_chat(consulta), ("senal",))

    def test_detecta_ajuste_residuos_y_energias(self):
        consultas = (
            "Mostrame el gráfico del ajuste.",
            "Quiero ver los residuos.",
            "Mostrame el gráfico de energía.",
            "¿Podés mostrarme el ajuste del modelo?",
        )
        for consulta in consultas:
            with self.subTest(consulta=consulta):
                self.assertEqual(app._detectar_graficos_chat(consulta), ("ajuste",))

    def test_detecta_ambos_graficos(self):
        for consulta in (
            "Mostrame el gráfico de señal y el ajuste.",
            "Mostrame ambos gráficos.",
        ):
            with self.subTest(consulta=consulta):
                self.assertEqual(
                    app._detectar_graficos_chat(consulta), ("senal", "ajuste")
                )

    def test_no_confunde_consultas_numericas_o_conceptuales(self):
        for consulta in (
            "¿Cuál fue el período?",
            "¿Cuál fue la posición?",
            "Mostrame el valor de la posición.",
            "¿Qué es el gráfico de señal?",
            "¿Qué muestra el gráfico de posición?",
            "Explícame el ajuste del modelo.",
        ):
            with self.subTest(consulta=consulta):
                self.assertEqual(app._detectar_graficos_chat(consulta), ())

    def test_respuesta_de_senal_explica_el_panel(self):
        respuesta = self._responder("Mostrame el gráfico de posición.")
        self.assertIsInstance(respuesta, dict)
        self.assertEqual(
            [imagen["archivo"] for imagen in respuesta["imagenes"]],
            ["0_R2 P3 - 10 oscil_senal.png"],
        )
        self.assertIn("gráfico de señal", respuesta["content"].lower())
        self.assertIn("panel de posición", respuesta["content"])
        self.assertNotIn("ajuste", respuesta["content"].lower())

    def test_respuesta_de_ajuste_explica_residuos_o_energias(self):
        residuos = self._responder("Quiero ver los residuos.")
        self.assertIn("gráfico del ajuste", residuos["content"].lower())
        self.assertIn("panel de residuos", residuos["content"])
        self.assertEqual(
            [imagen["archivo"] for imagen in residuos["imagenes"]],
            ["0_R2 P3 - 10 oscil_ajuste.png"],
        )

        energias = self._responder("Mostrame el gráfico de energía.")
        self.assertIn("panel de energías", energias["content"])

    def test_respuesta_muestra_ambos_graficos(self):
        respuesta = self._responder(
            "Mostrame el gráfico de señal y el ajuste."
        )
        self.assertEqual(
            {imagen["archivo"] for imagen in respuesta["imagenes"]},
            {
                "0_R2 P3 - 10 oscil_senal.png",
                "0_R2 P3 - 10 oscil_ajuste.png",
            },
        )

    def test_archivo_inexistente_se_informa_sin_imagen(self):
        analisis = dict(self.analisis)
        analisis["archivos"] = {
            "0_R2 P3 - 10 oscil_ajuste.png": self.ajuste,
        }
        respuesta = app.responder_chat_graficos(
            "Mostrame el gráfico de señal.", analisis
        )
        self.assertEqual(respuesta["imagenes"], [])
        self.assertIn("_senal.png", respuesta["content"])
        self.assertIn("No encontré", respuesta["content"])

    def test_sin_analisis_pide_generar_uno(self):
        estado = {"videos_experimento": [self.video]}
        respuesta = self._responder(
            "Mostrame el gráfico de señal.", estado
        )
        self.assertEqual(respuesta["imagenes"], [])
        self.assertIn("Todavía no hay un análisis", respuesta["content"])

    def test_analisis_no_vigente_no_muestra_imagenes(self):
        estado = {
            "videos_experimento": [self.video],
            "ultimo_analisis": {
                "firma": "firma-anterior",
                "archivos": self.analisis["archivos"],
            },
        }
        respuesta = self._responder(
            "Mostrame el gráfico de señal.", estado
        )
        self.assertEqual(respuesta["imagenes"], [])
        self.assertIn("ya no corresponde", respuesta["content"])

    def test_cambio_de_video_invalida_imagenes_anteriores(self):
        respuesta = self._responder("Mostrame el gráfico de señal.")
        self.estado["instante_punto_R2P3"] = 2.5
        with patch.object(app.st, "session_state", self.estado):
            self.assertEqual(
                app._resolver_imagenes_chat(
                    respuesta["imagenes"],
                    respuesta["firma_analisis"],
                    [self.video],
                ),
                [],
            )

        mensaje = {
            "role": "assistant",
            "content": "Gráfico anterior",
            "imagenes": respuesta["imagenes"],
            "firma_analisis": respuesta["firma_analisis"],
        }
        self.estado["conversacion_analisis"] = [mensaje]
        with patch.object(app.st, "session_state", self.estado):
            app._limpiar_estado_videos_chat([self.video])
        self.assertNotIn("imagenes", mensaje)
        self.assertNotIn("firma_analisis", mensaje)

    def test_imagenes_usan_los_bytes_del_analisis_vigente(self):
        respuesta = self._responder("Mostrame el gráfico de señal.")
        with patch.object(app.st, "session_state", self.estado):
            resueltas = app._resolver_imagenes_chat(
                respuesta["imagenes"],
                respuesta["firma_analisis"],
                [self.video],
            )
        self.assertEqual(resueltas[0]["bytes"], self.senal)

    def test_render_usa_st_image_con_los_bytes_vigentes(self):
        respuesta = self._responder("Mostrame el gráfico de señal.")
        with patch.object(app.st, "session_state", self.estado), patch.object(
            app.st, "image"
        ) as imagen_mock:
            app._mostrar_imagenes_chat(
                respuesta["imagenes"],
                respuesta["firma_analisis"],
                [self.video],
            )
        imagen_mock.assert_called_once()
        self.assertEqual(imagen_mock.call_args.args[0], self.senal)
        self.assertIn("Gráfico de señal", imagen_mock.call_args.kwargs["caption"])

    def test_consulta_numerica_sigue_devolviendo_su_respuesta(self):
        self.estado["ultimo_analisis"] = {
            "firma": self.firma,
            "resultados": ANALISIS_COMPLETO["resultados"],
        }
        salida = self._responder("¿Cuál fue el período?")
        self.assertIsInstance(salida, str)
        self.assertIn("0.81478", salida)

    def test_consulta_conceptual_sigue_llegando_a_bibliografia(self):
        with patch.object(
            app, "responder_chat_bibliografia", return_value="respuesta bibliográfica"
        ) as bibliografia_mock, patch.object(
            app.st, "session_state", {"videos_experimento": []}
        ):
            salida = app.responder_chat_inicial("¿Qué es el período?")
        self.assertEqual(salida, "respuesta bibliográfica")
        bibliografia_mock.assert_called_once()

    def test_grafico_tiene_prioridad_sobre_bibliografia(self):
        with patch.object(
            app, "responder_chat_bibliografia",
            side_effect=AssertionError("no debía consultar bibliografía"),
        ):
            respuesta = self._responder("Mostrame el gráfico del ajuste.")
        self.assertIsInstance(respuesta, dict)
        self.assertTrue(respuesta["imagenes"])


if __name__ == "__main__":
    unittest.main()
