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
import app  # noqa: E402
import main  # noqa: E402
from ajuste import cantidades, energias, k_estatico  # noqa: E402


class TrazabilidadEntradaTests(unittest.TestCase):
    def test_masa_efectiva_suma_una_sola_vez_la_fraccion_del_resorte(self):
        args = SimpleNamespace(
            masa=0.07524, sigma_masa=0.00001,
            masa_resorte=0.00506, sigma_masa_resorte=0.00001,
        )
        datos = main.json_masa_efectiva(args)
        self.assertAlmostEqual(datos["total_kg"], 0.07524 + 0.00506 / 3.0)
        self.assertAlmostEqual(datos["sigma_total_kg"], np.hypot(0.00001, 0.00001 / 3.0))
        self.assertEqual(datos["formula"], "m_ef = m + m_r/3")

    def test_fps_declarados_no_se_vuelven_verificados_al_confirmarlos(self):
        args = SimpleNamespace(
            masa=0.1, sigma_masa=0.001, masa_resorte=0.01, sigma_masa_resorte=0.001,
            fps_led=None, fps_sigma=0.0, fps_estado="declarado_no_verificado",
            fps_declarados=[{"video": "R2 P3 - 10 oscil.mp4", "fps": 120.0}],
            fps_declarados_confirmados=True, fps_referencia_temporal=None,
        )
        texto = "\n".join(main.lineas_fps_md(args, []))
        self.assertIn("declarado_no_verificado", texto)
        self.assertIn("120.000 fps", texto)
        self.assertIn("no son una medición experimental verificada", texto)
        _, _, corr = main.variables_comunes(args)
        self.assertIsNone(corr)

    def test_fps_verificados_con_referencia_se_reportan(self):
        args = SimpleNamespace(
            fps_led=119.5, fps_sigma=0.2, f_led="LED 60 Hz",
            fps_estado="verificado", fps_declarados=[],
            fps_declarados_confirmados=True, fps_referencia_temporal="LED 60 Hz",
        )
        texto = "\n".join(main.lineas_fps_md(args, []))
        self.assertIn("verificado", texto)
        self.assertIn("119.500 ± 0.200 fps", texto)
        self.assertIn("LED 60 Hz", texto)
        self.assertNotIn("no son una medición experimental verificada", texto)

    def test_entrada_usuario_json_y_markdown_conservan_la_sesion(self):
        escala = calibracion.escala_px_por_m(
            (100, 200), (900, 200), 0.3, sigma_largo_m=0.001,
            sigma_punto_px=1.0, ancho_px=1920, alto_px=1080,
        )
        args = SimpleNamespace(
            masa=0.07524, sigma_masa=0.00001,
            masa_resorte=0.00506, sigma_masa_resorte=0.00001,
            video_metadatos=[{"video": "R2 P3 - 10 oscil.mp4", "fps_declarado": 120.0}],
            puntos_regla=[[100, 200], [900, 200]],
            regla_m=0.3, longitud_unidad="cm", sigma_regla_m=0.001,
            sigma_click_px=1.0, escala_origen="regla marcada con clics",
            fps_declarados=[{"video": "R2 P3 - 10 oscil.mp4", "fps": 120.0}],
            fps_estado="declarado_no_verificado", fps_led=None, fps_sigma=0.0,
            fps_referencia_temporal=None, fps_declarados_confirmados=True,
            masas_estaticas=[0.1, 0.2, 0.3],
            elongaciones=[0.01, 0.02, 0.03],
            usar_sigma_elongacion=True,
            sigma_elongacion_m=0.001,
            tracking_inicial=[{
                "video": "R2 P3 - 10 oscil.mp4",
                "punto_inicial_px": [500, 400],
                "instante_inicial_s": 1.25,
            }],
            k_dinamica_ingresada={"valor": 6.5, "incerteza": 0.1, "unidad": "N/m"},
            confirmaciones={"longitud": True, "masas": True, "fps_declarados": True},
            parametros_procesamiento={"ventana": 11, "eje": "auto"},
        )
        datos = main.json_entrada_usuario(args, escala)
        self.assertEqual(datos["videos"][0]["video"], "R2 P3 - 10 oscil.mp4")
        self.assertEqual(datos["regla"]["puntos_px"], [[100, 200], [900, 200]])
        self.assertEqual(datos["regla"]["unidad_ingresada"], "cm")
        self.assertEqual(datos["regla"]["sigma_clic_px"], 1.0)
        self.assertEqual(datos["escala"]["valor"], escala[0])
        self.assertEqual(datos["fps"]["estado"], "declarado_no_verificado")
        self.assertTrue(datos["confirmaciones"]["masas"])
        self.assertEqual(datos["parametros_procesamiento"]["ventana"], 11)
        self.assertEqual(datos["masas_estaticas"], [0.1, 0.2, 0.3])
        self.assertEqual(datos["elongaciones"], [0.01, 0.02, 0.03])
        self.assertTrue(datos["usar_sigma_elongacion"])
        self.assertEqual(datos["sigma_elongacion_m"], 0.001)
        self.assertEqual(datos["tracking_inicial"][0]["punto_inicial_px"], [500, 400])
        self.assertEqual(datos["tracking_inicial"][0]["instante_inicial_s"], 1.25)
        texto = "\n".join(main.lineas_entrada_usuario_md(args, escala))
        self.assertIn("Datos de entrada del usuario", texto)
        self.assertIn("unidad ingresada: cm", texto)
        self.assertIn("m_ef", texto)
        self.assertIn("declarado_no_verificado", texto)
        self.assertIn("masas [0.1, 0.2, 0.3] kg", texto)
        self.assertIn("punto [500, 400] px", texto)
        self.assertIn("instante 1.25 s", texto)

    def test_resultados_json_incluye_entrada_usuario_y_masa_efectiva(self):
        args = SimpleNamespace(
            masa=0.07524, sigma_masa=0.00001,
            masa_resorte=0.00506, sigma_masa_resorte=0.00001,
            fps_sigma=0.0,
        )
        salida = main.resultados_json([], args, None)
        self.assertIn("entrada_usuario", salida)
        self.assertAlmostEqual(salida["masa_efectiva"]["total_kg"], 0.07524 + 0.00506 / 3.0)

    def test_informe_etiqueta_k_ingresada_no_masa(self):
        args = SimpleNamespace(
            masa=0.07524, sigma_masa=0.00001,
            masa_resorte=0.00506, sigma_masa_resorte=0.00001,
            ventana=11, inicio=None, fin=None, recorte_auto=True,
            escala_origen="regla marcada con clics",
            k_dinamica_ingresada={"valor": 6.5, "incerteza": 0.1, "unidad": "N/m"},
            masas_estaticas=[], elongaciones=[], usar_sigma_elongacion=False,
            sigma_elongacion_m=None, tracking_inicial=[], fps_sigma=0.0,
        )
        escala = calibracion.escala_desde_valor(
            2000.0, 10.0, origen="regla marcada con clics", ancho_px=1920, alto_px=1080
        )
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "informe.md"
            main.escribir_informe([], [], args, escala, None, str(ruta))
            texto = ruta.read_text(encoding="utf-8")
        self.assertIn("Constante elástica k ingresada", texto)
        self.assertNotIn("Masa colgante inferida", texto)
        self.assertIn("N/m", texto)

    def test_informe_se_convierte_a_pdf(self):
        from informe_pdf import informe_pdf_bytes

        datos = informe_pdf_bytes("# Informe\n\n- Masa efectiva **0,012 kg**\n\n| T (s) | k (N/m) |\n|---|---|\n| 0,54 | 23,4 |\n")
        self.assertTrue(datos.startswith(b"%PDF-"))
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "informe.pdf"
            ruta.write_bytes(datos)
            from chatbot.pdf_text import extract_pdf

            texto = "\n".join(pagina.text for pagina in extract_pdf(ruta))
        self.assertIn("Informe", texto)
        self.assertIn("Masa efectiva", texto)
        self.assertIn("23,4", texto)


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


