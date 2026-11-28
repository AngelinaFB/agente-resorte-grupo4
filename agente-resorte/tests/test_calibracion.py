import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from calibracion import (comparar_escala_referencia, escala_desde_valor,
                         escala_px_por_m, validar_calibracion)


class EscalaCalibracionTests(unittest.TestCase):
    def test_calcula_escala_y_deja_trazabilidad(self):
        escala = escala_px_por_m(
            (10, 20), (110, 20), 0.5,
            sigma_largo_m=0.001, sigma_punto_px=1.0,
            ancho_px=1920, alto_px=1080,
        )
        esperado_sigma = 200.0 * ((2.0 ** 0.5 / 100.0) ** 2 + (0.001 / 0.5) ** 2) ** 0.5
        self.assertEqual(escala[0], 200.0)
        self.assertAlmostEqual(escala[1], esperado_sigma)
        self.assertEqual(escala.valor, 200.0)
        self.assertEqual(escala.sigma, escala[1])
        self.assertEqual(escala.metadatos["p1"], [10.0, 20.0])
        self.assertEqual(escala.metadatos["p2"], [110.0, 20.0])
        self.assertEqual(escala.metadatos["distancia_px"], 100.0)
        self.assertEqual(escala.metadatos["longitud_m"], 0.5)
        self.assertEqual(escala.metadatos["sigma_longitud_m"], 0.001)
        self.assertTrue(escala.metadatos["dato_del_usuario"])
        self.assertFalse(escala.metadatos["valor_predeterminado_usado"])
        self.assertEqual(escala.validacion["estado"], "valida")
        self.assertFalse(escala.bloquea)

    def test_rechaza_datos_incompletos_o_incoherentes(self):
        with self.assertRaisesRegex(ValueError, "incerteza positiva de la longitud"):
            escala_px_por_m((0, 0), (100, 0), 0.5, sigma_largo_m=None)
        with self.assertRaisesRegex(ValueError, "mismo punto"):
            escala_px_por_m((5, 5), (5, 5), 0.5, sigma_largo_m=0.001)
        with self.assertRaisesRegex(ValueError, "mínimo"):
            escala_px_por_m((0, 0), (1, 0), 0.5, sigma_largo_m=0.001)
        with self.assertRaisesRegex(ValueError, "incerteza positiva del marcado"):
            escala_px_por_m((0, 0), (100, 0), 0.5, sigma_largo_m=0.001, sigma_punto_px=0)

    def test_advertencias_requieren_confirmacion_explicita(self):
        argumentos = dict(
            p1=(0, 0), p2=(100, 0), largo_m=0.5, sigma_largo_m=0.006,
            sigma_punto_px=1.0, ancho_px=1920, alto_px=1080,
        )
        escala = escala_px_por_m(**argumentos)
        self.assertEqual(escala.validacion["estado"], "requiere_confirmacion")
        self.assertTrue(escala.validacion["confirmacion_requerida"])
        self.assertTrue(escala.bloquea)
        self.assertTrue(escala.advertencias)

        confirmada = escala_px_por_m(**argumentos, confirmar_advertencias=True)
        self.assertEqual(confirmada.validacion["estado"], "confirmada_con_advertencias")
        self.assertFalse(confirmada.bloquea)

    def test_incerteza_relativa_excesiva_bloquea(self):
        with self.assertRaisesRegex(ValueError, "no se puede justificar"):
            escala_px_por_m((0, 0), (100, 0), 0.5, sigma_largo_m=0.2)

    def test_validar_rechaza_escala_sin_incerteza(self):
        resultado = validar_calibracion(valor=1000.0, sigma=0.0)
        self.assertEqual(resultado["estado"], "invalida")
        self.assertTrue(resultado["bloquea"])
        self.assertIn("incerteza positiva", resultado["errores"][0])

    def test_escala_informada_y_referencia_son_independientes(self):
        escala = escala_desde_valor(
            1000.0, 5.0, origen="--px-por-m", ancho_px=1920, alto_px=1080,
            escala_referencia=2000.0, sigma_referencia=10.0,
        )
        self.assertEqual(escala.valor, 1000.0)
        self.assertEqual(escala.sigma, 5.0)
        self.assertEqual(escala.metadatos["metodo"], "escala informada por el usuario")
        comparacion = escala.metadatos["escala_referencia"]
        self.assertEqual(comparacion["referencia_px_por_m"], 2000.0)
        self.assertAlmostEqual(comparacion["diferencia_relativa"], -0.5)
        self.assertIn("no se usa para generar", comparacion["observacion"])

    def test_comparacion_con_referencia_rechaza_valor_invalido(self):
        self.assertIsNone(comparar_escala_referencia(1000.0, 5.0, 0.0))

    def test_no_hay_escala_experimental_hardcodeada(self):
        source = (RAIZ / "calibracion.py").read_text(encoding="utf-8")
        self.assertNotIn("2262", source)
        self.assertNotIn("21.5656", source)


if __name__ == "__main__":
    unittest.main()
