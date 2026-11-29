import sys
import unittest
import math
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from calibracion import (a_metros_valor, comparar_escala_referencia,
                         efecto_marcas_proximas, escala_desde_etiquetas,
                         escala_desde_valor, escala_px_por_m,
                         longitud_desde_etiquetas, validar_calibracion)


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


class EtiquetasReglaTests(unittest.TestCase):
    def test_etiquetas_en_cm_calculan_longitud_y_sigma(self):
        datos = longitud_desde_etiquetas(55.0, 100.0, "cm", sigma_longitud=0.1)
        self.assertAlmostEqual(datos["longitud_m"], 0.45)
        self.assertAlmostEqual(datos["diferencia"], 45.0)
        self.assertAlmostEqual(datos["diferencia_m"], 0.45)
        self.assertAlmostEqual(datos["sigma_longitud_m"], 0.001)
        self.assertEqual(datos["unidad"], "cm")
        self.assertIn("longitud total", datos["sigma_metodo"])
        self.assertIsNone(datos["sigma_etiqueta1"])

    def test_etiquetas_en_mm(self):
        datos = longitud_desde_etiquetas(55.0, 100.0, "mm", sigma_longitud=1.0)
        self.assertAlmostEqual(datos["longitud_m"], 0.045)
        self.assertAlmostEqual(datos["sigma_longitud_m"], 0.001)

    def test_diferencia_negativa_da_longitud_positiva(self):
        datos = longitud_desde_etiquetas(100.0, 55.0, "cm", sigma_longitud=0.1)
        self.assertAlmostEqual(datos["diferencia"], -45.0)
        self.assertAlmostEqual(datos["longitud_m"], 0.45)

    def test_incerteza_por_etiqueta_se_combina_en_cuadratura(self):
        datos = longitud_desde_etiquetas(
            55.0, 100.0, "cm", sigma_etiqueta1=0.1, sigma_etiqueta2=0.1
        )
        self.assertAlmostEqual(datos["sigma_longitud_m"], (0.001 ** 2 + 0.001 ** 2) ** 0.5)
        self.assertIn("cuadratura", datos["sigma_metodo"])
        self.assertEqual(datos["sigma_etiqueta1"], 0.1)
        self.assertEqual(datos["sigma_etiqueta2"], 0.1)

    def test_no_inventa_incerteza(self):
        with self.assertRaisesRegex(ValueError, "falta la incerteza"):
            longitud_desde_etiquetas(55.0, 100.0, "cm")

    def test_unidad_invalida(self):
        with self.assertRaisesRegex(ValueError, "unidad no soportada"):
            longitud_desde_etiquetas(55.0, 100.0, "pulgadas", sigma_longitud=0.1)

    def test_etiquetas_iguales_rechazadas(self):
        with self.assertRaisesRegex(ValueError, "distintas"):
            longitud_desde_etiquetas(55.0, 55.0, "cm", sigma_longitud=0.1)

    def test_incerteza_no_positiva_rechazada(self):
        with self.assertRaisesRegex(ValueError, "positiva"):
            longitud_desde_etiquetas(55.0, 100.0, "cm", sigma_longitud=0)
        with self.assertRaisesRegex(ValueError, "positiva"):
            longitud_desde_etiquetas(55.0, 100.0, "cm", sigma_etiqueta1=0,
                                     sigma_etiqueta2=0.1)

    def test_incertidumbres_individuales_incompletas_rechazadas(self):
        with self.assertRaisesRegex(ValueError, "ambas etiquetas"):
            longitud_desde_etiquetas(55, 100, "cm", sigma_etiqueta1=0.1)

    def test_a_metros_valor(self):
        self.assertAlmostEqual(a_metros_valor(55.0, "cm"), 0.55)
        self.assertAlmostEqual(a_metros_valor(55.0, "mm"), 0.055)
        self.assertAlmostEqual(a_metros_valor(0.55, "m"), 0.55)
        with self.assertRaises(ValueError):
            a_metros_valor(55.0, "cm2")
        with self.assertRaises(ValueError):
            a_metros_valor(float("nan"), "cm")

    def test_efecto_marcas_proximas(self):
        aviso = efecto_marcas_proximas(50.0, sigma_punto_px=1.0)
        self.assertIsNotNone(aviso)
        self.assertIn("50.0 px", aviso)
        self.assertIn("σ_s/s", aviso)
        self.assertIsNone(efecto_marcas_proximas(100.0, sigma_punto_px=1.0))
        self.assertIsNone(efecto_marcas_proximas(None))

    def test_limites_de_distancia_de_marcas(self):
        self.assertIsNotNone(efecto_marcas_proximas(20.0))
        self.assertIsNotNone(efecto_marcas_proximas(79.999))
        self.assertIsNone(efecto_marcas_proximas(80.0))
        self.assertIsNone(efecto_marcas_proximas(10.0))
        self.assertIsNone(efecto_marcas_proximas(100.0))
        for distancia in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                efecto_marcas_proximas(distancia)

    def test_rechaza_nan_e_infinito_en_incertidumbres(self):
        for sigma in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(sigma=sigma):
                with self.assertRaisesRegex(ValueError, "positiva"):
                    longitud_desde_etiquetas(55, 100, "cm", sigma_longitud=sigma)
                with self.assertRaisesRegex(ValueError, "positiva"):
                    longitud_desde_etiquetas(55, 100, "cm", sigma_etiqueta1=sigma,
                                             sigma_etiqueta2=0.1)

    def test_escala_desde_etiquetas_conserva_escala_y_anota_trazabilidad(self):
        datos = longitud_desde_etiquetas(0.0, 50.0, "cm", sigma_longitud=0.1)
        escala = escala_desde_etiquetas(
            (0, 0), (100, 0), datos, sigma_punto_px=1.0,
            ancho_px=1920, alto_px=1080,
        )
        self.assertAlmostEqual(escala[0], 200.0)
        self.assertEqual(escala.metadatos["etiquetas"]["unidad"], "cm")
        self.assertAlmostEqual(escala.metadatos["m_por_px"], 1.0 / 200.0)
        self.assertGreater(escala.metadatos["sigma_m_por_px"], 0.0)
        self.assertEqual(escala.validacion["estado"], "valida")

    def test_escala_desde_etiquetas_explica_marcas_proximas(self):
        datos = longitud_desde_etiquetas(0.0, 1.0, "cm", sigma_longitud=0.01)
        escala = escala_desde_etiquetas(
            (0, 0), (50, 0), datos, sigma_punto_px=1.0,
            ancho_px=1920, alto_px=1080,
        )
        self.assertIn("advertencias_etiquetas", escala.metadatos)
        self.assertTrue(escala.metadatos["advertencias_etiquetas"])


if __name__ == "__main__":
    unittest.main()
