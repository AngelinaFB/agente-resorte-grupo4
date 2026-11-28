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
        self.assertEqual(app._leer_longitud_chat("30 ± 0,1 cm"), (0.3, 0.001))
        self.assertEqual(app._leer_medida_chat("64,55 ± 0,014 g"), (64.55, 0.014))
        self.assertEqual(app._leer_medida_chat("0.06455 kg"), (64.55, None))

    def test_saludo_y_fuera_de_alcance(self):
        self.assertIn("física mecánica", app._respuesta_social_chat("Hola"))
        self.assertIsNone(app._respuesta_social_chat("periodo"))
        self.assertIn("física mecánica", app._mensaje_fuera_de_alcance())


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
