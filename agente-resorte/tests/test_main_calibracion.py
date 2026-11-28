import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from uncertainties import ufloat

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import calibracion  # noqa: E402
import main  # noqa: E402
from ajuste import cantidades, energias, k_estatico  # noqa: E402


class CalibracionEnPipelineTests(unittest.TestCase):
    def test_json_incluye_origen_validacion_y_comparacion(self):
        escala = calibracion.escala_desde_valor(
            1000.0, 5.0, origen="--px-por-m", ancho_px=1920, alto_px=1080,
            escala_referencia=2000.0, sigma_referencia=10.0,
        )
        a = SimpleNamespace(escala_origen="argumento (--px-por-m)")
        datos = main.json_escala(escala, a)
        self.assertEqual(datos["valor"], 1000.0)
        self.assertEqual(datos["sigma"], 5.0)
        self.assertEqual(datos["incerteza"], 5.0)
        self.assertEqual(datos["origen"], "argumento (--px-por-m)")
        self.assertEqual(datos["validacion"]["estado"], "valida")
        self.assertEqual(datos["comparacion_referencia"]["referencia_px_por_m"], 2000.0)
        self.assertTrue(datos["dato_del_usuario"])
        self.assertFalse(datos["valor_predeterminado_usado"])
        self.assertIn("no altera T", datos["propagacion"]["posiciones_y_amplitud"])

    def test_informe_tiene_seccion_de_calibracion(self):
        escala = calibracion.escala_px_por_m(
            (10, 20), (110, 20), 0.5, sigma_largo_m=0.001, sigma_punto_px=1.0,
            ancho_px=1920, alto_px=1080,
        )
        texto = "\n".join(main.lineas_calibracion_md(escala, None))
        self.assertIn("## Calibración espacial", texto)
        self.assertIn("distancia = **100.0 px**", texto)
        self.assertIn("no se fijó internamente", texto)
        self.assertIn("Estado de validación: **valida**", texto)

    def test_resultados_json_esta_versionado_y_serializa_calibracion(self):
        escala = calibracion.escala_desde_valor(1000.0, 5.0, ancho_px=1920, alto_px=1080)
        salida = main.resultados_json([], None, escala)
        self.assertEqual(salida["version_formato"], 3)
        self.assertEqual(salida["escala"]["valor"], 1000.0)
        self.assertEqual(salida["escala"]["sigma"], 5.0)

    def test_factor_de_escala_es_comun(self):
        corr = main.correccion_escala((200.0, 4.0))
        self.assertAlmostEqual(corr.nominal_value, 1.0)
        self.assertAlmostEqual(corr.std_dev, 0.02)
        self.assertTrue(str(corr.tag).startswith(main.TAG_COMUN))
        self.assertIsNone(main.correccion_escala((200.0, 0.0)))
        self.assertIsNone(main.correccion_escala((1.0, 0.0)))

    def test_preparar_escala_desde_clics_del_usuario(self):
        argumentos = SimpleNamespace(
            videos=["video.mp4"], px_por_m=None, regla_m=0.5, sigma_regla_m=0.001,
            sigma_click_px=1.0, escala_referencia_px_por_m=None,
            sigma_escala_referencia_px_por_m=None,
            confirmar_calibracion_advertencias=False,
        )
        with patch.object(main, "dimensiones_video", return_value=(1920, 1080)), \
             patch.object(main, "marcar_dos_puntos", return_value=[(10, 20), (110, 20)]):
            escala = main.preparar_escala(argumentos)
        self.assertEqual(escala[0], 200.0)
        self.assertEqual(argumentos.escala_origen, "regla marcada con clics")
        self.assertFalse(escala.bloquea)

    def test_preparar_escala_informada_por_usuario(self):
        argumentos = SimpleNamespace(
            videos=["video.mp4"], px_por_m=1000.0, sigma_px_por_m=5.0,
            regla_m=None, sigma_regla_m=None, sigma_click_px=1.0,
            escala_referencia_px_por_m=None, sigma_escala_referencia_px_por_m=None,
            confirmar_calibracion_advertencias=False,
        )
        with patch.object(main, "dimensiones_video", return_value=(1920, 1080)):
            escala = main.preparar_escala(argumentos)
        self.assertEqual(escala[0], 1000.0)
        self.assertEqual(argumentos.escala_origen, "argumento (--px-por-m)")
        self.assertEqual(escala.metadatos["metodo"], "escala informada por el usuario")

    def test_k_y_periodo_no_dependen_de_la_amplitud_escalada(self):
        parametros = {"omega": ufloat(7.0, 0.01), "gamma": ufloat(0.005, 0.001)}
        masa = ufloat(0.1, 0.001)
        resorte = ufloat(0.01, 0.001)
        original = cantidades(parametros, masa, resorte)
        escalados = dict(parametros)
        escalados["A"] = ufloat(0.02, 0.002)
        escalados["C"] = ufloat(0.001, 0.0002)
        con_escala = cantidades(escalados, masa, resorte)
        for clave in ("T", "k_con_mef", "k_sin_mef"):
            self.assertAlmostEqual(original[clave].nominal_value, con_escala[clave].nominal_value)
            self.assertAlmostEqual(original[clave].std_dev, con_escala[clave].std_dev)

    def test_a_metros_no_agrega_sigma_de_escala_a_cada_punto(self):
        with tempfile.TemporaryDirectory() as carpeta:
            entrada = Path(carpeta) / "tabla.csv"
            salida = Path(carpeta) / "tabla_m.csv"
            entrada.write_text(
                "t_s,x_px,y_px,sx_px,sy_px\n"
                "0,100,200,2,3\n"
                "1,110,210,2,3\n"
                "2,120,220,2,3\n",
                encoding="utf-8",
            )
            _, _, _, sx, sy = calibracion.a_metros(str(entrada), str(salida), 200.0, 4.0)
        self.assertAlmostEqual(sx[0], 0.01)
        self.assertAlmostEqual(sy[0], 0.015)

    def test_energias_reciben_la_sistematica_de_escala(self):
        x = np.array([0.1, 0.2])
        v = np.array([0.3, 0.4])
        args_energia = (ufloat(6.0, 0.1), ufloat(0.1, 0.001), ufloat(0.0, 0.001))
        sin_escala = energias(x, v, *args_energia)
        con_escala = energias(x, v, *args_energia, corr_escala=ufloat(1.0, 0.05))
        self.assertAlmostEqual(con_escala[0][0].nominal_value, sin_escala[0][0].nominal_value)
        self.assertGreater(con_escala[0][0].std_dev, sin_escala[0][0].std_dev)
        self.assertGreater(con_escala[2][0].std_dev, sin_escala[2][0].std_dev)

    def test_energias_escala_tambien_el_equilibrio(self):
        x = np.array([0.03])
        v = np.array([0.0])
        k = ufloat(6.0, 1e-12)
        m = ufloat(0.1, 1e-12)
        C = ufloat(-0.05, 1e-12)
        corr = ufloat(1.0, 0.02)
        _, Ep, Et = energias(x, v, k, m, C, corr_escala=corr)
        base = 0.5 * 6.0 * (x[0] - C.nominal_value) ** 2
        self.assertAlmostEqual(Ep[0].nominal_value, base)
        self.assertAlmostEqual(Ep[0].std_dev, base * 2 * 0.02)
        self.assertGreater(Et[0].std_dev, 0.0)

    def test_analisis_rechaza_escala_bloqueada(self):
        escala = calibracion.escala_desde_valor(1000.0, 100.0)
        with self.assertRaises(ValueError):
            main.analizar_desde_preanalisis(None, SimpleNamespace(), escala, tempfile.gettempdir(), {})

    def test_k_estatico_derivada_elongacion(self):
        masas = np.array([0.1, 0.2, 0.3, 0.4])
        e = np.array([0.01, 0.02, 0.03, 0.04])
        F = masas * 9.81
        k, _ = np.polyfit(e, F, 1)
        Sxx = np.sum((e - e.mean()) ** 2)
        dk_de = ((F - F.mean()) - 2 * k * (e - e.mean())) / Sxx
        esperado = float(np.sqrt(np.sum((dk_de * 0.001) ** 2)))
        resultado = k_estatico(masas, e, sigma_g=0.0, sigma_elongacion=0.001)
        self.assertAlmostEqual(resultado.std_dev, esperado, delta=1e-12)

    def test_comparacion_crudo_filtrado_propaga_escala(self):
        registro = {
            "x_c": np.array([1.0, 2.0]), "x_f": np.array([1.0, 1.0]),
            "v_c": np.array([3.0, 4.0]), "v_f": np.array([3.0, 3.0]),
            "a_c": np.array([5.0, 6.0]), "a_f": np.array([5.0, 5.0]),
        }
        salida = main.comparar_crudo_filtrado(registro, corr_escala=ufloat(1.0, 0.05))
        for clave in ("RMS x (m)", "RMS v (m/s)", "RMS a (m/s²)"):
            self.assertGreater(salida[clave].std_dev, 0.0)

    def test_no_hay_escalas_experimentales_hardcodeadas_en_codigo(self):
        for nombre in ("calibracion.py", "main.py", "app.py"):
            source = (RAIZ / nombre).read_text(encoding="utf-8")
            self.assertNotIn("2262", source, nombre)
            self.assertNotIn("21.5656", source, nombre)


if __name__ == "__main__":
    unittest.main()