class EtiquetasPersistenciaTests(unittest.TestCase):
    def _escala_etiquetas(self):
        datos = calibracion.longitud_desde_etiquetas(
            55.0, 100.0, "cm", sigma_longitud=0.1
        )
        return calibracion.escala_desde_etiquetas(
            (0, 0), (800, 0), datos, sigma_punto_px=1.0,
            ancho_px=1920, alto_px=1080,
        )

    def test_json_escala_incluye_etiquetas_y_m_por_px(self):
        escala = self._escala_etiquetas()
        salida = main.json_escala(escala, None)
        self.assertEqual(salida["etiquetas_regla"]["etiqueta1"], 55.0)
        self.assertEqual(salida["etiquetas_regla"]["etiqueta2"], 100.0)
        self.assertEqual(salida["etiquetas_regla"]["unidad"], "cm")
        self.assertAlmostEqual(salida["etiquetas_regla"]["diferencia"], 45.0)
        self.assertIn("longitud total", salida["etiquetas_regla"]["sigma_metodo"])
        self.assertIsNotNone(salida["m_por_px"])
        self.assertGreater(salida["sigma_m_por_px"], 0.0)

    def test_informe_calibracion_muestra_etiquetas_y_m_por_px(self):
        escala = self._escala_etiquetas()
        texto = "\n".join(main.lineas_calibracion_md(escala, None))
        self.assertIn("Etiquetas de la regla", texto)
        self.assertIn("55.0 y 100.0 cm", texto)
        self.assertIn("m/px", texto)

    def test_float_opcional_distingue_vacio_invalido_y_finito(self):
        self.assertIsNone(app._float_opcional("  "))
        self.assertEqual(app._float_opcional("12,5"), 12.5)
        for valor in ("abc", "NaN", "inf", "-inf"):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                app._float_opcional(valor)

    def test_cambios_de_datos_de_calibracion_cambian_la_firma(self):
        video = SimpleNamespace(file_id="R2P3", name="video.mp4", size=100, type="video/mp4")
        estado = {
            "videos_experimento": [video],
            "puntos_regla_R2P3": [{"x": 100, "y": 200}, {"x": 900, "y": 200}],
            "longitud_regla_chat_m": 0.3,
            "sigma_longitud_regla_chat_m": 0.001,
            "longitud_unidad_chat": "cm",
            "sigma_click_calibracion_chat": 1.0,
            "usar_referencia_calibracion_chat": True,
            "escala_referencia_chat_texto": "2000",
            "sigma_escala_referencia_chat_texto": "10",
            "etiqueta1_regla_chat_texto": "0",
            "etiqueta2_regla_chat_texto": "30",
            "unidad_etiquetas_regla_chat": "cm",
            "sigma_longitud_modo_chat": "Incerteza de la longitud total",
            "sigma_longitud_total_regla_chat_texto": "0.1",
            "sigma_etiqueta1_regla_chat_texto": "",
            "sigma_etiqueta2_regla_chat_texto": "",
            "etiquetas_regla_chat": None,
        }
        cambios = (
            ("etiqueta1_regla_chat_texto", "1"),
            ("etiqueta2_regla_chat_texto", "31"),
            ("unidad_etiquetas_regla_chat", "mm"),
            ("sigma_longitud_modo_chat", "Incertidumbres por etiqueta"),
            ("sigma_longitud_total_regla_chat_texto", "0.2"),
            ("sigma_etiqueta1_regla_chat_texto", "0.01"),
            ("sigma_etiqueta2_regla_chat_texto", "0.01"),
            ("escala_referencia_chat_texto", "2100"),
            ("sigma_escala_referencia_chat_texto", "11"),
            ("sigma_click_calibracion_chat", 2.0),
            ("puntos_regla_R2P3", [{"x": 101, "y": 200}, {"x": 900, "y": 200}]),
            ("longitud_regla_chat_m", 0.31),
            ("sigma_longitud_regla_chat_m", 0.002),
        )
        with patch.object(app.st, "session_state", estado):
            firma = app._firma_calibracion_datos_chat([video])
            for clave, valor in cambios:
                with self.subTest(cambio=clave):
                    original = estado.get(clave)
                    estado[clave] = valor
                    self.assertNotEqual(firma, app._firma_calibracion_datos_chat([video]))
                    if original is None:
                        estado.pop(clave, None)
                    else:
                        estado[clave] = original
            otro_video = SimpleNamespace(
                file_id="otro", name="otro.mp4", size=200, type="video/mp4"
            )
            self.assertNotEqual(firma, app._firma_calibracion_datos_chat([otro_video]))

    def test_advertencia_de_marcas_se_conserva_sin_duplicarse_en_reportes(self):
        datos = calibracion.longitud_desde_etiquetas(
            0.0, 1.0, "cm", sigma_longitud=0.01
        )
        escala = calibracion.escala_desde_etiquetas(
            (0, 0), (50, 0), datos, sigma_punto_px=1.0,
            ancho_px=1920, alto_px=1080,
        )
        salida_json = main.json_escala(escala, None)
        aviso = escala.metadatos["advertencias_etiquetas"][0]
        self.assertIn(aviso, salida_json["advertencias_etiquetas"])
        markdown = "\n".join(main.lineas_calibracion_md(escala, None))
        self.assertEqual(markdown.count(aviso), 1)

    def test_json_entrada_usuario_incluye_etiquetas(self):
        escala = self._escala_etiquetas()
        args = SimpleNamespace(
            masa=0.075, sigma_masa=0.001,
            masa_resorte=0.005, sigma_masa_resorte=0.001,
            fps_sigma=0.0, longitud_unidad="cm",
        )
        salida = main.json_entrada_usuario(args, escala)
        self.assertIsNotNone(salida["regla"]["etiquetas"])
        self.assertEqual(salida["regla"]["etiquetas"]["unidad"], "cm")
        self.assertEqual(salida["regla"]["etiquetas"]["etiqueta1"], 55.0)

    def test_informe_entrada_usuario_muestra_etiquetas(self):
        escala = self._escala_etiquetas()
        args = SimpleNamespace(
            masa=0.075, sigma_masa=0.001,
            masa_resorte=0.005, sigma_masa_resorte=0.001,
            fps_sigma=0.0, longitud_unidad="cm",
        )
        texto = "\n".join(main.lineas_entrada_usuario_md(args, escala))
        self.assertIn("Etiquetas de la regla", texto)


if __name__ == "__main__":
    unittest.main()
