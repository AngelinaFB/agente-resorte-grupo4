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


class ClasificacionChatTests(unittest.TestCase):
    def test_distingue_pregunta_bibliografica(self):
        self.assertTrue(app._es_pregunta_bibliografica("¿Qué es el período?"))
        self.assertFalse(app._es_pregunta_bibliografica("hola"))

    def test_no_confunde_definicion_con_resultado(self):
        self.assertFalse(app._es_consulta_resultado_chat("¿Qué es el período?"))
        self.assertTrue(app._es_consulta_resultado_chat("¿Cuál fue el período de mi análisis?"))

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


if __name__ == "__main__":
    unittest.main()
