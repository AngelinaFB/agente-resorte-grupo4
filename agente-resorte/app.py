import base64
import html
import io
import json
import sqlite3
from contextlib import ExitStack
import re
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from types import SimpleNamespace

import streamlit as st

st.set_page_config(page_title="Laboratorio de Resortes", page_icon="R", layout="wide")
with st.spinner("Cargando herramientas del analizador…", show_time=True):
    import cv2
    import numpy as np
    import streamlit.components.v1 as components
    from uncertainties import ufloat

    from calibracion import (efecto_marcas_proximas, escala_desde_etiquetas,
                             escala_px_por_m, longitud_desde_etiquetas)
    from main import (advertencias_comunes, analizar, diagnosticar_trayectoria,
                      preanalizar_video, escribir_informe, resultados_json,
                      variables_comunes)
    from ajuste import k_estatico
    from tracking import trackear

seleccionar_punto_tracking = components.declare_component(
    "selector_punto_tracking",
    path=str(Path(__file__).parent / "selector_punto_tracking"),
)

st.session_state.setdefault("analisis_ocupado", False)
st.session_state.setdefault("tema_interfaz", "claro")

_PALETA_INTERFAZ = {
    "claro": {
        "app-bg": "#f6f7f9",
        "app-surface": "#ffffff",
        "app-surface-2": "#eef1f5",
        "app-fg": "#14171c",
        "app-muted": "#46505c",
        "app-border": "#d9dee6",
        "app-border-strong": "#9aa5b3",
        "app-accent": "#0f5c6b",
        "app-accent-ink": "#ffffff",
        "app-user-bubble": "#e5f3f5",
        "app-user-bubble-ink": "#14373d",
        "app-user-bubble-border": "#c6e0e4",
        "app-ok": "#1f7a4d",
        "app-danger": "#a3342b",
        "background-color": "#f6f7f9",
        "secondary-background-color": "#eef1f5",
        "text-color": "#14171c",
        "border-color": "#d9dee6",
        "primary-color": "#0f5c6b",
    },
    "oscuro": {
        "app-bg": "#000000",
        "app-surface": "#080808",
        "app-surface-2": "#141414",
        "app-fg": "#f2f2f2",
        "app-muted": "#b8b8b8",
        "app-border": "#262626",
        "app-border-strong": "#4a4a4a",
        "app-accent": "#4fd1c5",
        "app-accent-ink": "#001014",
        "app-user-bubble": "#17383c",
        "app-user-bubble-ink": "#edfafa",
        "app-user-bubble-border": "#24575c",
        "app-ok": "#5bd39a",
        "app-danger": "#ff8a80",
        "background-color": "#000000",
        "secondary-background-color": "#141414",
        "text-color": "#f2f2f2",
        "border-color": "#262626",
        "primary-color": "#4fd1c5",
    },
}


def _variables_tema_interfaz(tema):
    paleta = _PALETA_INTERFAZ.get(tema, _PALETA_INTERFAZ["claro"])
    return "\n".join(
        f"--{clave}: {valor} !important;" for clave, valor in paleta.items()
    )


def _estilos_tema_interfaz(tema):
    variables = _variables_tema_interfaz(tema)
    return f"<style>:root, body, .stApp {{{variables}}}</style>"


def _inyectar_tema_interfaz():
    tema = st.session_state.get("tema_interfaz", "claro")
    st.markdown(_estilos_tema_interfaz(tema), unsafe_allow_html=True)


def _seleccionar_tema_interfaz(tema):
    st.session_state["tema_interfaz"] = tema


_inyectar_tema_interfaz()

AVATAR_LABORATORIO = ":material/science:"

BIENVENIDA_CHAT = (
    "Laboratorio de Resortes analiza videos de resortes y responde sobre física mecánica y la "
    "bibliografía de la cátedra. Adjuntá uno o varios videos en el cuadro de mensaje; "
    "después te indico los datos obligatorios y dónde completarlos en el chat o en la "
    "preparación del video."
)


claves_anteriores = {
    "longitud_regla_chat_m": "longitud_regla",
    "sigma_longitud_regla_chat_m": "sigma_longitud_regla_m",
    "masa_chat_analisis_g": "masa_analisis_g",
    "sigma_masa_chat_analisis_g": "sigma_masa_analisis_g",
    "masa_resorte_chat_analisis_g": "masa_resorte_analisis_g",
    "sigma_masa_resorte_chat_analisis_g": "sigma_masa_resorte_analisis_g",
}
for clave, valor_inicial in {
    "mostrar_calibracion_chat": False,
    "etapa_preparacion_chat": "regla",
    "informe_analisis_abierto": False,
    "longitud_regla_chat_m": None,
    "sigma_longitud_regla_chat_m": None,
    "longitud_confirmada_chat": False,
    "longitud_unidad_chat": None,
    "etiqueta1_regla_chat_texto": "",
    "etiqueta2_regla_chat_texto": "",
    "unidad_etiquetas_regla_chat": "cm",
    "sigma_longitud_modo_chat": "Incerteza de la longitud total",
    "sigma_longitud_total_regla_chat_texto": "",
    "sigma_etiqueta1_regla_chat_texto": "",
    "sigma_etiqueta2_regla_chat_texto": "",
    "etiquetas_regla_chat": None,
    "firma_regla_confirmada_chat": None,
    "sigma_click_calibracion_chat": 1.0,
    "usar_referencia_calibracion_chat": False,
    "escala_referencia_chat_texto": "",
    "sigma_escala_referencia_chat_texto": "",
    "confirmar_calibracion_advertencias_chat": False,
    "firma_calibracion_confirmada_chat": None,
    "fps_declarados_chat": [],
    "fps_origen_chat": "declarado_no_verificado",
    "fps_modo_chat": "declarado",
    "fps_declarados_confirmados_chat": False,
    "fps_referencia_insuficiente_chat": False,
    "fps_verificado_valor_chat": 0.0,
    "fps_verificado_sigma_chat": 0.0,
    "fps_verificado_referencia_chat": "",
    "video_metadatos_chat": [],
    "masa_chat_analisis_g": 64.55,
    "sigma_masa_chat_analisis_g": 0.014,
    "masa_resorte_chat_analisis_g": 9.73,
    "sigma_masa_resorte_chat_analisis_g": 0.010,
    "masa_resorte_aproximada_chat": False,
    "masas_confirmadas_chat": False,
    "masa_preparacion_texto": "",
    "sigma_masa_preparacion_texto": "",
    "masa_resorte_preparacion_texto": "",
    "sigma_masa_resorte_preparacion_texto": "",
    "masa_resorte_desconocida_preparacion": False,
    "k_preparacion_texto": "",
    "sigma_k_preparacion_texto": "",
    "masas_preparacion_inicializadas": False,
    "modo_datos_dinamica_chat": None,
    "k_dinamica_chat": None,
    "k_dinamica_ingresada_chat": None,
    "masa_inferida_chat_g": None,
    "masa_origen_chat": None,
    "firma_masa_inferida_chat": None,
}.items():
    clave_anterior = claves_anteriores.get(clave)
    st.session_state.setdefault(
        clave,
        st.session_state.get(clave_anterior, valor_inicial)
        if clave_anterior
        else valor_inicial,
    )


def _float_opcional(valor):
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    try:
        numero = float(str(valor).strip().replace(",", "."))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"'{valor}' no es un número válido") from exc
    if not np.isfinite(numero):
        raise ValueError("el valor debe ser un número finito")
    return numero


def _agregar_mensaje_chat(rol, contenido, **metadatos):
    mensaje = {"role": rol, "content": contenido}
    mensaje.update(metadatos)
    st.session_state.setdefault("conversacion_analisis", []).append(mensaje)


def _actualizar_mensaje_analisis(contenido, estado, acciones=False):
    for mensaje in reversed(st.session_state.get("conversacion_analisis", [])):
        if mensaje.get("tipo") == "analisis_en_curso":
            mensaje["content"] = contenido
            mensaje["tipo"] = estado
            mensaje["acciones_analisis"] = acciones
            return
    _agregar_mensaje_chat(
        "assistant",
        contenido,
        tipo=estado,
        acciones_analisis=acciones,
    )


def _cerrar_selector_ampliado():
    st.session_state.pop("selector_zoom", None)


@st.dialog(
    "Ampliar cuadro",
    width="large",
    on_dismiss=_cerrar_selector_ampliado,
)
def _mostrar_selector_ampliado():
    ampliacion = st.session_state.get("selector_zoom")
    if not ampliacion:
        return

    seleccion = seleccionar_punto_tracking(
        image_data=ampliacion["image_data"],
        image_width=ampliacion["image_width"],
        image_height=ampliacion["image_height"],
        selection_mode=ampliacion["selection_mode"],
        selected_points=ampliacion["selected_points"],
        selected_point=ampliacion["selected_point"],
        display_width=1100,
        tema=st.session_state.get("tema_interfaz", "claro"),
        key=ampliacion["component_key"],
    )
    clave_estado = ampliacion["state_key"]
    if ampliacion["selection_mode"] == "two_points":
        if seleccion is not None:
            es_valida = (
                isinstance(seleccion, list)
                and len(seleccion) <= 2
                and all(
                    isinstance(punto, dict)
                    and isinstance(punto.get("x"), int)
                    and isinstance(punto.get("y"), int)
                    and 0 <= punto["x"] < ampliacion["image_width"]
                    and 0 <= punto["y"] < ampliacion["image_height"]
                    for punto in seleccion
                )
            )
            if es_valida:
                st.session_state[clave_estado] = seleccion
            else:
                st.session_state.pop(clave_estado, None)
                st.warning("No pude guardar las marcas de la regla; volvé a seleccionarlas.")
        ampliacion["selected_points"] = st.session_state.get(clave_estado, [])
    else:
        if isinstance(seleccion, dict):
            try:
                x = int(seleccion["x"])
                y = int(seleccion["y"])
            except (KeyError, TypeError, ValueError):
                st.session_state.pop(clave_estado, None)
                st.warning("No pude guardar el punto de tracking; volvé a seleccionarlo.")
            else:
                if 0 <= x < ampliacion["image_width"] and 0 <= y < ampliacion["image_height"]:
                    st.session_state[clave_estado] = {"x": x, "y": y}
                else:
                    st.session_state.pop(clave_estado, None)
                    st.warning("El punto quedó fuera del cuadro; volvé a seleccionarlo.")
        elif seleccion is not None:
            st.session_state.pop(clave_estado, None)
            st.warning("No pude guardar el punto de tracking; volvé a seleccionarlo.")
        ampliacion["selected_point"] = st.session_state.get(clave_estado)

    st.session_state["selector_zoom"] = ampliacion
    if st.button("Listo", type="primary", key="cerrar_selector_ampliado"):
        st.session_state.pop("selector_zoom", None)
        st.rerun()


def _limpiar_estado_videos_chat(videos_anteriores=()):
    """Descarta resultados y datos ligados a los videos que se reemplazan."""
    for mensaje in st.session_state.get("conversacion_analisis", []):
        mensaje.pop("acciones_analisis", None)
        mensaje.pop("acciones_preparacion", None)
        mensaje.pop("imagenes", None)
        mensaje.pop("firma_analisis", None)
    for video in videos_anteriores or []:
        for prefijo in (
            "puntos_regla_", "punto_tracking_", "instante_punto_",
        ):
            st.session_state.pop(f"{prefijo}{video.file_id}", None)
    for clave in (
        "vista_tracking", "trayectorias_chat", "diagnosticos_chat",
        "clave_diagnosticos_chat", "ultimo_analisis", "error_analisis",
        "indice_video_tracking", "paso_datos_chat", "etapa_preparacion_chat",
        "masas_confirmadas_chat",
        "longitud_confirmada_chat", "modo_datos_dinamica_chat", "k_dinamica_chat",
        "masa_origen_chat", "k_dinamica_ingresada_chat", "masa_inferida_chat_g",
        "masa_resorte_aproximada_chat", "firma_masas_chat",
        "masa_preparacion_texto", "sigma_masa_preparacion_texto",
        "masa_resorte_preparacion_texto", "sigma_masa_resorte_preparacion_texto",
        "masa_resorte_desconocida_preparacion", "k_preparacion_texto",
        "sigma_k_preparacion_texto", "masas_preparacion_inicializadas",
        "firma_regla_confirmada_chat", "firma_masa_inferida_chat",
        "confirmar_calibracion_advertencias_chat", "firma_calibracion_confirmada_chat",
        "longitud_unidad_chat", "fps_origen_chat", "fps_modo_chat",
        "fuente_fps_preparacion", "fps_declarados_confirmados_chat",
        "etiqueta1_regla_chat_texto", "etiqueta2_regla_chat_texto",
        "sigma_longitud_total_regla_chat_texto", "sigma_etiqueta1_regla_chat_texto",
        "sigma_etiqueta2_regla_chat_texto", "etiquetas_regla_chat",
        "fps_referencia_insuficiente_chat", "fps_verificado_valor_chat", "fps_verificado_sigma_chat",
        "fps_verificado_referencia_chat", "video_metadatos_chat",
        "usar_referencia_calibracion_chat",
        "escala_referencia_chat_texto", "sigma_escala_referencia_chat_texto",
        "mostrar_calibracion_chat",
        "informe_analisis_abierto",
        "selector_zoom",
    ):
        st.session_state.pop(clave, None)
    st.session_state["longitud_regla_chat_m"] = None
    st.session_state["sigma_longitud_regla_chat_m"] = None
    st.session_state["longitud_unidad_chat"] = None
    st.session_state["unidad_etiquetas_regla_chat"] = "cm"
    st.session_state["sigma_longitud_modo_chat"] = "Incerteza de la longitud total"
    st.session_state["sigma_click_calibracion_chat"] = 1.0
    st.session_state["fps_declarados_chat"] = []
    st.session_state["fps_origen_chat"] = "declarado_no_verificado"
    st.session_state["fps_modo_chat"] = "declarado"
    st.session_state["fps_declarados_confirmados_chat"] = False
    st.session_state["fps_referencia_insuficiente_chat"] = False
    st.session_state["fps_verificado_valor_chat"] = 0.0
    st.session_state["fps_verificado_sigma_chat"] = 0.0
    st.session_state["fps_verificado_referencia_chat"] = ""
    st.session_state["video_metadatos_chat"] = []
    st.session_state["usar_referencia_calibracion_chat"] = False
    st.session_state["escala_referencia_chat_texto"] = ""
    st.session_state["sigma_escala_referencia_chat_texto"] = ""
    st.session_state["confirmar_calibracion_advertencias_chat"] = False
    st.session_state["masa_chat_analisis_g"] = 64.55
    st.session_state["sigma_masa_chat_analisis_g"] = 0.014
    st.session_state["masa_resorte_chat_analisis_g"] = 9.73
    st.session_state["sigma_masa_resorte_chat_analisis_g"] = 0.010
    st.session_state["analisis_ocupado"] = False


def _indice_preguntas_chat(conversacion):
    enlaces = []
    numero = 0
    for indice, mensaje in enumerate(conversacion):
        if mensaje.get("role") != "user":
            continue
        numero += 1
        vista_previa = " ".join(str(mensaje.get("content", "")).split())[:100]
        titulo = html.escape(vista_previa, quote=True)
        enlaces.append(
            f'<a href="#pregunta-chat-{indice}" title="{titulo}" '
            f'aria-label="Ir a la pregunta {numero}">{numero}</a>'
        )
    if not enlaces:
        return ""
    return (
        '<nav class="chat-question-index" aria-label="Historial del chat">'
        '<span class="chat-question-index-title" title="Historial del chat" aria-hidden="true">'
        '<svg class="chat-history-icon" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M3 12a9 9 0 1 0 2.64-6.36L3 8.29V3H1v9h9v-2H4.71l2.34-2.34A7 7 0 1 1 5 12H3Z"/>'
        '<path d="M11 7h2v5.2l3.5 2.1-1 1.65-4.5-2.7V7Z"/>'
        '</svg></span>'
        '<div class="chat-question-index-items">'
        + "".join(enlaces)
        + "</div></nav>"
    )


def _medida_para_chat(valor):
    if not isinstance(valor, dict) or "valor" not in valor:
        return "sin dato"
    texto = f"{valor['valor']:.5g}"
    if "incerteza" in valor:
        texto += f" ± {valor['incerteza']:.2g}"
    return f"{texto} {valor.get('unidad', '')}".strip()


def _resumen_analisis_chat(analisis):
    datos = (analisis.get("resultados") or {}).get("videos") or []
    if not datos:
        return "No pude analizar ninguno de los videos. Revisá el informe y los avisos de abajo."
    lineas = ["**Análisis terminado:**"]
    for video in datos:
        resultado = video.get("resultados") or {}
        estado = video.get("estado", "sin estado")
        lineas.append(
            f"- **{video.get('video', 'Video')}** ({estado}): "
            f"T {_medida_para_chat(resultado.get('periodo'))}, "
            f"ω {_medida_para_chat(resultado.get('frecuencia_angular'))}, "
            f"γ {_medida_para_chat(resultado.get('amortiguamiento'))}, "
            f"k {_medida_para_chat(resultado.get('constante_elastica_con_masa_efectiva'))}, "
            f"amplitud {_medida_para_chat(resultado.get('amplitud'))}."
        )
    for nombre, error in analisis.get("fallidos", []):
        lineas.append(f"- **{nombre}:** no se pudo analizar ({error}).")
    lineas.append(
        "Los botones de abajo permiten descargar el informe, el JSON y el ZIP. "
        "Puedo responder consultas puntuales sobre los resultados, por ejemplo: "
        "**¿Cuál fue el período del Video 1?**, **¿qué valor de k dio el análisis?** "
        "o **¿qué energía cinética se obtuvo?**"
    )
    return "\n".join(lineas)


def _mensaje_videos_recibidos_chat(archivos):
    nombres = ", ".join(f"**{archivo.name}**" for archivo in archivos)
    return (
        f"Recibí {len(archivos)} video(s): {nombres}.\n\n"
        "Vamos paso a paso. Primero, medí la distancia entre dos marcas de la regla, "
        "decime su longitud real con incerteza (por ejemplo, **30 ± 0,1 cm**) y marcá "
        "ambos extremos en **Abrir preparación del video**. Después configuramos el "
        "seguimiento; más adelante elegís ingresar las masas o una `k` medida y "
        "confirmás los FPS. El chat te va guiando en cada etapa."
    )


def _preparar_analisis_chat(videos_actuales):
    """Devuelve un mensaje si falta algún requisito; si no, encola el análisis."""
    pendientes = _pendientes_analisis_chat(videos_actuales)
    if pendientes:
        faltantes = "\n".join(f"- {pendiente.capitalize()}" for pendiente in pendientes)
        st.session_state["mostrar_calibracion_chat"] = True
        etapa = _primera_etapa_preparacion_pendiente(videos_actuales)
        st.session_state["etapa_preparacion_chat"] = etapa
        if etapa == "regla":
            st.session_state["paso_datos_chat"] = "regla"
        elif etapa == "datos" and not st.session_state.get("modo_datos_dinamica_chat"):
            st.session_state["paso_datos_chat"] = "fuente_dinamica"
        return (
            "Anoté los datos. Todavía falta completar antes de analizar:\n"
            f"{faltantes}\n\nCompletalos y después escribí **analizar**."
        )
    st.session_state["analisis_ocupado"] = True
    return None


def _leer_medida_chat(mensaje):
    """Lee un valor en g (o kg) y una incertidumbre opcional tras el mensaje."""
    numeros = re.findall(r"(?<![\w.])[+-]?\d+(?:[.,]\d+)?", mensaje)
    if not numeros:
        return None
    valores = [float(valor.replace(",", ".")) for valor in numeros[:2]]
    unidad = "kg" if re.search(r"\bkg\b", mensaje, re.IGNORECASE) else "g"
    factor = 1000.0 if unidad == "kg" else 1.0
    return valores[0] * factor, (valores[1] * factor if len(valores) > 1 else None)


def _leer_longitud_chat(mensaje):
    partes = re.split(r"\s*(?:±|\+/-|\+\-)\s*", mensaje, maxsplit=1)
    numeros_valor = re.findall(r"[+-]?\d+(?:[.,]\d+)?", partes[0])
    if not numeros_valor:
        return None
    unidades = {
        unidad.lower()
        for unidad in re.findall(r"(?<![A-Za-z])(mm|cm|m)(?![A-Za-z])", mensaje, re.IGNORECASE)
    }
    if len(unidades) != 1:
        return None
    unidad = unidades.pop()
    factor = {"mm": 0.001, "cm": 0.01, "m": 1.0}[unidad]
    valor = float(numeros_valor[0].replace(",", "."))
    valor_m = valor * factor
    sigma_m = None
    if len(partes) == 2:
        numeros_sigma = re.findall(r"[+-]?\d+(?:[.,]\d+)?", partes[1])
        if not numeros_sigma:
            return None
        sigma_m = float(numeros_sigma[0].replace(",", ".")) * factor
    return valor_m, sigma_m, unidad


def _leer_constante_chat(mensaje):
    numeros = re.findall(r"(?<![\w.])[+-]?\d+(?:[.,]\d+)?", mensaje)
    if len(numeros) < 2:
        return None
    valores = [float(valor.replace(",", ".")) for valor in numeros[:2]]
    return valores[0], valores[1]


def _inferir_masa_colgante_chat(k_n_m, sigma_k, masa_resorte_g, sigma_resorte_g, diagnosticos):
    ajustes = [dato for dato in diagnosticos if dato.get("estado") != "invalido"]
    if not ajustes:
        raise ValueError("No hay ajustes válidos para inferir la masa desde k.")
    k = ufloat(k_n_m, sigma_k)
    masa_resorte = ufloat(masa_resorte_g / 1000.0, sigma_resorte_g / 1000.0)
    masas_estimadas = [
        k / (dato["omega"] ** 2 + dato["gamma"] ** 2) - masa_resorte / 3.0
        for dato in ajustes
    ]
    if any(masa.n <= 0 for masa in masas_estimadas):
        raise ValueError(
            "La k ingresada no es compatible con una masa colgante positiva para todos los videos válidos."
        )
    promedio = sum(masas_estimadas) / len(masas_estimadas)
    dispersion = (
        float(np.std([masa.n for masa in masas_estimadas], ddof=1) / np.sqrt(len(masas_estimadas)))
        if len(masas_estimadas) > 1 else 0.0
    )
    estimacion = ufloat(promedio.n, float(np.hypot(promedio.s, dispersion)))
    return estimacion


def _guardar_masa_inferida_desde_k_chat(
    k_n_m, sigma_k, masa_resorte_g, sigma_resorte_g, estimacion, videos_actuales
):
    st.session_state["masa_chat_analisis_g"] = estimacion.n * 1000.0
    st.session_state["sigma_masa_chat_analisis_g"] = estimacion.s * 1000.0
    st.session_state["masa_inferida_chat_g"] = (
        estimacion.n * 1000.0,
        estimacion.s * 1000.0,
    )
    st.session_state["masa_origen_chat"] = "inferida desde k dinámica medida"
    st.session_state["firma_masa_inferida_chat"] = _firma_ajuste_chat(videos_actuales)
    st.session_state["k_dinamica_chat"] = (k_n_m, sigma_k)
    st.session_state["k_dinamica_ingresada_chat"] = {
        "valor": k_n_m,
        "incerteza": sigma_k,
        "unidad": "N/m",
    }
    st.session_state["masa_resorte_chat_analisis_g"] = masa_resorte_g
    st.session_state["sigma_masa_resorte_chat_analisis_g"] = sigma_resorte_g


def _firma_ajuste_chat(videos_actuales):
    metodo = st.session_state.get("metodo_tracking", "Punto marcado · flujo óptico")
    return (
        tuple(_clave_tracking_chat(video, metodo) for video in videos_actuales),
        st.session_state.get("eje_analisis", "auto"),
        int(st.session_state.get("ventana_analisis", 11)),
    )


def _estado_preparacion_chat(videos_actuales):
    """Devuelve los requisitos de análisis que aún no están listos en la interfaz."""
    pendientes = []
    if not videos_actuales:
        return ["Adjuntá al menos un video en el cuadro de mensaje."]

    puntos_regla = st.session_state.get(
        f"puntos_regla_{videos_actuales[0].file_id}", []
    )
    if len(puntos_regla) != 2:
        pendientes.append("marcá los dos extremos de la regla en el cuadro de referencia")
    metodo = st.session_state.get("metodo_tracking", "Punto marcado · flujo óptico")
    if metodo == "Punto marcado · flujo óptico":
        faltan_puntos = [
            video.name for video in videos_actuales
            if not isinstance(st.session_state.get(f"punto_tracking_{video.file_id}"), dict)
        ]
        if faltan_puntos:
            pendientes.append(
                "marcá la masa en cada video: " + ", ".join(faltan_puntos)
            )
    return pendientes


def _firma_datos(datos):
    return json.dumps(datos, sort_keys=True, default=str, ensure_ascii=False)


def _videos_chat(videos=None):
    return list(videos if videos is not None else (st.session_state.get("videos_experimento") or []))


def _identidad_videos_chat(videos=None):
    return [
        {
            "file_id": getattr(video, "file_id", None),
            "name": getattr(video, "name", None),
            "size": getattr(video, "size", None),
            "type": getattr(video, "type", None),
        }
        for video in _videos_chat(videos)
    ]


def _puntos_regla_chat(videos=None):
    videos_actuales = _videos_chat(videos)
    if not videos_actuales:
        return []
    guardados = st.session_state.get(f"puntos_regla_{videos_actuales[0].file_id}", []) or []
    puntos = []
    for punto in guardados:
        if isinstance(punto, dict):
            puntos.append([punto.get("x"), punto.get("y")])
        elif isinstance(punto, (list, tuple)) and len(punto) >= 2:
            puntos.append([punto[0], punto[1]])
    return puntos


def _datos_calibracion_chat(videos=None):
    usa_referencia = bool(st.session_state.get("usar_referencia_calibracion_chat", False))
    escala_ref = _float_opcional(st.session_state.get("escala_referencia_chat_texto")) if usa_referencia else None
    sigma_ref = _float_opcional(st.session_state.get("sigma_escala_referencia_chat_texto")) if usa_referencia else None
    return {
        "videos": _identidad_videos_chat(videos),
        "puntos_regla": _puntos_regla_chat(videos),
        "longitud_regla_m": _float_opcional(st.session_state.get("longitud_regla_chat_m")),
        "longitud_unidad": st.session_state.get("longitud_unidad_chat"),
        "etiquetas_regla": st.session_state.get("etiquetas_regla_chat"),
        "entrada_etiquetas": {
            clave: st.session_state.get(clave)
            for clave in (
                "etiqueta1_regla_chat_texto", "etiqueta2_regla_chat_texto",
                "unidad_etiquetas_regla_chat", "sigma_longitud_modo_chat",
                "sigma_longitud_total_regla_chat_texto",
                "sigma_etiqueta1_regla_chat_texto", "sigma_etiqueta2_regla_chat_texto",
            )
        },
        "sigma_longitud_m": _float_opcional(st.session_state.get("sigma_longitud_regla_chat_m")),
        "sigma_click_px": _float_opcional(st.session_state.get("sigma_click_calibracion_chat", 1.0)),
        "escala_referencia_px_por_m": escala_ref,
        "sigma_escala_referencia_px_por_m": sigma_ref,
    }


def _pendientes_calibracion_chat(videos=None):
    datos = _datos_calibracion_chat(videos)
    pendientes = []
    if not datos["longitud_regla_m"] or datos["longitud_regla_m"] <= 0:
        pendientes.append("indicá una longitud real positiva entre las marcas de la regla")
    if not datos["sigma_longitud_m"] or datos["sigma_longitud_m"] <= 0:
        pendientes.append("indicá la incerteza de la longitud de la regla")
    if not datos["sigma_click_px"] or datos["sigma_click_px"] <= 0:
        pendientes.append("indicá la incerteza del marcado de la regla en píxeles")
    if datos["escala_referencia_px_por_m"] is not None:
        if datos["escala_referencia_px_por_m"] <= 0:
            pendientes.append("corregí la escala externa de referencia")
        if not datos["sigma_escala_referencia_px_por_m"] or datos["sigma_escala_referencia_px_por_m"] <= 0:
            pendientes.append("indicá la incerteza de la escala externa de referencia")
    return pendientes


def _pendientes_masas_chat():
    pendientes = []
    origen = st.session_state.get("masa_origen_chat")
    masa = _float_opcional(st.session_state.get("masa_chat_analisis_g"))
    sigma_masa = _float_opcional(st.session_state.get("sigma_masa_chat_analisis_g"))
    masa_resorte = _float_opcional(st.session_state.get("masa_resorte_chat_analisis_g"))
    sigma_resorte = _float_opcional(st.session_state.get("sigma_masa_resorte_chat_analisis_g"))
    if origen == "inferida desde k dinámica medida":
        k_datos = st.session_state.get("k_dinamica_ingresada_chat")
        k_valor = _float_opcional(k_datos.get("valor")) if k_datos else None
        sigma_k = _float_opcional(k_datos.get("incerteza")) if k_datos else None
        if (
            k_valor is None
            or k_valor <= 0
            or sigma_k is None
            or sigma_k < 0
            or not st.session_state.get("masa_inferida_chat_g")
        ):
            pendientes.append("completá la k dinámica con su incerteza para inferir la masa")
    elif masa is None or masa <= 0:
        pendientes.append("indicá la masa colgante")
    if sigma_masa is None or sigma_masa < 0:
        pendientes.append("indicá la incerteza de la masa colgante")
    if masa_resorte is None or masa_resorte < 0:
        pendientes.append("indicá la masa del resorte o la aproximación a cero")
    if sigma_resorte is None or sigma_resorte < 0:
        pendientes.append("indicá la incerteza de la masa del resorte")
    return pendientes


def _validar_masas_preparacion(
    masa_texto,
    sigma_masa_texto,
    masa_resorte_texto,
    sigma_masa_resorte_texto,
    masa_resorte_desconocida=False,
):
    masa = _float_opcional(masa_texto)
    sigma_masa = _float_opcional(sigma_masa_texto)
    if masa is None or masa <= 0:
        raise ValueError("ingresá una masa colgante positiva en gramos")
    if sigma_masa is None or sigma_masa < 0:
        raise ValueError("ingresá la incertidumbre de la masa colgante en gramos")

    if masa_resorte_desconocida:
        masa_resorte = 0.0
        sigma_masa_resorte = 0.0
    else:
        masa_resorte = _float_opcional(masa_resorte_texto)
        sigma_masa_resorte = _float_opcional(sigma_masa_resorte_texto)
        if masa_resorte is None or masa_resorte < 0:
            raise ValueError(
                "ingresá la masa del resorte en gramos o marcá que la desconocés"
            )
        if sigma_masa_resorte is None or sigma_masa_resorte < 0:
            raise ValueError("ingresá la incertidumbre de la masa del resorte en gramos")

    return {
        "masa_g": masa,
        "sigma_masa_g": sigma_masa,
        "masa_resorte_g": masa_resorte,
        "sigma_masa_resorte_g": sigma_masa_resorte,
    }


def _validar_k_preparacion(
    k_texto,
    sigma_k_texto,
    masa_resorte_texto,
    sigma_masa_resorte_texto,
    masa_resorte_desconocida=False,
):
    k = _float_opcional(k_texto)
    sigma_k = _float_opcional(sigma_k_texto)
    if k is None or k <= 0:
        raise ValueError("ingresá una constante k positiva en N/m")
    if sigma_k is None or sigma_k < 0:
        raise ValueError("ingresá la incertidumbre de k en N/m")

    if masa_resorte_desconocida:
        masa_resorte = 0.0
        sigma_masa_resorte = 0.0
    else:
        masa_resorte = _float_opcional(masa_resorte_texto)
        sigma_masa_resorte = _float_opcional(sigma_masa_resorte_texto)
        if masa_resorte is None or masa_resorte < 0:
            raise ValueError(
                "ingresá la masa del resorte en gramos o marcá que la desconocés"
            )
        if sigma_masa_resorte is None or sigma_masa_resorte < 0:
            raise ValueError("ingresá la incertidumbre de la masa del resorte en gramos")

    return {
        "k_n_m": k,
        "sigma_k_n_m": sigma_k,
        "masa_resorte_g": masa_resorte,
        "sigma_masa_resorte_g": sigma_masa_resorte,
    }


def _guardar_datos_dinamicos_preparacion(videos):
    modo = st.session_state.get("modo_datos_dinamica_chat")
    st.session_state["masas_confirmadas_chat"] = False

    if modo == "masa":
        try:
            datos = _validar_masas_preparacion(
                st.session_state["masa_preparacion_texto"],
                st.session_state["sigma_masa_preparacion_texto"],
                st.session_state["masa_resorte_preparacion_texto"],
                st.session_state["sigma_masa_resorte_preparacion_texto"],
                masa_resorte_desconocida=st.session_state.get(
                    "masa_resorte_desconocida_preparacion", False
                ),
            )
        except ValueError as exc:
            return str(exc)

        st.session_state["masa_chat_analisis_g"] = datos["masa_g"]
        st.session_state["sigma_masa_chat_analisis_g"] = datos["sigma_masa_g"]
        st.session_state["masa_resorte_chat_analisis_g"] = datos["masa_resorte_g"]
        st.session_state["sigma_masa_resorte_chat_analisis_g"] = (
            datos["sigma_masa_resorte_g"]
        )
        st.session_state["masa_resorte_aproximada_chat"] = (
            st.session_state.get("masa_resorte_desconocida_preparacion", False)
        )
        st.session_state["masa_origen_chat"] = "ingresada en preparación"
        st.session_state.pop("k_dinamica_chat", None)
        st.session_state.pop("k_dinamica_ingresada_chat", None)
        st.session_state.pop("masa_inferida_chat_g", None)
        st.session_state.pop("firma_masa_inferida_chat", None)
    elif modo == "k":
        try:
            datos = _validar_k_preparacion(
                st.session_state["k_preparacion_texto"],
                st.session_state["sigma_k_preparacion_texto"],
                st.session_state["masa_resorte_preparacion_texto"],
                st.session_state["sigma_masa_resorte_preparacion_texto"],
                masa_resorte_desconocida=st.session_state.get(
                    "masa_resorte_desconocida_preparacion", False
                ),
            )
        except ValueError as exc:
            return str(exc)

        diagnosticos, errores_tracking = _obtener_diagnosticos_chat(videos)
        if errores_tracking:
            return (
                "No pude analizar el seguimiento para estimar la masa: "
                + "; ".join(errores_tracking)
            )
        try:
            masa_inferida = _inferir_masa_colgante_chat(
                datos["k_n_m"],
                datos["sigma_k_n_m"],
                datos["masa_resorte_g"],
                datos["sigma_masa_resorte_g"],
                diagnosticos,
            )
        except ValueError as exc:
            return f"No pude estimar una masa colgante válida: {exc}"

        _guardar_masa_inferida_desde_k_chat(
            datos["k_n_m"],
            datos["sigma_k_n_m"],
            datos["masa_resorte_g"],
            datos["sigma_masa_resorte_g"],
            masa_inferida,
            videos,
        )
        st.session_state["masa_resorte_aproximada_chat"] = (
            st.session_state.get("masa_resorte_desconocida_preparacion", False)
        )
    else:
        return "Elegí si vas a ingresar las masas o una k medida."

    st.session_state["masas_confirmadas_chat"] = True
    st.session_state["paso_datos_chat"] = None
    return None


def _firma_calibracion_datos_chat(videos=None):
    return _firma_datos(_datos_calibracion_chat(videos))


def _construir_escala(p1, p2, regla_m, sigma_regla_m, sigma_click,
                      ancho_px, alto_px, confirmar, escala_ref, sigma_ref):
    """Escala desde etiquetas de la regla si están; si no, desde la longitud dada."""
    datos_etiquetas = st.session_state.get("etiquetas_regla_chat")
    if datos_etiquetas:
        return escala_desde_etiquetas(
            p1, p2, datos_etiquetas, sigma_punto_px=sigma_click,
            ancho_px=ancho_px, alto_px=alto_px,
            confirmar_advertencias=confirmar,
            escala_referencia=escala_ref, sigma_referencia=sigma_ref,
        )
    return escala_px_por_m(
        p1, p2, regla_m, sigma_largo_m=sigma_regla_m,
        sigma_punto_px=sigma_click,
        ancho_px=ancho_px, alto_px=alto_px,
        confirmar_advertencias=confirmar,
        escala_referencia=escala_ref, sigma_referencia=sigma_ref,
    )


def _datos_fps_chat():
    return {
        "declarados": st.session_state.get("fps_declarados_chat") or [],
        "origen": st.session_state.get("fps_origen_chat", "declarado_no_verificado"),
        "verificado_valor": _float_opcional(st.session_state.get("fps_verificado_valor_chat")),
        "verificado_sigma": _float_opcional(st.session_state.get("fps_verificado_sigma_chat")),
        "verificado_referencia": st.session_state.get("fps_verificado_referencia_chat"),
        "declarados_confirmados": bool(st.session_state.get("fps_declarados_confirmados_chat", False)),
        "referencia_insuficiente": bool(st.session_state.get("fps_referencia_insuficiente_chat", False)),
    }


def _aplicar_modo_fps_chat(modo):
    anterior = st.session_state.get("fps_modo_chat")
    if anterior is None:
        anterior = (
            "verificado"
            if st.session_state.get("fps_origen_chat") == "verificado_con_referencia"
            else "declarado"
        )
    if anterior != modo:
        st.session_state["fps_declarados_confirmados_chat"] = False
        st.session_state["fps_verificado_valor_chat"] = 0.0
        st.session_state["fps_verificado_sigma_chat"] = 0.0
        st.session_state["fps_verificado_referencia_chat"] = ""
        st.session_state["fps_referencia_insuficiente_chat"] = False
        st.session_state["fps_origen_chat"] = "declarado_no_verificado"
    st.session_state["fps_modo_chat"] = modo


def _pendientes_fps_chat():
    datos = _datos_fps_chat()
    declarados = datos["declarados"] or []
    if not declarados or any(not item.get("fps") for item in declarados):
        return ["confirmá los FPS declarados o ingresá FPS verificados con referencia temporal"]
    if st.session_state.get("fps_referencia_insuficiente_chat", False):
        return ["completá la referencia temporal de los FPS o confirmalos como declarados no verificados"]
    if datos["origen"] == "verificado_con_referencia":
        pendientes = []
        if not datos["verificado_valor"] or datos["verificado_valor"] <= 0:
            pendientes.append("ingresá un FPS verificado positivo")
        if not datos["verificado_sigma"] or datos["verificado_sigma"] <= 0:
            pendientes.append("ingresá la incertidumbre del FPS verificado")
        if not (datos["verificado_referencia"] or "").strip():
            pendientes.append("describí la referencia temporal usada")
        return pendientes
    if not datos["declarados_confirmados"]:
        return ["confirmá que los FPS son declarados por el video y no verificados"]
    return []


ETAPAS_PREPARACION_CHAT = (
    "regla",
    "seguimiento",
    "datos",
    "fps",
    "confirmacion",
)

TITULOS_ETAPAS_PREPARACION_CHAT = {
    "regla": "Medí la regla",
    "seguimiento": "Configurá el seguimiento",
    "datos": "Ingresá masa o k",
    "fps": "Confirmá los FPS",
    "confirmacion": "Revisá y analizá",
}

MENSAJES_AVANCE_PREPARACION_CHAT = {
    "seguimiento": (
        "La regla quedó confirmada. Ahora elegí el seguimiento: marcá la masa en cada "
        "video o usá MOG2. Abrí el panel para configurar este paso.",
        "Configurar seguimiento",
    ),
    "datos": (
        "El seguimiento quedó configurado. Elegí si vas a ingresar las masas o una k "
        "medida; se abrirá el formulario correspondiente.",
        "Ingresar datos",
    ),
    "fps": (
        "Los datos del experimento quedaron guardados. Ahora confirmá los FPS en el "
        "panel de preparación.",
        "Confirmar FPS",
    ),
    "confirmacion": (
        "Las cuatro etapas están completas. Revisá el resumen final y confirmá el "
        "análisis en el panel.",
        "Revisar preparación",
    ),
}


def _pendientes_etapa_preparacion_chat(etapa, videos=None):
    videos_actuales = _videos_chat(videos)
    if etapa == "regla":
        pendientes = []
        if not videos_actuales:
            return ["adjuntá al menos un video"]
        if len(_puntos_regla_chat(videos_actuales)) != 2:
            pendientes.append("marcá los dos extremos de la regla")
        firma_actual = _firma_calibracion_datos_chat(videos_actuales)
        if (
            not st.session_state.get("longitud_confirmada_chat", False)
            or st.session_state.get("firma_regla_confirmada_chat") != firma_actual
        ):
            pendientes.append(
                "indicá y confirmá la longitud real de la regla con su incertidumbre"
            )
        for pendiente in _pendientes_calibracion_chat(videos_actuales):
            if pendiente not in pendientes:
                pendientes.append(pendiente)
        return pendientes

    if etapa == "seguimiento":
        if not videos_actuales:
            return ["adjuntá al menos un video"]
        pendientes_regla = _pendientes_etapa_preparacion_chat(
            "regla", videos_actuales
        )
        if pendientes_regla:
            return [
                f"completá primero la etapa «{TITULOS_ETAPAS_PREPARACION_CHAT['regla']}»"
            ]
        metodo = st.session_state.get(
            "metodo_tracking", "Punto marcado · flujo óptico"
        )
        if metodo not in (
            "Punto marcado · flujo óptico",
            "MOG2 · detección de movimiento",
        ):
            return ["elegí el método de seguimiento"]
        if metodo == "Punto marcado · flujo óptico":
            faltan_puntos = [
                video.name for video in videos_actuales
                if not isinstance(
                    st.session_state.get(f"punto_tracking_{video.file_id}"), dict
                )
            ]
            if faltan_puntos:
                return ["marcá la masa en cada video: " + ", ".join(faltan_puntos)]
        return []

    if etapa == "datos":
        for etapa_previa in ("regla", "seguimiento"):
            if _pendientes_etapa_preparacion_chat(etapa_previa, videos_actuales):
                return [
                    "completá primero la etapa "
                    f"«{TITULOS_ETAPAS_PREPARACION_CHAT[etapa_previa]}»"
                ]
        modo = st.session_state.get("modo_datos_dinamica_chat")
        if modo not in ("masa", "k"):
            return ["elegí el formulario para ingresar las masas o una k medida"]
        if not st.session_state.get("masas_confirmadas_chat", False):
            if modo == "masa":
                return ["completá las masas y continuá"]
            return ["completá k y la masa del resorte, y continuá"]
        return _pendientes_masas_chat()

    if etapa == "fps":
        for etapa_previa in ("regla", "seguimiento", "datos"):
            if _pendientes_etapa_preparacion_chat(etapa_previa, videos_actuales):
                return [
                    "completá primero la etapa "
                    f"«{TITULOS_ETAPAS_PREPARACION_CHAT[etapa_previa]}»"
                ]
        return _pendientes_fps_chat()

    return []


def _primera_etapa_preparacion_pendiente(videos=None):
    for etapa in ETAPAS_PREPARACION_CHAT[:-1]:
        if _pendientes_etapa_preparacion_chat(etapa, videos):
            return etapa
    return "confirmacion"


def _seleccionar_modo_dinamica_preparacion(modo):
    if modo not in ("masa", "k"):
        raise ValueError("El modo de ingreso debe ser masa o k.")
    anterior = st.session_state.get("modo_datos_dinamica_chat")
    if anterior != modo:
        st.session_state["masas_confirmadas_chat"] = False
        st.session_state.pop("masa_origen_chat", None)
        st.session_state.pop("masa_inferida_chat_g", None)
        st.session_state.pop("firma_masa_inferida_chat", None)
        st.session_state.pop("k_dinamica_chat", None)
        st.session_state.pop("k_dinamica_ingresada_chat", None)
    st.session_state["modo_datos_dinamica_chat"] = modo
    st.session_state["paso_datos_chat"] = None


def _avanzar_etapa_preparacion_chat(etapa):
    if etapa not in MENSAJES_AVANCE_PREPARACION_CHAT:
        raise ValueError(f"No existe una etapa de preparación siguiente: {etapa}")
    contenido, etiqueta_accion = MENSAJES_AVANCE_PREPARACION_CHAT[etapa]
    st.session_state["etapa_preparacion_chat"] = etapa
    st.session_state["mostrar_calibracion_chat"] = False
    st.session_state["paso_datos_chat"] = None
    _agregar_mensaje_chat(
        "assistant",
        contenido,
        acciones_preparacion=True,
        etiqueta_accion_preparacion=etiqueta_accion,
    )


def _pendientes_analisis_chat(videos=None, bloquea_calibracion=False, motivo_calibracion=""):
    videos_actuales = _videos_chat(videos)
    pendientes = list(_estado_preparacion_chat(videos_actuales))
    pendientes.extend(_pendientes_calibracion_chat(videos_actuales))
    if bloquea_calibracion:
        pendientes.append(
            "revisá la calibración (marcas, longitud e incertezas) o confirmá sus advertencias "
            + (f": {motivo_calibracion}" if motivo_calibracion else "")
        )
    if not st.session_state.get("longitud_confirmada_chat", False):
        pendientes.append("indicá por chat la longitud real con unidad y su incerteza, p. ej. 30 ± 0,1 cm")
    if not st.session_state.get("masas_confirmadas_chat", False):
        pendientes.append(
            "completá las masas o el formulario de k en la preparación y continuá"
        )
    pendientes.extend(_pendientes_masas_chat())
    pendientes.extend(_pendientes_fps_chat())
    return pendientes


def _firma_analisis_chat(videos=None):
    videos_actuales = _videos_chat(videos)
    return _firma_datos({
        "videos": _identidad_videos_chat(videos_actuales),
        "metodo_tracking": st.session_state.get("metodo_tracking"),
        "puntos_tracking": [
            [video.file_id, st.session_state.get(f"punto_tracking_{video.file_id}")]
            for video in videos_actuales
        ],
        "instantes_tracking": [
            [
                video.file_id,
                float(st.session_state.get(f"instante_punto_{video.file_id}", 0.0) or 0.0),
            ]
            for video in videos_actuales
        ],
        "calibracion": _datos_calibracion_chat(videos_actuales),
        "longitud_confirmada": bool(st.session_state.get("longitud_confirmada_chat", False)),
        "masas_confirmadas": bool(st.session_state.get("masas_confirmadas_chat", False)),
        "masa_colgante_g": _float_opcional(st.session_state.get("masa_chat_analisis_g")),
        "sigma_masa_colgante_g": _float_opcional(st.session_state.get("sigma_masa_chat_analisis_g")),
        "masa_resorte_g": _float_opcional(st.session_state.get("masa_resorte_chat_analisis_g")),
        "sigma_masa_resorte_g": _float_opcional(st.session_state.get("sigma_masa_resorte_chat_analisis_g")),
        "masa_origen": st.session_state.get("masa_origen_chat"),
        "k_dinamica_ingresada": st.session_state.get("k_dinamica_ingresada_chat"),
        "fps": _datos_fps_chat(),
        "ventana": st.session_state.get("ventana_analisis", 11),
        "eje": st.session_state.get("eje_analisis", "auto"),
        "masas_estaticas": st.session_state.get("masas_estaticas_texto", ""),
        "elongaciones": st.session_state.get("elongaciones_estaticas_texto", ""),
        "usar_sigma_elongacion": bool(st.session_state.get("usar_sigma_elongacion", False)),
        "sigma_elongacion_m": st.session_state.get("sigma_elongacion_m", 0.001),
    })


def _vista_tracking_actual(videos_actuales):
    if not videos_actuales:
        return None
    indice = int(st.session_state.get("indice_video_tracking", 0) or 0)
    if not 0 <= indice < len(videos_actuales):
        return None
    video = videos_actuales[indice]
    metodo = st.session_state.get("metodo_tracking", "Punto marcado · flujo óptico")
    punto = st.session_state.get(f"punto_tracking_{video.file_id}")
    punto_inicial = (
        (punto["x"], punto["y"])
        if isinstance(punto, dict) and "x" in punto and "y" in punto
        else None
    )
    desde_s = float(st.session_state.get(f"instante_punto_{video.file_id}", 0.0))
    algoritmo = "punto-inicial-flujo-optico-v6-desde" if metodo == "Punto marcado · flujo óptico" else "mog2-v1"
    firma = tuple((actual.file_id, actual.name) for actual in videos_actuales)
    vista = st.session_state.get("vista_tracking")
    if not vista:
        return None
    coincide = (
        vista.get("firma") == firma
        and vista.get("indice") == indice
        and vista.get("metodo_tracking") == metodo
        and vista.get("algoritmo") == algoritmo
        and vista.get("punto_inicial") == (punto_inicial if metodo == "Punto marcado · flujo óptico" else None)
        and vista.get("instante_punto_s", 0.0) == desde_s
    )
    return vista if coincide else None


def _clave_tracking_chat(video, metodo):
    punto = st.session_state.get(f"punto_tracking_{video.file_id}")
    punto_inicial = (
        (punto["x"], punto["y"])
        if isinstance(punto, dict) and "x" in punto and "y" in punto
        else None
    )
    return (
        video.file_id,
        metodo,
        punto_inicial if metodo == "Punto marcado · flujo óptico" else None,
        float(st.session_state.get(f"instante_punto_{video.file_id}", 0.0)),
    )


def _obtener_diagnosticos_chat(videos_actuales):
    metodo = st.session_state.get("metodo_tracking", "Punto marcado · flujo óptico")
    cache = st.session_state.setdefault("trayectorias_chat", {})
    vista = _vista_tracking_actual(videos_actuales)
    indice_vista = vista.get("indice") if vista else None
    diagnosticos = []
    errores_tracking = []
    ventana = int(st.session_state.get("ventana_analisis", 11))
    eje = st.session_state.get("eje_analisis", "auto")
    clave_diagnostico = (
        tuple(_clave_tracking_chat(video, metodo) for video in videos_actuales),
        eje,
        ventana,
    )
    if st.session_state.get("clave_diagnosticos_chat") == clave_diagnostico:
        return st.session_state.get("diagnosticos_chat", []), []

    for indice, video in enumerate(videos_actuales):
        clave = _clave_tracking_chat(video, metodo)
        guardado = cache.get(video.file_id)
        preanalisis = guardado.get("preanalisis") if guardado and guardado.get("clave") == clave else None
        if preanalisis is None and vista and indice == indice_vista:
            preanalisis = vista.get("preanalisis")
        if preanalisis is None:
            punto = clave[2]
            instante = clave[3]
            try:
                with tempfile.TemporaryDirectory(prefix="resorte-chat-video-") as carpeta:
                    ruta_video = Path(carpeta) / Path(video.name).name
                    ruta_video.write_bytes(video.getvalue())
                    preanalisis = preanalizar_video(
                        str(ruta_video), punto_inicial=punto, desde_s=instante
                    )
            except Exception as exc:
                errores_tracking.append(f"{video.name}: {exc}")
                continue
        cache[video.file_id] = {"clave": clave, "preanalisis": preanalisis}
        try:
            diagnostico = diagnosticar_trayectoria(preanalisis, eje=eje, ventana=ventana)
        except Exception as exc:
            diagnostico = {
                "nombre": video.name,
                "estado": "invalido",
                "motivo": f"{type(exc).__name__}: {exc}",
            }
        diagnosticos.append(diagnostico)
    st.session_state["diagnosticos_chat"] = diagnosticos
    if not errores_tracking:
        st.session_state["clave_diagnosticos_chat"] = clave_diagnostico
    return diagnosticos, errores_tracking


def _resumen_ajuste_chat(diagnosticos):
    lineas = []
    for dato in diagnosticos:
        if dato.get("estado") == "invalido":
            motivo = str(dato.get("motivo", "")).lower()
            detalle = "covarianza singular" if "covarianza" in motivo else "ajuste no confiable"
            lineas.append(f"- **{dato['nombre']}:** {detalle}.")
            continue
        T, omega, gamma = dato["T"], dato["omega"], dato["gamma"]
        lineas.append(
            f"- **{dato['nombre']}:** $T={T.n:.4g}\\pm{T.s:.2g}\\,\\mathrm{{s}}$; "
            f"$\\gamma={gamma.n:.4g}\\pm{gamma.s:.2g}\\,\\mathrm{{s}}^{{-1}}$."
        )
    return "\n".join(lineas)


def _explicar_datos_derivables(vista, diagnosticos=()):
    lineas = [
        "**Del video obtengo:** posición, velocidad, aceleración, amplitud, período y amortiguamiento."
    ]
    if diagnosticos:
        lineas.append("**Ajuste preliminar:**\n" + _resumen_ajuste_chat(diagnosticos))
    elif vista:
        resumen = vista.get("resumen", {})
        detectados = resumen.get("detectados")
        cuadros = resumen.get("cuadros")
        if detectados is not None and cuadros:
            lineas.append(f"**Seguimiento:** {detectados}/{cuadros} cuadros detectados.")
    return "\n\n".join(lineas)


def _normalizar_texto_chat(texto):
    normalizado = unicodedata.normalize("NFD", texto.lower())
    return "".join(caracter for caracter in normalizado if unicodedata.category(caracter) != "Mn")


def _es_pedido_analisis(mensaje):
    texto = _normalizar_texto_chat(mensaje).strip(" ¿?¡!.,")
    comandos = {
        "analizar", "analizar video", "analizar videos", "iniciar analisis",
        "empezar analisis", "continuar analisis", "que datos faltan",
        "que necesito para analizar",
    }
    if texto in comandos:
        return True
    interrogativo = texto.startswith(("como ", "que es ", "por que ", "cual es ", "explicame "))
    if interrogativo:
        return False
    return (
        "analizar" in texto and any(palabra in texto for palabra in ("video", "analisis", "informe"))
        or "datos" in texto and ("falta" in texto or "necesito" in texto)
        and any(palabra in texto for palabra in ("video", "analisis", "analizar"))
    )


def _es_pregunta_bibliografica(mensaje):
    texto = _normalizar_texto_chat(mensaje).strip()
    return "?" in mensaje or texto.startswith(
        ("que ", "como ", "por que ", "cual ", "cuando ", "explicame ", "defini ")
    )


def _es_pedido_de_reformulacion(mensaje):
    texto = _normalizar_texto_chat(mensaje)
    return any(
        frase in texto
        for frase in (
            "otra respuesta", "otra explicacion", "otra forma", "de otra manera",
            "explicame de nuevo", "explica de nuevo", "puedes explicar",
            "podes explicar", "reformula", "da otra", "dar otra",
        )
    )


def _es_consulta_fisica_chat(mensaje):
    palabras = re.findall(r"[a-z0-9]+", _normalizar_texto_chat(mensaje))
    temas = (
        "fisic", "mecanic", "resort", "muell", "oscil", "movim", "cinematic",
        "dinamic", "fuerz", "masa", "peso", "gravedad", "gravit", "newton",
        "hooke", "rozamiento", "friccion", "equilibr", "inerc", "impuls",
        "choque", "colision", "trayector", "desplaz", "posicion", "veloc",
        "aceler", "rapidez", "amplitud", "period", "frecuenc", "amortigu",
        "energi", "trabaj", "potenci", "elast", "derivad", "integral",
        "conservacion", "caida", "rotacion", "torque", "momento",
    )
    return any(palabra.startswith(tema) for palabra in palabras for tema in temas) or bool(
        re.search(r"(?<!\w)k(?!\w)", _normalizar_texto_chat(mensaje))
    )


def _respuesta_social_chat(mensaje):
    texto = _normalizar_texto_chat(mensaje).strip(" .,!¿?¡")
    saludos = {
        "hola", "holi", "buenas", "buen dia", "buenos dias", "buenas tardes",
        "buenas noches", "hey", "que tal", "como estas",
    }
    cortesias = {"gracias", "muchas gracias", "ok", "dale", "listo", "genial"}
    if texto in saludos:
        return "¡Hola! **Laboratorio de Resortes** trabaja con **física mecánica** y análisis de videos de resortes. ¿Qué necesitás?"
    if texto in cortesias:
        return "¡De nada! Puedo ayudarte con **física mecánica** o con el análisis de tus videos."
    return None


def _es_respuesta_dato_chat(mensaje, paso):
    if paso == "regla":
        return _leer_longitud_chat(mensaje) is not None
    if paso == "k":
        return _leer_constante_chat(mensaje) is not None
    if paso in ("masa", "masa_resorte", "masa_resorte_k"):
        texto = _normalizar_texto_chat(mensaje).strip(" .,!¿?")
        return _leer_medida_chat(mensaje) is not None or texto in {
            "no la se", "la desconozco", "desconozco", "no tengo ese dato",
            "masa despreciable", "aproximar como despreciable",
        }
    return False


def _mensaje_fuera_de_alcance():
    return (
        "Puedo ayudar con **física mecánica** y el **análisis de videos de resortes**. "
        "Preguntame sobre movimiento, fuerzas, energía o tus resultados."
    )


def _analisis_vigente_chat(videos_actuales):
    """Devuelve solo resultados que coinciden con los datos visibles de la corrida."""
    analisis = st.session_state.get("ultimo_analisis")
    firma = analisis.get("firma") if analisis else None
    if not videos_actuales or not isinstance(firma, str):
        return None
    return analisis if firma == _firma_analisis_chat(videos_actuales) else None


_GRAFICOS_CHAT = {
    "senal": {
        "sufijo": "_senal.png",
        "titulo": "Gráfico de señal",
    },
    "ajuste": {
        "sufijo": "_ajuste.png",
        "titulo": "Gráfico del ajuste",
    },
}


def _detectar_graficos_chat(mensaje):
    """Devuelve los gráficos compuestos que pide el mensaje."""
    texto = _normalizar_texto_chat(mensaje).strip(" ¿?¡!.,")
    if not texto:
        return ()
    if texto.startswith((
        "que es ", "como se ", "por que ", "para que ", "explica",
        "definicion ", "que significa ", "que muestra ", "que muestran ",
        "que representa ", "como funciona ",
    )):
        return ()
    if any(
        palabra in texto
        for palabra in (
            "valor", "cuanto", "cuanta", "incertidumbre", "error",
            "numero", "dato numerico",
        )
    ):
        return ()
    pide = (
        any(
            palabra in texto
            for palabra in (
                "mostra", "muestra", "visualiz", "ensena", "pasame", "me pasas",
                "dame", "grafico", "grafica", "dibuj", "plot", "imagen",
                "png", "figura", "panel",
            )
        )
        or re.search(r"\bver\b", texto) is not None
    )
    if not pide:
        return ()
    pide_senal = any(
        palabra in texto
        for palabra in (
            "senal", "posicion", "velocidad", "aceleracion", "trayectoria",
            "movimiento", "filtrad", "crud",
        )
    )
    pide_ajuste = any(
        palabra in texto
        for palabra in (
            "ajuste", "residuo", "energia", "cinetica", "potencial",
            "mecanica", "modelo", "experimental",
        )
    )
    if pide_senal and pide_ajuste:
        return ("senal", "ajuste")
    if pide_senal:
        return ("senal",)
    if pide_ajuste:
        return ("ajuste",)
    return ("senal", "ajuste")


def _descripcion_grafico_chat(tipo, texto):
    if tipo == "senal":
        descripcion = (
            "Este es el gráfico de señal del análisis vigente. Contiene posición, "
            "velocidad y aceleración en función del tiempo, con las curvas crudas "
            "y filtradas."
        )
        paneles = []
        if "posicion" in texto:
            paneles.append("posición")
        if "velocidad" in texto:
            paneles.append("velocidad")
        if "aceleracion" in texto:
            paneles.append("aceleración")
        if paneles:
            descripcion += (
                " Para lo que pediste, mirá el panel de "
                + ", ".join(paneles) + "."
            )
        return descripcion

    descripcion = (
        "Este es el gráfico del ajuste del modelo. Incluye los datos "
        "experimentales, el ajuste, los residuos y las energías."
    )
    paneles = []
    if "residuo" in texto:
        paneles.append("residuos")
    if any(
        palabra in texto
        for palabra in ("energia", "cinetica", "potencial", "mecanica")
    ):
        paneles.append("energías")
    if "ajuste" in texto or "modelo" in texto:
        paneles.append("ajuste y datos experimentales")
    if paneles:
        descripcion += (
            " Para lo que pediste, mirá el panel de "
            + ", ".join(paneles) + "."
        )
    return descripcion


def _archivos_graficos_chat(archivos, tipo):
    if not isinstance(archivos, dict):
        return []
    sufijo = _GRAFICOS_CHAT[tipo]["sufijo"]
    return sorted(
        nombre
        for nombre in archivos
        if isinstance(nombre, str) and nombre.lower().endswith(sufijo)
    )


def responder_chat_graficos(mensaje, analisis, tipos=None):
    """Prepara un mensaje con las imágenes originales del análisis vigente."""
    texto = _normalizar_texto_chat(mensaje)
    if tipos is None:
        tipos = _detectar_graficos_chat(mensaje)
    tipos = tuple(tipo for tipo in tipos if tipo in _GRAFICOS_CHAT)
    if analisis is None:
        if st.session_state.get("ultimo_analisis"):
            contenido = (
                "**Gráficos del análisis**\nEl análisis guardado ya no corresponde "
                "a los videos o datos actuales. Escribí «analizar» para generar uno "
                "vigente y después pedime los gráficos."
            )
        else:
            contenido = (
                "**Gráficos del análisis**\nTodavía no hay un análisis. Escribí "
                "«analizar» para generarlo y después pedime los gráficos."
            )
        return {
            "role": "assistant",
            "content": contenido,
            "imagenes": [],
            "firma_analisis": None,
        }

    archivos = analisis.get("archivos") or {}
    imagenes = []
    partes = []
    faltantes = []
    for tipo in tipos:
        nombres = _archivos_graficos_chat(archivos, tipo)
        if not nombres:
            faltantes.append(tipo)
            continue
        descripcion = _descripcion_grafico_chat(tipo, texto)
        partes.append(
            f"**{_GRAFICOS_CHAT[tipo]['titulo']}**\n{descripcion}"
        )
        for nombre in nombres:
            imagenes.append({
                "archivo": nombre,
                "titulo": _GRAFICOS_CHAT[tipo]["titulo"],
                "descripcion": descripcion,
            })

    if faltantes:
        sufijos = ", ".join(
            _GRAFICOS_CHAT[tipo]["sufijo"] for tipo in faltantes
        )
        aviso = (
            f"No encontré el archivo {sufijos} en los archivos del análisis "
            "vigente."
        )
        partes.append(aviso)

    contenido = "\n\n".join(partes) if partes else (
        "**Gráficos del análisis**\nNo encontré los archivos de los gráficos "
        "solicitados en el análisis vigente."
    )
    return {
        "role": "assistant",
        "content": contenido,
        "imagenes": imagenes,
        "firma_analisis": analisis.get("firma"),
    }


def _partes_respuesta_chat(respuesta):
    if isinstance(respuesta, dict):
        return (
            str(respuesta.get("content") or ""),
            list(respuesta.get("imagenes") or []),
            respuesta.get("firma_analisis"),
        )
    return str(respuesta), [], None


def _resolver_imagenes_chat(adjuntos, firma_analisis, videos_actuales):
    if not adjuntos or not firma_analisis:
        return []
    analisis = _analisis_vigente_chat(videos_actuales)
    if analisis is None or analisis.get("firma") != firma_analisis:
        return []
    archivos = analisis.get("archivos") or {}
    if not isinstance(archivos, dict):
        return []
    resueltas = []
    for adjunto in adjuntos:
        if not isinstance(adjunto, dict):
            continue
        nombre = adjunto.get("archivo")
        if not isinstance(nombre, str):
            continue
        contenido = archivos.get(nombre)
        if not isinstance(contenido, (bytes, bytearray)):
            continue
        imagen = dict(adjunto)
        imagen["bytes"] = bytes(contenido)
        resueltas.append(imagen)
    return resueltas


def _mostrar_imagenes_chat(adjuntos, firma_analisis, videos_actuales):
    for imagen in _resolver_imagenes_chat(
        adjuntos, firma_analisis, videos_actuales
    ):
        titulo = imagen.get("titulo") or "Gráfico"
        archivo = imagen.get("archivo") or ""
        st.image(
            imagen["bytes"],
            caption=f"{titulo} · {archivo}".strip(" ·"),
            width="stretch",
        )


def _es_consulta_resultado_chat(mensaje):
    texto = _normalizar_texto_chat(mensaje).strip(" ¿?¡!.,")
    if texto.startswith((
        "que es ", "como se calcula ", "como se define ", "por que ",
        "explicame ", "para que ", "que significa ",
    )):
        return False
    if any(palabra in texto for palabra in ("grafico", "imagen", "png", "plot", "dibuj")):
        return False
    if any(
        palabra in texto
        for palabra in ("definicion", "significa", "explica", "como funciona")
    ):
        return False
    if ("relacion" in texto or "diferencia" in texto) and "entre" in texto:
        return False
    magnitudes = (
        "periodo", "frecuencia", "amortiguamiento", "constante elastica", "valor de k",
        "amplitud", "posicion", "velocidad", "aceleracion", "energia", "energia cinetica",
        "energia potencial", "energia total", "seguimiento", "tracking", "maximo",
        "trabajo", "disipacion", "disipativo", "masa", "masa efectiva", "masa colgante",
        "masa del resorte", "masa resorte", "cuadro", "cuadros", "frame", "fps",
        "escala", "calibracion", "incertidumbre", "calidad", "ajuste", "residuo",
        "rms", "chi", "equilibrio", "fase", "agregado", "promedio", "repeticion",
        "repeticiones", "resultado", "analisis", "informe", "video", "videos",
        "tramo",
    )
    pide_valor = any(palabra in texto for palabra in (
        "cuanto", "cuanta", "cual", "que valor", "resultado", "me dio", "dio ",
        "obtuvo", "tuvo", "fue", "salio", "mi analisis", "mi video", "la corrida",
        "repeticion", "se uso", "se utilizo", "utilizo", "utilizado", "usado",
        "verificad", "tiene", "hubo", "hay", "informa", "reporta", "error",
    ))
    menciona_magnitud = (
        any(magnitud in texto for magnitud in magnitudes)
        or bool(re.search(r"\bk\b", texto))
        or bool(re.search(r"\bet\b", texto))
        or "δet" in texto
    )
    return menciona_magnitud and (pide_valor or "video" in texto or "corrida" in texto)


def responder_chat_resultados(mensaje, analisis):
    """Contesta con valores literales del JSON de la corrida actual, no de la bibliografía."""
    datos = analisis.get("resultados") or {}
    videos = datos.get("videos") or []
    texto = _normalizar_texto_chat(mensaje)
    if not videos:
        return "**Resultados de tu análisis**\nLa corrida actual no tiene resultados por video. Escribí «analizar» para generarlos."

    seleccionado = None
    numero_video = re.search(r"\bvideo\s*(\d+)\b", texto)
    if numero_video:
        indice = int(numero_video.group(1)) - 1
        if 0 <= indice < len(videos):
            seleccionado = [videos[indice]]
    if seleccionado is None:
        for video in videos:
            nombre = _normalizar_texto_chat(str(video.get("video", "")))
            if nombre and nombre in texto:
                seleccionado = [video]
                break
    if seleccionado is None:
        seleccionado = videos if len(videos) > 1 else [videos[0]]

    def medida(valor):
        if not isinstance(valor, dict) or valor.get("valor") is None:
            return None
        salida = f"{valor['valor']:.6g}"
        if valor.get("incerteza") is not None:
            salida += f" ± {valor['incerteza']:.2g}"
        unidad = valor.get("unidad", "")
        return f"{salida} {unidad}".strip()

    def agregar(lineas, etiqueta, valor, nota=""):
        representacion = medida(valor)
        sufijo = f" ({nota})" if nota else ""
        if representacion is None:
            lineas.append(
                f"- {etiqueta}: Ese dato no está disponible en los resultados de este análisis{sufijo}"
            )
        else:
            lineas.append(f"- {etiqueta}: {representacion}{sufijo}")

    def numero(valor, digitos=6):
        if valor is None:
            return None
        return f"{valor:.{digitos}g}"

    pide_periodo = "periodo" in texto
    pide_frecuencia_angular = (
        "frecuencia angular" in texto or "omega" in texto or "ω" in mensaje
        or (
            "frecuencia" in texto
            and not any(
                palabra in texto
                for palabra in ("ordinaria", "hz", "hertz", "muestreo")
            )
        )
    )
    pide_frecuencia_ordinaria = (
        "frecuencia ordinaria" in texto
        or ("frecuencia" in texto and any(palabra in texto for palabra in ("hz", "hertz")))
    )
    pide_amortiguamiento = "amortiguamiento" in texto or "gamma" in texto or "γ" in mensaje
    menciona_k_base = (
        "constante elastica" in texto or "constante de resorte" in texto
        or bool(re.search(r"\bk\b", texto))
    )
    pide_k_sin = menciona_k_base and ("sin masa" in texto or "despreciable" in texto)
    pide_k_con = menciona_k_base and ("con masa" in texto and not pide_k_sin)
    pregunta_masa_efectiva = (
        "masa efectiva" in texto
        or (
            "masa" in texto
            and any(palabra in texto for palabra in ("calcular", "calculo", "calcula"))
            and "colgante" not in texto
        )
        or (
            "masa" in texto and bool(re.search(r"\bk\b", texto))
            and "constante" not in texto and "colgante" not in texto
            and "resorte" not in texto
        )
    )
    pide_masa_efectiva = pregunta_masa_efectiva and not (pide_k_sin or pide_k_con)
    menciona_k = menciona_k_base and not (
        pide_masa_efectiva and "constante" not in texto
    )
    pide_amplitud = "amplitud" in texto
    pide_equilibrio = "equilibrio" in texto
    pide_fase = "fase" in texto
    pide_masa_colgante = "masa colgante" in texto or "masa de la pesa" in texto
    pide_masa_resorte = (
        "masa del resorte" in texto or "masa resorte" in texto
        or (
            "masa" in texto and "resorte" in texto and "efectiva" not in texto
            and not menciona_k_base
        )
    )
    pide_masa_generica = (
        "masa" in texto and not pide_masa_efectiva and not pide_masa_colgante
        and not pide_masa_resorte and not pide_k_sin and not pide_k_con
    )
    pide_cuadros = any(palabra in texto for palabra in (
        "cuadro", "frame", "detectad", "perdid", "seguimiento", "tracking", "tramo",
    )) and "cuadros por segundo" not in texto
    pide_fps = any(palabra in texto for palabra in (
        "fps", "cuadros por segundo", "frecuencia de muestreo",
    ))
    pide_escala = any(palabra in texto for palabra in (
        "escala", "px/m", "calibracion espacial", "pixeles por metro",
    ))
    pide_calidad = any(palabra in texto for palabra in (
        "calidad", "ajuste", "residuo", "rms", "chi", "cuadrado", "estado",
    ))
    pide_energia = (
        "energia" in texto or bool(re.search(r"\bet\b", texto)) or "δet" in texto
    )
    pide_maximos = (
        "maximo" in texto or "velocidad" in texto or "aceleracion" in texto
        or ("posicion" in texto and not pide_equilibrio)
    )
    pide_agregado = any(palabra in texto for palabra in (
        "agregado", "promedio", "repeticion", "repeticiones", "media entre",
    ))
    pide_videos = any(frase in texto for frase in (
        "cuantos video", "cuantas video", "cantidad de video", "numero de video",
        "total de video", "videos analizados", "videos validos",
    ))
    pide_incertidumbres = "incertidumbre" in texto and not any((
        pide_periodo, pide_frecuencia_angular, pide_frecuencia_ordinaria,
        pide_amortiguamiento, menciona_k, pide_amplitud, pide_equilibrio,
        pide_fase, pide_masa_efectiva, pide_masa_colgante, pide_masa_resorte,
        pide_masa_generica, pide_cuadros, pide_fps, pide_escala, pide_calidad,
        pide_energia, pide_maximos, pide_agregado, pide_videos,
    ))
    consulta_especifica = any((
        pide_periodo, pide_frecuencia_angular, pide_frecuencia_ordinaria,
        pide_amortiguamiento, menciona_k, pide_amplitud, pide_equilibrio,
        pide_fase, pide_masa_efectiva, pide_masa_colgante, pide_masa_resorte,
        pide_masa_generica, pide_cuadros, pide_fps, pide_escala, pide_calidad,
        pide_energia, pide_maximos, pide_agregado, pide_videos,
        pide_incertidumbres,
    ))

    def masa_kg(valor, sigma):
        cifra = numero(valor)
        if cifra is None:
            return None
        if sigma is not None:
            cifra += f" ± {sigma:.2g}"
        return f"{cifra} kg"

    def masa_g(valor, sigma):
        cifra = numero(valor)
        if cifra is None:
            return None
        if sigma is not None:
            cifra += f" ± {sigma:.2g}"
        return f"{cifra} g"

    masas = datos.get("masas") or {}
    masa_efectiva = datos.get("masa_efectiva") or {}
    escala = datos.get("escala") or {}
    fps_raiz = datos.get("fps") or {}
    agregado = datos.get("resultado_agregado")
    bloques_globales = []

    if pide_masa_colgante or pide_masa_generica:
        valor = masas.get("colgante_kg", masa_efectiva.get("colgante_kg"))
        sigma = masas.get("sigma_colgante_kg", masa_efectiva.get("sigma_colgante_kg"))
        en_kg = masa_kg(valor, sigma)
        en_g = masa_g(masas.get("colgante_g"), masas.get("sigma_colgante_g"))
        if en_kg is None:
            bloques_globales.append(
                "- Masa colgante: Ese dato no está disponible en los resultados de este análisis"
            )
        else:
            detalle = en_kg + (f" = {en_g}" if en_g else "")
            bloques_globales.append(f"- Masa colgante: {detalle}")

    if pide_masa_resorte or pide_masa_generica:
        valor = masas.get("resorte_kg", masa_efectiva.get("resorte_kg"))
        sigma = masas.get("sigma_resorte_kg", masa_efectiva.get("sigma_resorte_kg"))
        en_kg = masa_kg(valor, sigma)
        en_g = masa_g(masas.get("resorte_g"), masas.get("sigma_resorte_g"))
        if en_kg is None:
            bloques_globales.append(
                "- Masa del resorte: Ese dato no está disponible en los resultados de este análisis"
            )
        else:
            detalle = en_kg + (f" = {en_g}" if en_g else "")
            bloques_globales.append(f"- Masa del resorte: {detalle}")

    if pide_masa_efectiva or pide_masa_generica:
        valor = masa_efectiva.get("total_kg")
        sigma = masa_efectiva.get("sigma_total_kg")
        nota = "m_ef = m + m_r/3"
        if (
            valor is None and masas.get("colgante_kg") is not None
            and masas.get("resorte_kg") is not None
        ):
            valor = masas["colgante_kg"] + masas["resorte_kg"] / 3.0
            sigma_colgante = masas.get("sigma_colgante_kg")
            sigma_resorte = masas.get("sigma_resorte_kg")
            if sigma_colgante is None or sigma_resorte is None:
                sigma = None
                nota = (
                    "derivada de m_ef = m + m_r/3; "
                    "incertidumbre no disponible"
                )
            else:
                sigma = float(np.hypot(sigma_colgante, sigma_resorte / 3.0))
                nota = "derivada de m_ef = m + m_r/3"
        en_kg = masa_kg(valor, sigma)
        en_g = masa_g(
            masa_efectiva.get("total_g"), masa_efectiva.get("sigma_total_g")
        )
        if en_kg is None:
            bloques_globales.append(
                f"- Masa efectiva: Ese dato no está disponible en los resultados de este análisis ({nota})"
            )
        else:
            detalle = en_kg + (f" = {en_g}" if en_g else "")
            bloques_globales.append(f"- Masa efectiva: {detalle} ({nota})")

    if pide_escala:
        valor = escala.get("valor")
        sigma = escala.get("sigma", escala.get("incerteza"))
        if valor is None:
            bloques_globales.append(
                "- Escala espacial: Ese dato no está disponible en los resultados de este análisis"
            )
        else:
            cifra = numero(valor)
            if sigma is not None:
                cifra += f" ± {sigma:.2g}"
            origen = escala.get("origen")
            bloques_globales.append(
                f"- Escala espacial: {cifra} {escala.get('unidad', 'px/m')}".rstrip()
                + (f" (origen: {origen})" if origen else "")
            )

    if pide_videos:
        total_videos = datos.get("cantidad_videos_analizados")
        validos_videos = datos.get("cantidad_videos_validos")
        if total_videos is None:
            total_videos = len(videos)
        if validos_videos is None:
            validos_videos = sum(
                1 for video in videos if video.get("estado") == "aceptable"
            )
        bloques_globales.append(
            f"- Videos analizados: {total_videos}; con resultado aceptable: {validos_videos}."
        )

    if pide_agregado:
        magnitudes = agregado.get("magnitudes") if isinstance(agregado, dict) else None
        if not magnitudes:
            motivo = datos.get("motivo_sin_agregado")
            bloques_globales.append(
                "- Resultado agregado: Ese dato no está disponible en los resultados de este análisis"
                + (f" ({motivo})" if motivo else "")
            )
        else:
            repeticiones = agregado.get("cantidad_repeticiones")
            excluidas = agregado.get("repeticiones_excluidas")
            cabecera = "Resultado agregado"
            if repeticiones is not None:
                etiqueta_repeticiones = (
                    "repetición" if repeticiones == 1 else "repeticiones"
                )
                cabecera += f" ({repeticiones} {etiqueta_repeticiones}"
                if excluidas:
                    etiqueta_excluidas = (
                        "excluida" if excluidas == 1 else "excluidas"
                    )
                    cabecera += f", {excluidas} {etiqueta_excluidas}"
                cabecera += ")"
            bloques_globales.append(f"- {cabecera}:")
            etiquetas_agregado = {
                "periodo": "Período T",
                "frecuencia_angular": "Frecuencia angular ω",
                "amortiguamiento": "Amortiguamiento γ",
                "constante_elastica_con_masa_efectiva": "Constante elástica k con masa efectiva",
                "constante_elastica_sin_masa_efectiva": "Constante elástica k sin masa efectiva",
            }
            for clave, valor in magnitudes.items():
                if not isinstance(valor, dict) or valor.get("valor") is None:
                    continue
                etiqueta = etiquetas_agregado.get(clave, clave)
                cifra = numero(valor["valor"], 5)
                if valor.get("incerteza_total") is not None:
                    cifra += f" ± {valor['incerteza_total']:.2g}"
                detalle = []
                if valor.get("incerteza_estadistica") is not None:
                    detalle.append(
                        f"estadística {valor['incerteza_estadistica']:.2g}"
                    )
                if valor.get("incerteza_sistematica") is not None:
                    detalle.append(
                        f"sistemática {valor['incerteza_sistematica']:.2g}"
                    )
                unidad = valor.get("unidad", "")
                medida_agregada = f"{cifra} {unidad}".strip()
                sufijo = f" ({'; '.join(detalle)})" if detalle else ""
                bloques_globales.append(
                    f"  - {etiqueta}: {medida_agregada}{sufijo}"
                )

    respuestas = []
    for video in seleccionado:
        resultado = video.get("resultados") or {}
        estado = video.get("estado", "sin estado")
        if estado == "invalido":
            detalle = video.get("motivo") or "el ajuste no produjo valores confiables"
            respuestas.append(f"**{video.get('video', 'Video')} · Inválido:** {detalle}.")
            continue

        lineas = []
        if pide_periodo:
            agregar(lineas, "Período T", resultado.get("periodo"))
            if "cruce" in texto:
                cruces = resultado.get("periodo_por_cruces")
                if isinstance(cruces, dict) and cruces.get("T_s") is not None:
                    cifra_cruces = f"{cruces['T_s']:.6g}"
                    if cruces.get("sigma_T_s") is not None:
                        cifra_cruces += f" ± {cruces['sigma_T_s']:.2g}"
                    detalles_cruces = []
                    if cruces.get("N_ciclos") is not None:
                        detalles_cruces.append(f"N = {cruces['N_ciclos']}")
                    if cruces.get("delta_T_s") is not None:
                        detalles_cruces.append(
                            f"ΔT = {cruces['delta_T_s']:.2g} s"
                        )
                    if cruces.get("metodo"):
                        detalles_cruces.append(str(cruces["metodo"]))
                    sufijo_cruces = (
                        f" ({'; '.join(detalles_cruces)})"
                        if detalles_cruces else ""
                    )
                    lineas.append(
                        f"- Período por cruces: {cifra_cruces} s{sufijo_cruces}"
                    )
                else:
                    lineas.append(
                        "- Período por cruces: Ese dato no está disponible en los resultados de este análisis"
                    )
        if pide_frecuencia_angular:
            agregar(
                lineas,
                "Frecuencia angular ω",
                resultado.get("frecuencia_angular"),
            )
        if pide_frecuencia_ordinaria:
            periodo = resultado.get("periodo")
            if isinstance(periodo, dict) and periodo.get("valor"):
                valor_t = periodo["valor"]
                derivada = {"valor": 1.0 / valor_t, "unidad": "Hz"}
                if periodo.get("incerteza") is not None:
                    derivada["incerteza"] = periodo["incerteza"] / (valor_t * valor_t)
                lineas.append(
                    f"- Frecuencia ordinaria f: {medida(derivada)} (derivada de f = 1/T)"
                )
            else:
                lineas.append(
                    "- Frecuencia ordinaria f: Ese dato no está disponible en los resultados de este análisis "
                    "(se deriva de T y el período no está registrado)"
                )
        if pide_amortiguamiento:
            agregar(lineas, "Amortiguamiento γ", resultado.get("amortiguamiento"))
        if menciona_k:
            if pide_k_sin:
                agregar(
                    lineas,
                    "Constante elástica k sin masa efectiva",
                    resultado.get("constante_elastica_sin_masa_efectiva"),
                )
            elif pide_k_con:
                agregar(
                    lineas,
                    "Constante elástica k con masa efectiva",
                    resultado.get("constante_elastica_con_masa_efectiva"),
                    "m_ef = m + m_r/3",
                )
            else:
                agregar(
                    lineas,
                    "Constante elástica k con masa efectiva",
                    resultado.get("constante_elastica_con_masa_efectiva"),
                    "m_ef = m + m_r/3",
                )
                agregar(
                    lineas,
                    "Constante elástica k sin masa efectiva",
                    resultado.get("constante_elastica_sin_masa_efectiva"),
                )
        if pide_amplitud:
            agregar(lineas, "Amplitud A", resultado.get("amplitud"))
        if pide_equilibrio:
            agregar(
                lineas,
                "Posición de equilibrio",
                resultado.get("posicion_de_equilibrio"),
            )
        if pide_fase:
            agregar(lineas, "Fase inicial φ", resultado.get("fase_inicial"))

        if pide_maximos:
            maximos = resultado.get("maximos") or {}
            filtros_maximos = []
            if "velocidad" in texto:
                filtros_maximos.append("v_max")
            if "aceleracion" in texto:
                filtros_maximos.append("a_max")
            if "x_max" in texto or (
                "posicion" in texto and not pide_equilibrio
            ):
                filtros_maximos.append("x_max")
            if not filtros_maximos:
                filtros_maximos = ["x_max", "v_max", "a_max"]
            claves_maximos = [
                clave
                for clave in maximos
                if any(filtro in clave for filtro in filtros_maximos)
            ]
            for clave in claves_maximos:
                etiqueta = clave.split(" (")[0]
                agregar(lineas, etiqueta, maximos[clave])
            if not claves_maximos:
                lineas.append(
                    "- Máximos de posición, velocidad o aceleración: Ese dato no está disponible en los resultados de este análisis"
                )

        energia = resultado.get("energia") or {}
        consulta_trabajo = any(
            palabra in texto for palabra in ("trabajo", "disipacion", "disipativo")
        )
        if consulta_trabajo:
            delta = next((clave for clave in energia if "ΔEt" in clave), None)
            lineas.append(
                "- El informe no integra el trabajo explícitamente; informa el cambio de energía mecánica."
                + (f" ΔEt: {medida(energia[delta])}." if delta else "")
            )
        if pide_energia:
            terminos_energia = []
            if "cinetica" in texto:
                terminos_energia = [clave for clave in energia if "Ec_max" in clave]
            elif "potencial" in texto:
                terminos_energia = [clave for clave in energia if "Ep_max" in clave]
            elif (
                "perdid" in texto or "disipad" in texto or "delta" in texto
                or "Δet" in mensaje.lower()
            ):
                terminos_energia = [clave for clave in energia if "ΔEt" in clave]
            elif "total" in texto or "mecanica" in texto or re.search(r"\bet\b", texto):
                terminos_energia = [
                    clave for clave in energia if "Et " in clave or "ΔEt" in clave
                ]
            else:
                terminos_energia = list(energia)
            if not terminos_energia:
                lineas.append(
                    "- Energía: Ese dato no está disponible en los resultados de este análisis"
                )
            else:
                lineas.extend(
                    f"- {clave}: {medida(energia[clave])}" for clave in terminos_energia
                )

        seguimiento = video.get("seguimiento") or {}
        if pide_cuadros:
            detectados = seguimiento.get("cuadros_detectados", "?")
            totales = seguimiento.get("cuadros_totales", "?")
            lineas.append(
                f"- Seguimiento: {detectados}/{totales} cuadros detectados; estado {estado}."
            )
            perdidos = seguimiento.get("cuadros_perdidos")
            if perdidos is not None:
                lineas.append(f"- Cuadros perdidos: {perdidos}")
            porcentaje = seguimiento.get("porcentaje_perdido")
            if porcentaje is not None:
                lineas.append(
                    f"- Porcentaje perdido sobre el tramo analizado: {porcentaje:.4g} %"
                )
            porcentaje_analisis = seguimiento.get("porcentaje_perdido_analisis")
            if porcentaje_analisis is not None and porcentaje_analisis != porcentaje:
                lineas.append(
                    "- Porcentaje perdido según el criterio de calidad: "
                    f"{porcentaje_analisis:.4g} %"
                )
            cuadros_video = seguimiento.get("cuadros_video")
            if cuadros_video is not None:
                lineas.append(f"- Cuadros totales del video: {cuadros_video}")
            tramo = seguimiento.get("tramo") or {}
            if tramo.get("inicio_s") is not None and tramo.get("fin_s") is not None:
                lineas.append(
                    f"- Tramo analizado: {tramo['inicio_s']:.3f} s a {tramo['fin_s']:.3f} s "
                    f"(cuadros_totales = {totales} corresponde al tramo analizado)."
                )

        if pide_fps:
            fps_video = video.get("fps") or {}
            declarados = fps_video.get("declarados")
            usados = fps_video.get("usados")
            sigma_fps = fps_video.get("incerteza")
            origen_fps = fps_video.get("origen")
            estado_fps = fps_raiz.get("estado", "declarado_no_verificado")
            referencia = fps_raiz.get("referencia_temporal")
            if declarados is None and usados is None:
                lineas.append(
                    "- FPS: Ese dato no está disponible en los resultados de este análisis"
                )
            else:
                if declarados is not None:
                    lineas.append(f"- FPS declarados: {declarados:.6g}")
                if usados is not None:
                    salida_fps = f"{usados:.6g}"
                    if sigma_fps is not None:
                        salida_fps += f" ± {sigma_fps:.2g}"
                    lineas.append(f"- FPS usados: {salida_fps} fps")
                estado_legible = {
                    "declarado_no_verificado": "declarado no verificado experimentalmente",
                    "verificado_con_referencia": "verificado con referencia temporal",
                    "verificado": "verificado con referencia temporal",
                }.get(estado_fps, estado_fps)
                lineas.append(f"- Estado del FPS: {estado_legible}")
                if referencia:
                    lineas.append(f"- Referencia temporal del FPS: {referencia}")
                if origen_fps:
                    lineas.append(f"- Origen del FPS: {origen_fps}")

        if pide_calidad:
            lineas.append(f"- Estado del análisis: {estado}")
            agregar(lineas, "χ² reducido", resultado.get("chi_cuadrado_reducido"))
            agregar(
                lineas,
                "χ² sin piso de ruido",
                resultado.get("chi_cuadrado_sin_piso_de_ruido"),
            )
            agregar(lineas, "RMS del residuo", resultado.get("rms_residuo"))
            ajuste = video.get("ajuste") or {}
            if ajuste.get("rms_residuo_px") is not None:
                lineas.append(
                    f"- RMS del residuo en píxeles: {ajuste['rms_residuo_px']:.4g} px"
                )
            if ajuste.get("rms_residuo_pct_amplitud") is not None:
                lineas.append(
                    "- RMS del residuo relativo a la amplitud: "
                    f"{ajuste['rms_residuo_pct_amplitud']:.4g} %"
                )
            criterios = video.get("criterios_calidad") or {}
            if criterios.get("aceptable") is not None:
                lineas.append(
                    "- Criterio de calidad: aceptable"
                    if criterios.get("aceptable")
                    else "- Criterio de calidad: revisar"
                )
            motivos = criterios.get("motivos") or []
            if motivos:
                lineas.append(
                    "- Motivos del criterio: "
                    + "; ".join(str(motivo) for motivo in motivos)
                )
            for clave, etiqueta in (
                ("ciclos", "Ciclos observados"),
                ("muestras_T", "Cuadros por período"),
            ):
                valor_criterio = criterios.get(clave)
                if valor_criterio is not None:
                    lineas.append(f"- {etiqueta}: {valor_criterio:.4g}")
            if ajuste.get("ciclos_observados") is not None and criterios.get("ciclos") is None:
                lineas.append(f"- Ciclos observados: {ajuste['ciclos_observados']:.4g}")
            if (
                ajuste.get("cuadros_por_periodo") is not None
                and criterios.get("muestras_T") is None
            ):
                lineas.append(
                    f"- Cuadros por período: {ajuste['cuadros_por_periodo']:.4g}"
                )

        if pide_incertidumbres:
            etiquetas_incertidumbre = (
                ("periodo", "Período T"),
                ("frecuencia_angular", "Frecuencia angular ω"),
                ("amortiguamiento", "Amortiguamiento γ"),
                ("constante_elastica_con_masa_efectiva", "Constante elástica k con masa efectiva"),
                ("constante_elastica_sin_masa_efectiva", "Constante elástica k sin masa efectiva"),
                ("amplitud", "Amplitud A"),
                ("posicion_de_equilibrio", "Posición de equilibrio"),
                ("fase_inicial", "Fase inicial φ"),
            )
            agregadas = 0
            for clave, etiqueta in etiquetas_incertidumbre:
                valor = resultado.get(clave)
                if isinstance(valor, dict) and "valor" in valor:
                    agregar(lineas, etiqueta, valor)
                    agregadas += 1
            if not agregadas:
                lineas.append(
                    "- Incertidumbres: Ese dato no está disponible en los resultados de este análisis"
                )

        alertas = video.get("alertas") or []
        if alertas and (consulta_especifica or not lineas):
            lineas.append(
                "- Alertas del informe: " + "; ".join(str(alerta) for alerta in alertas)
            )
        if lineas:
            respuestas.append(
                f"**{video.get('video', 'Video')} · {estado}:**\n" + "\n".join(lineas)
            )

    partes = []
    if bloques_globales:
        partes.append("**Datos del análisis:**\n" + "\n".join(bloques_globales))
    partes.extend(respuestas)

    if not partes:
        for video in seleccionado:
            resultado = video.get("resultados") or {}
            estado = video.get("estado", "sin estado")
            if estado == "invalido":
                continue
            metricas = (
                ("periodo", "Período T"),
                ("frecuencia_angular", "Frecuencia angular ω"),
                ("amortiguamiento", "Amortiguamiento γ"),
                ("constante_elastica_con_masa_efectiva", "Constante elástica k"),
                ("amplitud", "Amplitud"),
            )
            lineas = [f"- Estado: {estado}"]
            lineas.extend(
                f"- {etiqueta}: {medida(resultado[clave])}"
                for clave, etiqueta in metricas if clave in resultado
            )
            alertas = video.get("alertas") or []
            if alertas:
                lineas.append(
                    "- Alertas del informe: " + "; ".join(str(alerta) for alerta in alertas)
                )
            respuestas.append(
                f"**{video.get('video', 'Video')} · {estado}:**\n" + "\n".join(lineas)
            )
        partes = respuestas

    if not partes:
        return (
            "**Resultados de tu análisis (datos del informe, no bibliografía)**\n\n"
            "No hay resultados numéricos para mostrar con los datos actuales."
        )
    return (
        "**Resultados de tu análisis (datos del informe, no bibliografía)**\n\n"
        + "\n\n".join(partes)
    )


def responder_chat_bibliografia(pregunta, reformulacion=False, evitar_chunk_ids=()):
    try:
        from chatbot.generation import answer_question

        resultado = answer_question(
            pregunta,
            limit=8,
            reformulacion=reformulacion,
            evitar_chunk_ids=evitar_chunk_ids,
        )
    except (ImportError, ModuleNotFoundError):
        return (
            "**Bibliografía de la cátedra**\nNo se pudieron cargar sus dependencias. "
            "Desde la carpeta `agente-resorte`, ejecutá "
            "`python -m pip install -r requirements-chatbot.txt`."
        )
    except (FileNotFoundError, sqlite3.Error):
        return (
            "**Bibliografía de la cátedra**\nEl índice bibliográfico local todavía no está preparado. "
            "Desde PowerShell, en `agente-resorte`, ejecutá el script `setup-chatbot.ps1` y asegurate "
            "de tener disponibles los PDF de la bibliografía."
        )
    except (RuntimeError, ValueError) as exc:
        return f"**Bibliografía de la cátedra**\nNo pude completar la consulta: {exc}"
    except Exception as exc:
        return f"**Bibliografía de la cátedra**\nFalló la consulta ({type(exc).__name__}): {exc}"

    if not reformulacion:
        st.session_state["ultima_pregunta_bibliografica_chat"] = pregunta
        st.session_state["ultimos_chunk_ids_bibliografia_chat"] = tuple(
            referencia.get("chunk_id")
            for referencia in resultado.get("references", [])
            if referencia.get("chunk_id")
        )

    estados = {
        "respaldada": "respuesta respaldada",
        "parcial": "respuesta parcial",
        "sin evidencia suficiente": "evidencia insuficiente",
    }
    partes = [
        f"**Bibliografía de la cátedra · {estados.get(resultado.get('status'), resultado.get('status'))}**",
        resultado.get("answer", "No se obtuvo una respuesta."),
    ]
    referencias = resultado.get("references", [])
    if referencias:
        partes.extend(["", "**Fuentes:**"])
        for referencia in referencias:
            documento = referencia.get("document") or referencia.get("source_path") or "Documento sin título"
            pagina = referencia.get("page")
            detalle_pagina = f"p. {pagina}" if pagina is not None else "página no indicada"
            partes.append(f"- [{referencia.get('id', '?')}] {documento}, {detalle_pagina}.")
    if resultado.get("generation_error") and resultado.get("references"):
        partes.extend([
            "",
            "No se pudo usar Ollama; se muestra únicamente una cita textual recuperada y verificada.",
        ])
    return "\n".join(partes)


def responder_chat_inicial(mensaje):
    texto = mensaje.strip().lower()
    videos_actuales = st.session_state.get("videos_experimento") or []
    firma_videos_chat = tuple(video.file_id for video in videos_actuales)
    if st.session_state.get("firma_masas_chat") != firma_videos_chat:
        st.session_state["firma_masas_chat"] = firma_videos_chat
        st.session_state["paso_datos_chat"] = None
        st.session_state["masas_confirmadas_chat"] = False
        st.session_state["longitud_confirmada_chat"] = False
        st.session_state["modo_datos_dinamica_chat"] = None
        st.session_state["k_dinamica_chat"] = None
        st.session_state.pop("masa_origen_chat", None)
        st.session_state.pop("k_dinamica_ingresada_chat", None)
        st.session_state.pop("masa_inferida_chat_g", None)
        st.session_state["masa_resorte_aproximada_chat"] = False

    firma_masa_inferida = st.session_state.get("firma_masa_inferida_chat")
    if (
        st.session_state.get("masa_origen_chat") == "inferida desde k dinámica medida"
        and firma_masa_inferida is not None
        and firma_masa_inferida != _firma_ajuste_chat(videos_actuales)
    ):
        st.session_state["masas_confirmadas_chat"] = False
        st.session_state["paso_datos_chat"] = None
        st.session_state["modo_datos_dinamica_chat"] = None
        st.session_state["k_dinamica_chat"] = None
        st.session_state.pop("masa_origen_chat", None)
        st.session_state.pop("k_dinamica_ingresada_chat", None)
        st.session_state.pop("masa_inferida_chat_g", None)

    firma_regla = _firma_calibracion_datos_chat(videos_actuales)
    firma_regla_confirmada = st.session_state.get("firma_regla_confirmada_chat")
    if firma_regla_confirmada is not None and firma_regla_confirmada != firma_regla:
        st.session_state["longitud_confirmada_chat"] = False
        if st.session_state.get("paso_datos_chat") in (
            "fuente_dinamica", "masa", "k", "masa_resorte", "masa_resorte_k"
        ):
            st.session_state["paso_datos_chat"] = None

    paso = st.session_state.get("paso_datos_chat")
    respuesta_social = _respuesta_social_chat(mensaje)
    if respuesta_social:
        return respuesta_social
    if _es_pedido_de_reformulacion(mensaje):
        pregunta_anterior = st.session_state.get("ultima_pregunta_bibliografica_chat")
        if not pregunta_anterior:
            return (
                "No tengo una respuesta bibliográfica anterior en esta conversación. "
                "Preguntame primero, por ejemplo: «¿Qué es el período de oscilación?»."
            )
        chunk_ids = st.session_state.get("ultimos_chunk_ids_bibliografia_chat") or ()
        return responder_chat_bibliografia(
            pregunta_anterior, reformulacion=True, evitar_chunk_ids=chunk_ids
        )
    comando = _normalizar_texto_chat(mensaje).strip(" ¿?¡!.,")
    if comando in {
        "calibrar", "calibracion", "abrir calibracion", "abrir selectores",
        "selectores", "marcar", "marcar regla",
    }:
        st.session_state["mostrar_calibracion_chat"] = True
        st.session_state["etapa_preparacion_chat"] = (
            _primera_etapa_preparacion_pendiente(videos_actuales)
        )
        return (
            "Abrí el panel de preparación. Marcá los dos extremos de la regla y, "
            "si elegiste el método por punto, la masa en cada video. Después seguí "
            "respondiendo los datos que te pido."
        )
    if comando in {"ocultar calibracion", "cerrar calibracion", "ocultar selectores"}:
        st.session_state["mostrar_calibracion_chat"] = False
        return "Oculté los selectores. Seguimos por acá."
    if paso and any(palabra in texto for palabra in ("cancel", "después", "despues")):
        st.session_state["paso_datos_chat"] = None
        return "Dejé el análisis en pausa. Cuando quieras continuar, escribí «analizar»."
    if paso and _es_pedido_analisis(mensaje):
        st.session_state["paso_datos_chat"] = None
        paso = None
    tipos_grafico = _detectar_graficos_chat(mensaje)
    if (
        paso
        and not _es_consulta_fisica_chat(mensaje)
        and not _es_pregunta_bibliografica(mensaje)
        and not _es_respuesta_dato_chat(mensaje, paso)
        and not tipos_grafico
    ):
        return _mensaje_fuera_de_alcance()
    if _es_consulta_resultado_chat(mensaje):
        analisis_actual = _analisis_vigente_chat(videos_actuales)
        if analisis_actual is None:
            return (
                "**Resultados de tu análisis**\nNo encuentro una corrida vigente con los datos "
                "actuales. Escribí «analizar» para generar el informe y después preguntame por "
                "el período, la amplitud, k o las energías."
            )
        return responder_chat_resultados(mensaje, analisis_actual)

    if tipos_grafico:
        return responder_chat_graficos(
            mensaje,
            _analisis_vigente_chat(videos_actuales),
            tipos_grafico,
        )

    if _es_pregunta_bibliografica(mensaje) and not (
        paso and _es_respuesta_dato_chat(mensaje, paso)
    ):
        return responder_chat_bibliografia(mensaje)

    if paso == "regla":
        medida_longitud = _leer_longitud_chat(mensaje)
        if medida_longitud is None:
            return "No pude leer la longitud. Indicá la distancia con unidad explícita (m, cm o mm) y su incertidumbre, por ejemplo: **30 ± 0,1 cm**."
        longitud_m, sigma_longitud_m, unidad_longitud = medida_longitud
        if longitud_m <= 0:
            return "La longitud de la regla debe ser positiva."
        if sigma_longitud_m is None:
            return (
                "Necesito también la incerteza de esa longitud para calibrar sin suponer un valor: "
                "por ejemplo **30 ± 0,1 cm** o **0,300 ± 0,001 m**."
            )
        if sigma_longitud_m <= 0:
            return "La incerteza de la longitud debe ser positiva."
        st.session_state["longitud_regla_chat_m"] = longitud_m
        st.session_state["sigma_longitud_regla_chat_m"] = sigma_longitud_m
        st.session_state["longitud_unidad_chat"] = unidad_longitud
        st.session_state["longitud_confirmada_chat"] = True
        st.session_state["firma_regla_confirmada_chat"] = _firma_calibracion_datos_chat(videos_actuales)
        if st.session_state.get("masas_confirmadas_chat"):
            st.session_state["paso_datos_chat"] = None
            pendiente_marcado = _preparar_analisis_chat(videos_actuales)
            if pendiente_marcado:
                return "Anoté la longitud actualizada. " + pendiente_marcado
            return "Anoté la longitud actualizada. Voy a regenerar el informe con la trayectoria guardada, sin volver a seguir el video."
        incertidumbre = (
            f" (± {sigma_longitud_m:g} m)" if sigma_longitud_m is not None else ""
        )
        respuesta = f"Anoté **ℓ = {longitud_m:g} m{incertidumbre}**."
        respuesta += (
            "\n\nAhora completá la etapa de seguimiento en el panel. "
            "Cuando la confirmes, seguimos con la elección entre ingresar las masas "
            "o una k medida."
        )
        st.session_state["paso_datos_chat"] = None
        return respuesta

    if paso == "fuente_dinamica":
        if "masa" in texto and "resorte" not in texto:
            st.session_state["modo_datos_dinamica_chat"] = "masa"
            st.session_state["paso_datos_chat"] = "masa"
            return "Indicá la masa colgante en g o kg; podés agregar su incertidumbre. Ej.: **64,5 ± 0,1 g**."
        if re.search(r"\bk\b", texto) or "constante" in texto or "elastica" in texto or "elástica" in texto:
            st.session_state["modo_datos_dinamica_chat"] = "k"
            st.session_state["paso_datos_chat"] = "k"
            return "Indicá la constante medida en N/m con su incertidumbre. Ej.: **k = 12,4 ± 0,3 N/m**."
        return "Respondé **masa** o **k**, según el dato que tengas."

    if paso == "k":
        constante = _leer_constante_chat(mensaje)
        if constante is None or constante[0] <= 0 or constante[1] < 0:
            return "No pude leer k. Usá el formato **k = 12,4 ± 0,3 N/m**."
        st.session_state["k_dinamica_chat"] = constante
        st.session_state["paso_datos_chat"] = "masa_resorte_k"
        return "Anoté **k**. Indicá la masa del resorte en g o kg; si no la conocés, respondé **desconozco** y la aproximaré a cero."

    if paso in ("masa", "masa_resorte", "masa_resorte_k"):
        texto_normalizado = _normalizar_texto_chat(mensaje).strip(" .,!¿?")
        omitir_masa_resorte = (
            paso in ("masa_resorte", "masa_resorte_k")
            and texto_normalizado in {
                "no la se", "la desconozco", "desconozco", "no tengo ese dato",
                "masa despreciable", "aproximar como despreciable",
            }
        )
        medida = (0.0, 0.0) if omitir_masa_resorte else _leer_medida_chat(mensaje)
        if (
            medida is None or medida[0] < 0
            or (paso == "masa" and medida[0] == 0)
            or (medida[1] is not None and medida[1] < 0)
        ):
            nombre = "masa colgante" if paso == "masa" else "masa del resorte"
            return f"No pude leerlo. Indicá la **{nombre}** en g o kg (ej.: **9,7 ± 0,1 g**)."
        valor_g, sigma_g = medida
        if paso == "masa":
            st.session_state["masa_chat_analisis_g"] = valor_g
            if sigma_g is not None:
                st.session_state["sigma_masa_chat_analisis_g"] = sigma_g
            st.session_state["paso_datos_chat"] = "masa_resorte"
            return "Anoté la masa colgante. ¿Cuánto pesa el resorte? Podés responder **desconozco** si querés aproximarlo a cero."

        st.session_state["masa_resorte_chat_analisis_g"] = valor_g
        if sigma_g is not None:
            st.session_state["sigma_masa_resorte_chat_analisis_g"] = sigma_g
        st.session_state["masa_resorte_aproximada_chat"] = omitir_masa_resorte
        if paso == "masa_resorte_k":
            k_n_m, sigma_k = st.session_state["k_dinamica_chat"]
            sigma_resorte = (
                sigma_g if sigma_g is not None
                else st.session_state.get("sigma_masa_resorte_chat_analisis_g", 0.010)
            )
            try:
                masa_inferida = _inferir_masa_colgante_chat(
                    k_n_m, sigma_k, valor_g, sigma_resorte,
                    st.session_state.get("diagnosticos_chat", []),
                )
            except ValueError as exc:
                return f"No puedo inferir una masa válida: {exc} Revisá k y las masas, o elegí ingresar la masa colgante."
            st.session_state["masa_chat_analisis_g"] = masa_inferida.n * 1000.0
            st.session_state["sigma_masa_chat_analisis_g"] = masa_inferida.s * 1000.0
            st.session_state["masa_inferida_chat_g"] = (
                masa_inferida.n * 1000.0, masa_inferida.s * 1000.0
            )
            st.session_state["masa_origen_chat"] = "inferida desde k dinámica medida"
            st.session_state["firma_masa_inferida_chat"] = _firma_ajuste_chat(videos_actuales)
            st.session_state["k_dinamica_ingresada_chat"] = {
                "valor": k_n_m, "incerteza": sigma_k, "unidad": "N/m"
            }
            resultado_masa = (
                f"Con k y los ajustes del video, la masa colgante estimada es "
                f"{masa_inferida.n * 1000:.4g} ± {masa_inferida.s * 1000:.2g} g. "
            )
        else:
            st.session_state["masa_origen_chat"] = "ingresada como medición"
            st.session_state.pop("k_dinamica_ingresada_chat", None)
            resultado_masa = ""
        st.session_state["paso_datos_chat"] = None
        st.session_state["masas_confirmadas_chat"] = True
        if omitir_masa_resorte:
            resultado_masa += (
                "Tomé la masa del resorte como cero (aproximación). "
            )
        pendiente_marcado = _preparar_analisis_chat(videos_actuales)
        if pendiente_marcado:
            return resultado_masa + pendiente_marcado
        return resultado_masa + "Listo, genero el informe con las trayectorias guardadas."

    if not _es_pedido_analisis(mensaje):
        if _es_consulta_fisica_chat(mensaje):
            return responder_chat_bibliografia(mensaje)
        return _mensaje_fuera_de_alcance()

    pendientes_marcado = _estado_preparacion_chat(videos_actuales)
    vista_tracking = _vista_tracking_actual(videos_actuales)
    if pendientes_marcado:
        explicacion = _explicar_datos_derivables(vista_tracking)
        faltantes = "\n".join(f"- {pendiente.capitalize()}" for pendiente in pendientes_marcado)
        return f"{explicacion}\n\n**Antes de seguir:**\n{faltantes}\nDespués, escribí **analizar**."

    diagnosticos, errores_tracking = _obtener_diagnosticos_chat(videos_actuales)
    if errores_tracking:
        return "No pude obtener la trayectoria de todos los videos: " + "; ".join(errores_tracking) + ". Corregí esos puntos o el método de seguimiento y volvé a escribir «analizar»."
    explicacion = _explicar_datos_derivables(vista_tracking, diagnosticos)

    pendientes = _pendientes_analisis_chat(videos_actuales)
    if pendientes:
        faltantes = "\n".join(f"- {pendiente.capitalize()}" for pendiente in pendientes)
        if not st.session_state.get("longitud_confirmada_chat", False):
            st.session_state["paso_datos_chat"] = "regla"
        elif not st.session_state.get("masas_confirmadas_chat", False):
            st.session_state["paso_datos_chat"] = "fuente_dinamica"
        return f"{explicacion}\n\n**Antes de analizar:**\n{faltantes}\nCompletalos y volvé a escribir «analizar»."

    st.session_state["analisis_ocupado"] = True
    return "Los datos requeridos están cargados. Voy a generar el informe; cada video se seguirá una sola vez y se reutilizará cualquier trayectoria ya guardada."


if not st.session_state.get("interfaz_cargada", False):
    skeleton_interfaz = st.empty()
    with skeleton_interfaz.container():
        st.markdown(
            """
            <style>
            .resorte-skeleton-screen {
                position: fixed;
                inset: 0;
                z-index: 999999;
                display: flex;
                justify-content: center;
                overflow-y: auto;
                padding: 2rem;
                background: var(--app-bg);
            }
            .resorte-skeleton-layout {
                display: grid !important;
                grid-template-columns: minmax(0, 1.55fr) minmax(0, 0.95fr) !important;
                gap: 1.5rem;
                width: 100%;
                max-width: 1680px;
                margin: auto;
                align-items: start;
            }
            .resorte-skeleton-panel {
                min-width: 0;
                width: 100%;
                text-align: left;
            }
            .resorte-skeleton-block,
            .resorte-skeleton-box,
            .resorte-skeleton-input {
                background: var(--app-surface-2);
                border: 1px solid var(--app-border);
                border-radius: 0.55rem;
                animation: resorte-pulse 1.25s ease-in-out infinite alternate;
            }
            .resorte-skeleton-block { height: 0.9rem; margin: 0.8rem 0; }
            .resorte-skeleton-block.title { height: 1.45rem; width: 72%; }
            .resorte-skeleton-block.section-title { height: 1.15rem; width: 42%; margin-top: 1.5rem; }
            .resorte-skeleton-block.short { width: 48%; }
            .resorte-skeleton-box { box-sizing: border-box; width: 100%; padding: 1rem; }
            .resorte-skeleton-history { height: min(70vh, 760px); }
            .resorte-skeleton-bubble { height: 3.3rem; margin: 0.8rem 0; border-radius: 0.8rem; }
            .resorte-skeleton-bubble.short { width: 72%; }
            .resorte-skeleton-input { height: 2.7rem; margin-top: 0.9rem; }
            .resorte-skeleton-upload { height: 5rem; }
            .resorte-skeleton-preview { height: min(22rem, 38vh); margin: 0.8rem 0; }
            .resorte-skeleton-control { height: 3rem; margin: 0.5rem 0; }
            .resorte-skeleton-input-row {
                display: grid;
                grid-template-columns: repeat(3, minmax(0, 1fr));
                gap: 0.8rem;
            }
            .resorte-skeleton-input-row .resorte-skeleton-input { margin-top: 0; }
            .resorte-skeleton-button { width: 11rem; height: 2.8rem; margin: 1rem 0; }
            @keyframes resorte-pulse {
                from { opacity: 0.42; }
                to { opacity: 0.9; }
            }
            @media (max-width: 700px) {
                .resorte-skeleton-layout { grid-template-columns: 1fr !important; gap: 1rem; }
                .resorte-skeleton-screen { padding: 1rem; }
                .resorte-skeleton-history { height: 10rem; }
                .resorte-skeleton-input-row { grid-template-columns: 1fr; }
            }
            @media (prefers-reduced-motion: reduce) {
                .resorte-skeleton-block,
                .resorte-skeleton-box,
                .resorte-skeleton-input { animation: none; opacity: 0.65; }
            }
            </style>
            <div class="resorte-skeleton-screen" aria-hidden="true">
              <div class="resorte-skeleton-layout">
                <section class="resorte-skeleton-panel">
                  <div class="resorte-skeleton-block title"></div>
                  <div class="resorte-skeleton-block short"></div>
                  <div class="resorte-skeleton-box resorte-skeleton-history">
                    <div class="resorte-skeleton-bubble short resorte-skeleton-box"></div>
                    <div class="resorte-skeleton-bubble resorte-skeleton-box"></div>
                    <div class="resorte-skeleton-bubble short resorte-skeleton-box"></div>
                  </div>
                  <div class="resorte-skeleton-input"></div>
                </section>
                <section class="resorte-skeleton-panel">
                  <div class="resorte-skeleton-block section-title"></div>
                  <div class="resorte-skeleton-box resorte-skeleton-preview"></div>
                  <div class="resorte-skeleton-box resorte-skeleton-control"></div>
                  <div class="resorte-skeleton-input-row">
                    <div class="resorte-skeleton-input"></div>
                    <div class="resorte-skeleton-input"></div>
                    <div class="resorte-skeleton-input"></div>
                  </div>
                </section>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

_progreso_analisis_chat = {"barra": None}


@st.fragment
def mostrar_chat():
    _progreso_analisis_chat["barra"] = None
    _inyectar_tema_interfaz()
    videos_actuales = st.session_state.get("videos_experimento") or []
    bienvenida_chat = BIENVENIDA_CHAT
    st.session_state.setdefault(
        "conversacion_analisis",
        [{
            "role": "assistant",
            "content": bienvenida_chat,
        }],
    )
    if st.session_state.conversacion_analisis and st.session_state.conversacion_analisis[0].get("role") == "assistant":
        st.session_state.conversacion_analisis[0]["content"] = bienvenida_chat
    if st.session_state.get("analisis_ocupado", False) and not any(
        mensaje.get("tipo") == "analisis_en_curso"
        for mensaje in st.session_state.conversacion_analisis
    ):
        _agregar_mensaje_chat(
            "assistant",
            "Estoy leyendo los videos y analizando el movimiento. El chat queda disponible cuando termine.",
            tipo="analisis_en_curso",
        )
    if videos_actuales:
        for mensaje in reversed(st.session_state.conversacion_analisis):
            if (
                mensaje.get("role") == "assistant"
                and mensaje.get("content", "").startswith("Recibí ")
            ):
                mensaje.setdefault("acciones_preparacion", True)
                break
    indice_ultima_accion_preparacion = next(
        (
            indice
            for indice in range(len(st.session_state.conversacion_analisis) - 1, -1, -1)
            if st.session_state.conversacion_analisis[indice].get("acciones_preparacion")
        ),
        None,
    )
    pila_chat = ExitStack()
    indice_columna, chat_columna = st.columns(
        [0.06, 0.94], gap="small", wrap=False
    )
    with indice_columna:
        indice_preguntas = st.empty()
    with chat_columna:
        pila_chat.enter_context(st.container(border=True, key="chat_panel"))
        with st.container(key="chat_header"):
            columna_marca_chat, columna_titulo_chat, columna_tema_chat = st.columns(
                [0.9, 7.4, 1.7], vertical_alignment="center", gap="small"
            )
            with columna_marca_chat:
                st.markdown(
                    '<div class="marca-laboratorio" aria-label="Laboratorio de resortes">LR</div>',
                    unsafe_allow_html=True,
                )
            with columna_titulo_chat:
                st.subheader("Laboratorio de Resortes")
            with columna_tema_chat:
                tema_actual = st.session_state.get("tema_interfaz", "claro")
                with st.container(
                    horizontal=True,
                    horizontal_alignment="right",
                    gap="small",
                ):
                    st.button(
                        ":material/light_mode:",
                        key="tema_claro_chat",
                        type="primary" if tema_actual == "claro" else "secondary",
                        help="Cambiar al modo claro",
                        on_click=_seleccionar_tema_interfaz,
                        args=("claro",),
                        width="content",
                    )
                    st.button(
                        ":material/dark_mode:",
                        key="tema_oscuro_chat",
                        type="primary" if tema_actual == "oscuro" else "secondary",
                        help="Cambiar al modo oscuro",
                        on_click=_seleccionar_tema_interfaz,
                        args=("oscuro",),
                        width="content",
                    )
        st.caption(
            "Análisis de videos y consultas bibliográficas. Adjuntá videos en el cuadro "
            "de mensaje o escribí una pregunta."
        )
        historial_chat = st.container(
            height=460,
            border=False,
            key="historial_conversacion_chat",
            autoscroll=True,
        )
        accion_layout = False
        with historial_chat:
            for indice, mensaje in enumerate(st.session_state.conversacion_analisis):
                if mensaje["role"] == "user":
                    st.markdown(
                        f'<span id="pregunta-chat-{indice}"></span>',
                        unsafe_allow_html=True,
                    )
                avatar_mensaje = AVATAR_LABORATORIO if mensaje["role"] == "assistant" else None
                with st.chat_message(mensaje["role"], avatar=avatar_mensaje):
                    if mensaje.get("tipo") == "analisis_en_curso":
                        st.write(mensaje["content"])
                        _progreso_analisis_chat["barra"] = st.progress(0, text="0%")
                    else:
                        st.write(mensaje["content"])
                    if mensaje.get("imagenes"):
                        _mostrar_imagenes_chat(
                            mensaje.get("imagenes"),
                            mensaje.get("firma_analisis"),
                            videos_actuales,
                        )
                    if (
                        mensaje.get("acciones_preparacion")
                        and indice == indice_ultima_accion_preparacion
                        and videos_actuales
                        and not st.session_state.get("mostrar_calibracion_chat", False)
                        and not st.session_state.get("analisis_ocupado", False)
                    ):
                        if st.button(
                            mensaje.get(
                                "etiqueta_accion_preparacion",
                                "Abrir preparación del video",
                            ),
                            key=f"accion_preparacion_mensaje_{indice}",
                            icon=":material/tune:",
                            help="Abrir la etapa actual de preparación",
                            width="stretch",
                        ):
                            st.session_state["mostrar_calibracion_chat"] = True
                            st.session_state["informe_analisis_abierto"] = False
                            accion_layout = True
                    if (
                        mensaje.get("acciones_analisis")
                        and st.session_state.get("ultimo_analisis")
                    ):
                        columna_informe, columna_calibrar = st.columns(2)
                        etiqueta_informe = (
                            "Ocultar informe"
                            if st.session_state.get("informe_analisis_abierto", False)
                            else "Ver informe"
                        )
                        if columna_informe.button(
                            etiqueta_informe,
                            key=f"accion_informe_mensaje_{indice}",
                            icon=(
                                ":material/visibility_off:"
                                if st.session_state.get("informe_analisis_abierto", False)
                                else ":material/visibility:"
                            ),
                            width="stretch",
                        ):
                            st.session_state["informe_analisis_abierto"] = (
                                not st.session_state.get("informe_analisis_abierto", False)
                            )
                            st.session_state["mostrar_calibracion_chat"] = False
                            accion_layout = True
                        if columna_calibrar.button(
                            "Volver a calibrar",
                            key=f"accion_calibrar_mensaje_{indice}",
                            icon=":material/tune:",
                            width="stretch",
                        ):
                            st.session_state["informe_analisis_abierto"] = False
                            st.session_state["mostrar_calibracion_chat"] = True
                            accion_layout = True

        if accion_layout:
            pila_chat.close()
            st.rerun(scope="app")

        entrada_chat = st.chat_input(
            "Escribí tu mensaje o adjuntá un video…",
            key="entrada_chat_analisis",
            accept_file="multiple",
            file_type=["mp4", "avi", "mov", "mkv"],
            max_upload_size=200,
            width="stretch",
        )
        if entrada_chat is not None:
            mensaje_texto = ""
            archivos = []
            necesita_actualizar_app = False
            if isinstance(entrada_chat, str):
                mensaje_texto = entrada_chat
            else:
                mensaje_texto = getattr(entrada_chat, "text", "") or ""
                archivos = list(getattr(entrada_chat, "files", []) or [])
            if archivos:
                anteriores = st.session_state.get("videos_experimento") or []
                _limpiar_estado_videos_chat(anteriores)
                st.session_state["videos_experimento"] = archivos
                st.session_state["firma_masas_chat"] = tuple(video.file_id for video in archivos)
                contenido_usuario = (
                    "Adjunto " + ("un video" if len(archivos) == 1 else f"{len(archivos)} videos")
                    + ": " + ", ".join(archivo.name for archivo in archivos) + "."
                )
                respuesta = _mensaje_videos_recibidos_chat(archivos)
                st.session_state["paso_datos_chat"] = "regla"
                st.session_state["mostrar_calibracion_chat"] = False
                st.session_state["etapa_preparacion_chat"] = "regla"
                _agregar_mensaje_chat("user", contenido_usuario)
                _agregar_mensaje_chat(
                    "assistant", respuesta, acciones_preparacion=True
                )
                necesita_actualizar_app = True
            if mensaje_texto.strip():
                _agregar_mensaje_chat("user", mensaje_texto)
                claves_interfaz = (
                    "mostrar_calibracion_chat",
                    "analisis_ocupado",
                    "longitud_regla_chat_m",
                    "sigma_longitud_regla_chat_m",
                    "longitud_confirmada_chat",
                    "firma_regla_confirmada_chat",
                    "masa_chat_analisis_g",
                    "sigma_masa_chat_analisis_g",
                    "masa_resorte_chat_analisis_g",
                    "sigma_masa_resorte_chat_analisis_g",
                    "masa_resorte_aproximada_chat",
                    "masas_confirmadas_chat",
                    "modo_datos_dinamica_chat",
                    "k_dinamica_chat",
                    "k_dinamica_ingresada_chat",
                    "masa_inferida_chat_g",
                    "masa_origen_chat",
                    "firma_masa_inferida_chat",
                )
                analisis_ocupado_antes = st.session_state.get(
                    "analisis_ocupado", False
                )
                estado_anterior = tuple(
                    st.session_state.get(clave) for clave in claves_interfaz
                )
                analisis_iniciado = not analisis_ocupado_antes and st.session_state.get(
                    "analisis_ocupado", False
                )
                with historial_chat:
                    indice_mensaje = len(st.session_state.conversacion_analisis) - 1
                    st.markdown(
                        f'<span id="pregunta-chat-{indice_mensaje}"></span>',
                        unsafe_allow_html=True,
                    )
                    with st.chat_message("user", avatar=None):
                        st.write(mensaje_texto)
                    with st.chat_message("assistant", avatar=AVATAR_LABORATORIO):
                        with st.spinner("Buscando respuesta…"):
                            respuesta = responder_chat_inicial(mensaje_texto)
                        (
                            contenido_respuesta,
                            imagenes_respuesta,
                            firma_respuesta,
                        ) = _partes_respuesta_chat(respuesta)
                        if analisis_iniciado:
                            contenido_respuesta = (
                                "Estoy leyendo los videos y analizando el movimiento. "
                                "El chat queda disponible cuando termine."
                            )
                        st.write(contenido_respuesta)
                        _mostrar_imagenes_chat(
                            imagenes_respuesta,
                            firma_respuesta,
                            st.session_state.get("videos_experimento") or [],
                        )
                metadatos_respuesta = {}
                if imagenes_respuesta:
                    metadatos_respuesta = {
                        "imagenes": imagenes_respuesta,
                        "firma_analisis": firma_respuesta,
                    }
                if analisis_iniciado:
                    metadatos_respuesta["tipo"] = "analisis_en_curso"
                _agregar_mensaje_chat(
                    "assistant", contenido_respuesta, **metadatos_respuesta
                )
                estado_actual = tuple(
                    st.session_state.get(clave) for clave in claves_interfaz
                )
                necesita_actualizar_app = (
                    necesita_actualizar_app or estado_actual != estado_anterior
                )
            if necesita_actualizar_app:
                pila_chat.close()
                st.rerun(scope="app")
        indice_preguntas.markdown(
            _indice_preguntas_chat(st.session_state.conversacion_analisis),
            unsafe_allow_html=True,
        )
    pila_chat.close()


hay_panel_analisis = bool(
    not st.session_state.get("analisis_ocupado", False)
    and (
        (
            st.session_state.get("videos_experimento")
            and st.session_state.get("mostrar_calibracion_chat", False)
        )
        or st.session_state.get("error_analisis")
        or (
            st.session_state.get("ultimo_analisis")
            and st.session_state.get("informe_analisis_abierto", False)
        )
    )
)

st.markdown(
    """
    <style>
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stHeader"] {
        background: var(--app-bg) !important;
        color: var(--app-fg) !important;
    }
    body {
        background: var(--app-bg) !important;
        color: var(--app-fg) !important;
    }
    .stMarkdown,
    .stText,
    h1, h2, h3, h4, h5, h6,
    p, li, label,
    div[data-testid="stMarkdownContainer"],
    div[data-testid="stWidgetLabel"] {
        color: var(--app-fg) !important;
    }
    .stCaption {
        color: var(--app-fg) !important;
    }
    .marca-laboratorio {
        display: grid;
        place-items: center;
        width: 2.1rem;
        height: 2.1rem;
        border-radius: 6px;
        background: var(--app-accent) !important;
        color: var(--app-accent-ink) !important;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
    }
    .st-key-chat_header [data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap !important;
        align-items: center !important;
        gap: 0.5rem !important;
    }
    .st-key-chat_header [data-testid="stColumn"]:first-child {
        flex: 0 0 2.5rem !important;
        width: 2.5rem !important;
        min-width: 2.5rem !important;
    }
    .st-key-chat_header [data-testid="stColumn"]:nth-child(2) {
        flex: 1 1 0% !important;
        width: auto !important;
        min-width: 0 !important;
    }
    .st-key-chat_header [data-testid="stColumn"]:last-child {
        flex: 0 0 5.2rem !important;
        width: 5.2rem !important;
        min-width: 5.2rem !important;
    }
    .st-key-chat_header h3 {
        white-space: nowrap !important;
    }
    .st-key-chat_layout_with_report .st-key-chat_header h3 {
        font-size: 1.15rem !important;
        line-height: 1.2 !important;
    }
    :is(.st-key-tema_claro_chat, .st-key-tema_oscuro_chat) button {
        min-height: 2rem !important;
        padding: 0.2rem 0.35rem !important;
        font-size: 0.75rem !important;
    }
    ::selection {
        background: var(--app-accent) !important;
        color: var(--app-accent-ink) !important;
    }
    button, input, textarea {
        font-family: inherit !important;
        accent-color: var(--app-accent) !important;
    }
    div[data-testid="stButton"] button,
    div[data-testid="stDownloadButton"] button,
    div[data-testid="stFormSubmitButton"] button,
    div[data-testid="stDataFrame"] button {
        background: var(--app-surface-2) !important;
        color: var(--app-fg) !important;
        border: 1px solid var(--app-border) !important;
        border-radius: 6px !important;
        box-shadow: none !important;
    }
    div[data-testid="stButton"] button[kind="primary"],
    div[data-testid="stDownloadButton"] button[kind="primary"],
    div[data-testid="stFormSubmitButton"] button[kind="primary"] {
        background: var(--app-accent) !important;
        color: var(--app-accent-ink) !important;
        border-color: var(--app-accent) !important;
    }
    div[data-testid="stButton"] button:hover:not(:disabled),
    div[data-testid="stDownloadButton"] button:hover:not(:disabled),
    div[data-testid="stFormSubmitButton"] button:hover:not(:disabled),
    div[data-testid="stDataFrame"] button:hover:not(:disabled) {
        border-color: var(--app-accent) !important;
    }
    div[data-testid="stTextInput"] input,
    div[data-testid="stNumberInput"] input,
    div[data-testid="stChatInput"] textarea,
    textarea {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border-color: var(--app-border) !important;
    }
    div[data-testid="stTextInput"] > div,
    div[data-testid="stNumberInput"] > div,
    div[data-testid="stSelectbox"] > div,
    div[data-testid="stChatInput"],
    div[data-testid="stChatInput"] > div {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border-color: var(--app-border) !important;
        border-radius: 6px !important;
    }
    div[data-testid="stSelectbox"] [data-baseweb="select"],
    div[data-baseweb="popover"],
    div[data-baseweb="menu"],
    [role="listbox"] {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border-color: var(--app-border) !important;
    }
    [role="option"] {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
    }
    [role="option"]:hover,
    [role="option"][aria-selected="true"] {
        background: var(--app-surface-2) !important;
        color: var(--app-fg) !important;
    }
    div[data-testid="stChatInput"] textarea::placeholder,
    div[data-testid="stTextInput"] input::placeholder,
    div[data-testid="stNumberInput"] input::placeholder {
        color: var(--app-muted) !important;
        opacity: 1 !important;
    }
    div[data-testid="stChatInput"] button {
        background: var(--app-accent) !important;
        color: var(--app-accent-ink) !important;
        border-color: var(--app-accent) !important;
    }
    div[data-testid="stNumberInput"] button {
        background: var(--app-surface-2) !important;
        color: var(--app-fg) !important;
        border-color: var(--app-border) !important;
    }
    div[data-testid="stRadio"] label,
    div[data-testid="stCheckbox"] label,
    div[data-testid="stToggle"] label,
    div[data-testid="stSlider"] {
        color: var(--app-fg) !important;
    }
    div[data-testid="stSegmentedControl"] {
        background: var(--app-surface-2) !important;
        border: 1px solid var(--app-border) !important;
        border-radius: 6px !important;
        padding: 2px !important;
    }
    div[data-testid="stSegmentedControl"] [role="radio"],
    div[data-testid="stSegmentedControl"] button {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border: 1px solid var(--app-border) !important;
        border-radius: 4px !important;
        font-weight: 600 !important;
    }
    div[data-testid="stSegmentedControl"] [aria-checked="true"],
    div[data-testid="stSegmentedControl"] [aria-selected="true"],
    div[data-testid="stSegmentedControl"] [data-checked="true"] {
        background: var(--app-accent) !important;
        color: var(--app-accent-ink) !important;
        border-color: var(--app-accent) !important;
    }
    div[data-testid="stButtonGroup"] {
        background: var(--app-surface-2) !important;
        border: 1px solid var(--app-border-strong) !important;
        border-radius: 6px !important;
        padding: 2px !important;
    }
    div[data-testid="stButtonGroup"] [data-variant="segmented_control"] {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border: 1px solid var(--app-border-strong) !important;
        border-radius: 4px !important;
        font-weight: 600 !important;
    }
    div[data-testid="stButtonGroup"] [data-variant="segmented_control"][data-selected] {
        background: var(--app-accent) !important;
        color: var(--app-accent-ink) !important;
        border-color: var(--app-accent) !important;
    }
    div[data-testid="stExpander"] details {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border: 1px solid var(--app-border) !important;
        border-radius: 8px !important;
    }
    div[data-testid="stExpander"] summary {
        color: var(--app-fg) !important;
    }
    div[data-testid="stFileUploader"] {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border-color: var(--app-border) !important;
    }
    div[data-testid="stChatMessageAvatarUser"] {
        display: none !important;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) > div:first-child {
        display: none !important;
    }
    div[data-testid="stChatMessage"] {
        background: transparent !important;
        border-left: 2px solid var(--app-border) !important;
        border-radius: 0 !important;
        padding-left: 0.75rem !important;
        color: var(--app-fg) !important;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        display: flex !important;
        width: 100% !important;
        justify-content: flex-end !important;
        border: 0 !important;
        padding: 0.25rem 0 !important;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"])
        > [data-testid="stChatMessageContent"] {
        display: flex !important;
        align-items: center !important;
        box-sizing: border-box !important;
        flex: 0 1 auto !important;
        width: fit-content !important;
        max-width: 85% !important;
        min-height: 3rem !important;
        margin-left: auto !important;
        margin-right: 0 !important;
        padding: 0.65rem 1rem !important;
        background: var(--app-user-bubble) !important;
        color: var(--app-user-bubble-ink) !important;
        border: 1px solid var(--app-user-bubble-border) !important;
        border-radius: 1rem 1rem 0.25rem 1rem !important;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"])
        > [data-testid="stChatMessageContent"] :is(p, li, span, strong, em) {
        color: var(--app-user-bubble-ink) !important;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"])
        > [data-testid="stChatMessageContent"] p {
        margin: 0 !important;
        line-height: 1.45 !important;
    }
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"])
        > [data-testid="stChatMessageContent"] p + p {
        margin-top: 0.5rem !important;
    }
    .st-key-chat_panel,
    .st-key-historial_conversacion_chat,
    .st-key-herramientas_calibracion_chat_1,
    .st-key-preparacion_video_scroll,
    .st-key-informe_analisis_scroll {
        background: var(--app-surface) !important;
        color: var(--app-fg) !important;
        border-color: var(--app-border) !important;
        border-radius: 8px !important;
    }
    div[data-testid="stAlert"],
    div[data-testid="stStatusWidget"] {
        background: var(--app-surface-2) !important;
        color: var(--app-fg) !important;
        border-color: var(--app-border) !important;
    }
    .block-container {
        color: var(--app-fg) !important;
        width: 100% !important;
        max-width: 1680px !important;
        margin-left: auto !important;
        margin-right: auto !important;
        box-sizing: border-box !important;
        padding-left: 1.5rem;
        padding-right: 1.5rem;
        padding-top: 0.75rem !important;
        padding-bottom: 0.5rem !important;
    }
    div[data-testid="stNumberInput"] { max-width: 170px !important; }
    div[data-testid="stSelectbox"] { max-width: 230px !important; }
    div[data-testid="stTextInput"] { max-width: 320px !important; }
    body .stApp div[data-testid="stLayoutWrapper"][height="460px"]:has(.st-key-historial_conversacion_chat) {
        height: clamp(120px, calc(100vh - 330px), 460px) !important;
        height: clamp(120px, calc(100dvh - 330px), 460px) !important;
        min-height: clamp(120px, calc(100dvh - 330px), 460px) !important;
        max-height: clamp(120px, calc(100dvh - 330px), 460px) !important;
    }
    body .stApp div[data-testid="stVerticalBlock"].st-key-historial_conversacion_chat[height] {
        height: clamp(120px, calc(100vh - 330px), 460px) !important;
        height: clamp(120px, calc(100dvh - 330px), 460px) !important;
        min-height: clamp(120px, calc(100dvh - 330px), 460px) !important;
        max-height: clamp(120px, calc(100dvh - 330px), 460px) !important;
    }
    .st-key-chat_layout_full_width .st-key-chat_panel {
        width: 100% !important;
        max-width: 900px !important;
        margin-left: auto !important;
        margin-right: auto !important;
    }
    .st-key-chat_layout_with_panel .st-key-chat_panel {
        width: 700px !important;
        max-width: 100% !important;
        margin-left: 0 !important;
        margin-right: auto !important;
        min-width: 0 !important;
        overflow-x: hidden !important;
    }
    .st-key-chat_layout_with_report .st-key-chat_panel {
        width: 560px !important;
        max-width: 100% !important;
        margin-left: 0 !important;
        margin-right: auto !important;
        min-width: 0 !important;
        overflow-x: hidden !important;
    }
    .st-key-chat_layout_full_width .st-key-chat_panel {
        box-sizing: border-box !important;
        overflow-x: hidden !important;
    }
    .st-key-herramientas_calibracion_chat_1,
    .st-key-preparacion_video_scroll,
    .st-key-informe_analisis_scroll {
        max-width: 100% !important;
        overflow-x: hidden !important;
        box-sizing: border-box !important;
    }
    body .stApp div[data-testid="stLayoutWrapper"][height="600px"]:has(.st-key-preparacion_video_scroll) {
        height: min(600px, calc(100vh - 190px)) !important;
        height: min(600px, calc(100dvh - 190px)) !important;
        min-height: min(600px, calc(100dvh - 190px)) !important;
        max-height: min(600px, calc(100dvh - 190px)) !important;
    }
    body .stApp div[data-testid="stVerticalBlock"].st-key-preparacion_video_scroll[height] {
        height: min(600px, calc(100vh - 190px)) !important;
        height: min(600px, calc(100dvh - 190px)) !important;
        min-height: min(600px, calc(100dvh - 190px)) !important;
        max-height: min(600px, calc(100dvh - 190px)) !important;
        overflow-y: auto !important;
    }
    .st-key-herramientas_calibracion_chat_0 {
        display: none !important;
    }
    .st-key-ejecucion_analisis_sin_panel {
        display: none !important;
    }
    .chat-question-index {
        position: sticky;
        top: 0.5rem;
        z-index: 1;
        display: flex;
        flex-direction: column;
        align-items: stretch;
        width: 100%;
        max-width: 4.5rem;
        max-height: 460px;
        overflow-y: auto;
        overflow-x: hidden;
        scrollbar-width: none;
        -ms-overflow-style: none;
        overscroll-behavior: contain;
        box-sizing: border-box;
        padding: 0.5rem 0;
        background: var(--app-surface);
        border: 1px solid var(--app-border);
        border-radius: 6px;
    }
    .chat-question-index::-webkit-scrollbar { display: none; }
    .chat-question-index-title {
        position: sticky;
        top: 0;
        z-index: 1;
        display: grid;
        place-items: center;
        padding: 0.35rem 0.15rem;
        background: var(--app-surface);
        border-bottom: 1px solid var(--app-border);
        color: var(--app-muted);
    }
    .chat-history-icon {
        display: block;
        width: 1.05rem;
        height: 1.05rem;
        fill: currentColor;
    }
    .chat-question-index-items {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 0.35rem;
        padding-top: 0.35rem;
    }
    [id^="pregunta-chat-"] { scroll-margin-top: 1rem; }
    .chat-question-index a {
        display: grid;
        flex: 0 0 auto;
        width: 1.75rem;
        height: 1.75rem;
        place-items: center;
        border-radius: 50%;
        color: var(--app-fg);
        font-size: 0.8rem;
        font-weight: 600;
        line-height: 1;
        opacity: 0.75;
        text-decoration: none;
    }
    .chat-question-index a:hover,
    .chat-question-index a:focus-visible {
        opacity: 1;
        background: var(--app-surface-2);
        transform: scale(1.1);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def mostrar_panel_analisis(barra_progreso_chat=None):
    if st.session_state.get("analisis_ocupado", False):
        st.session_state["mostrar_calibracion_chat"] = False
        st.session_state["informe_analisis_abierto"] = False

    def leer_lista(texto, nombre):
        if not texto.strip():
            return None
        try:
            return [float(valor.strip()) for valor in texto.split(",") if valor.strip()]
        except ValueError as exc:
            raise ValueError(f"{nombre}: ingresá números separados por comas.") from exc


    METODO_PUNTO = "Punto marcado · flujo óptico"
    METODO_MOG2 = "MOG2 · detección de movimiento"


    @st.cache_data(show_spinner=False)
    def primer_cuadro_video(contenido, nombre):
        """Decodifica una sola vez el cuadro de vista previa por archivo subido."""
        with tempfile.TemporaryDirectory(prefix="resorte-vista-") as temp_dir:
            ruta = Path(temp_dir) / Path(nombre).name
            ruta.write_bytes(contenido)
            captura = cv2.VideoCapture(str(ruta))
            ok, cuadro = captura.read()
            captura.release()
            if not ok:
                return None, None
            alto, ancho = cuadro.shape[:2]
            return cv2.cvtColor(cuadro, cv2.COLOR_BGR2RGB), (ancho, alto)


    @st.cache_data(show_spinner=False)
    def metadatos_video_chat(contenido, nombre):
        with tempfile.TemporaryDirectory(prefix="resorte-metadatos-") as temp_dir:
            ruta = Path(temp_dir) / Path(nombre).name
            ruta.write_bytes(contenido)
            captura = cv2.VideoCapture(str(ruta))
            ancho = int(captura.get(cv2.CAP_PROP_FRAME_WIDTH))
            alto = int(captura.get(cv2.CAP_PROP_FRAME_HEIGHT))
            cuadros = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = float(captura.get(cv2.CAP_PROP_FPS))
            captura.release()
        return {
            "ancho_px": ancho or None,
            "alto_px": alto or None,
            "cuadros": cuadros or None,
            "fps_declarado": fps if fps > 0 else None,
        }

    @st.cache_data(show_spinner=False)
    def cuadro_video_en_t(contenido, nombre, instante_s):
        with tempfile.TemporaryDirectory(prefix="resorte-vista-t-") as temp_dir:
            ruta = Path(temp_dir) / Path(nombre).name
            ruta.write_bytes(contenido)
            captura = cv2.VideoCapture(str(ruta))
            captura.set(cv2.CAP_PROP_POS_MSEC, max(0.0, float(instante_s)) * 1000)
            ok, cuadro = captura.read()
            ancho = int(captura.get(cv2.CAP_PROP_FRAME_WIDTH))
            alto = int(captura.get(cv2.CAP_PROP_FRAME_HEIGHT))
            captura.release()
            if not ok:
                return None, None
            return cv2.cvtColor(cuadro, cv2.COLOR_BGR2RGB), (ancho, alto)


    def crear_video_tracking(contenido, nombre, punto_inicial, progreso=None, desde_s=0.0):
        """Genera una previsualización mp4 del seguimiento elegido."""
        with tempfile.TemporaryDirectory(prefix="resorte-tracking-") as temp_dir:
            ruta_video = Path(temp_dir) / Path(nombre).name
            ruta_salida = Path(temp_dir) / "tracking.mp4"
            ruta_video.write_bytes(contenido)

            captura = cv2.VideoCapture(str(ruta_video))
            fps = captura.get(cv2.CAP_PROP_FPS)
            ancho = int(captura.get(cv2.CAP_PROP_FRAME_WIDTH))
            alto = int(captura.get(cv2.CAP_PROP_FRAME_HEIGHT))
            captura.release()
            if fps <= 0 or ancho <= 0 or alto <= 0:
                raise RuntimeError("No se pudieron leer los datos del video para previsualizar el tracking.")

            escritor = cv2.VideoWriter(
                str(ruta_salida),
                cv2.VideoWriter_fourcc(*"avc1"),
                fps,
                (ancho, alto),
            )
            if not escritor.isOpened():
                escritor.release()
                raise RuntimeError("No se pudo crear el video de previsualización del tracking.")
            try:
                tabla = trackear(
                    str(ruta_video),
                    str(Path(temp_dir) / "tracking.csv"),
                    progreso=progreso,
                    frame_callback=escritor.write,
                    punto_inicial=punto_inicial,
                    desde_s=desde_s,
                )
            finally:
                escritor.release()

            if not ruta_salida.is_file() or ruta_salida.stat().st_size == 0:
                raise RuntimeError("El video de previsualización del tracking quedó vacío.")
            verificador = cv2.VideoCapture(str(ruta_salida))
            video_valido, _ = verificador.read()
            verificador.release()
            if not video_valido:
                raise RuntimeError("No se pudo verificar el video de previsualización del tracking.")
            preanalisis = {
                "filas": np.asarray(tabla).copy(),
                "seguimiento": dict(tabla.resumen),
                "metadatos": dict(getattr(tabla, "metadatos", {})),
                "nombre": Path(nombre).stem,
                "video": str(ruta_video),
            }
            return ruta_salida.read_bytes(), preanalisis


    videos = st.session_state.get("videos_experimento") or []
    mostrar_calibracion = st.session_state.get("mostrar_calibracion_chat", False)
    etapa_preparacion = st.session_state.get("etapa_preparacion_chat", "regla")
    if etapa_preparacion not in ETAPAS_PREPARACION_CHAT:
        etapa_preparacion = "regla"
        st.session_state["etapa_preparacion_chat"] = etapa_preparacion
    pila_herramientas = ExitStack()
    pila_herramientas.enter_context(
        st.container(key=f"herramientas_calibracion_chat_{int(mostrar_calibracion)}")
    )
    if videos and mostrar_calibracion:
        columna_titulo_preparacion, columna_cerrar_preparacion = st.columns(
            [5, 1], vertical_alignment="center"
        )
        columna_titulo_preparacion.subheader("Preparación del video")
        if columna_cerrar_preparacion.button(
            "Cerrar",
            key="cerrar_preparacion_video",
            icon=":material/close:",
            help="Cerrar la preparación y centrar el chat",
            width="stretch",
        ):
            st.session_state["mostrar_calibracion_chat"] = False
            pila_herramientas.close()
            st.rerun(scope="app")
        pila_herramientas.enter_context(
            st.container(height=600, key="preparacion_video_scroll")
        )
        indice_etapa = ETAPAS_PREPARACION_CHAT.index(etapa_preparacion)
        st.progress(
            (indice_etapa + 1) / len(ETAPAS_PREPARACION_CHAT),
            text=(
                f"Paso {indice_etapa + 1} de {len(ETAPAS_PREPARACION_CHAT)}: "
                f"{TITULOS_ETAPAS_PREPARACION_CHAT[etapa_preparacion]}"
            ),
        )
    if videos:
        st.caption("Videos adjuntados al chat: " + ", ".join(video.name for video in videos))
        metadatos_videos = []
        for video in videos:
            metadato = dict(metadatos_video_chat(video.getvalue(), video.name))
            metadato.update({
                "video": video.name,
                "file_id": getattr(video, "file_id", None),
                "size": getattr(video, "size", None),
                "type": getattr(video, "type", None),
            })
            metadatos_videos.append(metadato)
        st.session_state["video_metadatos_chat"] = metadatos_videos
        st.session_state["fps_declarados_chat"] = [
            {"video": metadato["video"], "fps": metadato["fps_declarado"]}
            for metadato in metadatos_videos
        ]
        texto_fps = ", ".join(
            f"{metadato['video']}: {metadato['fps_declarado']:.3f} fps"
            if metadato["fps_declarado"] else f"{metadato['video']}: sin declaración válida"
            for metadato in metadatos_videos
        )
        if etapa_preparacion in ("fps", "confirmacion"):
            st.caption("FPS declarados por el archivo (sin verificar): " + texto_fps)
        if st.button(
            "Quitar videos y empezar de nuevo",
            key="boton_quitar_videos_chat",
            icon=":material/restart_alt:",
        ):
            _limpiar_estado_videos_chat(videos)
            st.session_state["videos_experimento"] = []
            _agregar_mensaje_chat(
                "assistant", "Quité los videos del chat. Podés adjuntar otros cuando quieras."
            )
            pila_herramientas.close()
            st.rerun()

    st.subheader(TITULOS_ETAPAS_PREPARACION_CHAT[etapa_preparacion])
    frame_size = None
    indice_tracking = int(st.session_state.get("indice_video_tracking", 0) or 0)
    if videos and not 0 <= indice_tracking < len(videos):
        indice_tracking = 0
    video_seleccionado = videos[indice_tracking] if videos else None
    punto_guardado = (
        st.session_state.get(f"punto_tracking_{video_seleccionado.file_id}")
        if video_seleccionado
        else None
    )
    punto_tracking = (
        (punto_guardado["x"], punto_guardado["y"])
        if isinstance(punto_guardado, dict)
        else None
    )
    puntos_regla = []
    metodo_tracking = st.session_state.get("metodo_tracking", METODO_PUNTO)
    usar_punto_tracking = metodo_tracking == METODO_PUNTO
    firma_videos = tuple((video.file_id, video.name) for video in videos)
    algoritmo_tracking = (
        "punto-inicial-flujo-optico-v6-desde" if usar_punto_tracking else "mog2-v1"
    )
    if videos:
        frame_preview, frame_size = primer_cuadro_video(videos[0].getvalue(), videos[0].name)
        puntos_regla = st.session_state.get(
            f"puntos_regla_{videos[0].file_id}", []
        ) or []
        if etapa_preparacion == "regla" and frame_preview is None:
            st.error("No se pudo leer el primer cuadro del video para mostrar la regla.")
        elif etapa_preparacion == "regla":
            st.caption(f"Cuadro de referencia ({frame_size[0]} × {frame_size[1]} px)")
            st.caption(
                "Calibración: hacé clic en dos marcas de la regla cuya distancia real "
                "conozcas. Un tercer clic empieza de nuevo."
            )
            ok, imagen_regla = cv2.imencode(
                ".jpg", cv2.cvtColor(frame_preview, cv2.COLOR_RGB2BGR)
            )
            if not ok:
                raise RuntimeError("No se pudo preparar el cuadro para calibrar la regla.")
            imagen_regla_data = "data:image/jpeg;base64," + base64.b64encode(
                imagen_regla.tobytes()
            ).decode("ascii")
            clave_puntos_regla = f"puntos_regla_{videos[0].file_id}"
            if st.button(
                "Ampliar cuadro",
                key=f"ampliar_regla_{videos[0].file_id}",
            ):
                st.session_state["selector_zoom"] = {
                    "image_data": imagen_regla_data,
                    "image_width": frame_size[0],
                    "image_height": frame_size[1],
                    "selection_mode": "two_points",
                    "selected_points": st.session_state.get(clave_puntos_regla, []),
                    "selected_point": None,
                    "state_key": clave_puntos_regla,
                    "component_key": f"selector_regla_{videos[0].file_id}",
                }
                st.rerun(scope="app")
            clave_selector_regla = f"selector_regla_{videos[0].file_id}"
            if (
                st.session_state.get("selector_zoom", {}).get("component_key")
                != clave_selector_regla
            ):
                seleccion_regla = seleccionar_punto_tracking(
                    image_data=imagen_regla_data,
                    image_width=frame_size[0],
                    image_height=frame_size[1],
                    selection_mode="two_points",
                    selected_points=st.session_state.get(clave_puntos_regla, []),
                    selected_point=None,
                    display_width="100%",
                    tema=st.session_state.get("tema_interfaz", "claro"),
                    key=clave_selector_regla,
                )
                if isinstance(seleccion_regla, list) and len(seleccion_regla) <= 2:
                    if all(
                        isinstance(punto, dict)
                        and isinstance(punto.get("x"), int)
                        and isinstance(punto.get("y"), int)
                        and 0 <= punto["x"] < frame_size[0]
                        and 0 <= punto["y"] < frame_size[1]
                        for punto in seleccion_regla
                    ):
                        st.session_state[clave_puntos_regla] = seleccion_regla
            puntos_regla = st.session_state.get(clave_puntos_regla, []) or []
            if len(puntos_regla) == 1:
                st.info(
                    f"Extremo 1 seleccionado: ({puntos_regla[0]['x']}, "
                    f"{puntos_regla[0]['y']}) px. Ahora marcá el otro extremo."
                )
            elif len(puntos_regla) == 2:
                st.success(
                    f"Extremos seleccionados: ({puntos_regla[0]['x']}, {puntos_regla[0]['y']}) "
                    f"y ({puntos_regla[1]['x']}, {puntos_regla[1]['y']}) px."
                )

    sin_punto_propio = []
    if videos and etapa_preparacion == "seguimiento":
        metodo_tracking = st.segmented_control(
            "Método de seguimiento",
            options=[METODO_PUNTO, METODO_MOG2],
            default=METODO_PUNTO,
            required=True,
            key="metodo_tracking",
            persist_state="session",
            help="El punto marcado sigue rasgos alrededor del clic. MOG2 detecta movimiento en el cuadro completo.",
        )
        usar_punto_tracking = metodo_tracking == METODO_PUNTO
        algoritmo_tracking = (
            "punto-inicial-flujo-optico-v6-desde" if usar_punto_tracking else "mog2-v1"
        )
        col_video, col_boton = st.columns([3, 1])
        indice_tracking = col_video.selectbox(
            "Video para revisar",
            options=range(len(videos)),
            format_func=lambda indice: videos[indice].name,
            key="indice_video_tracking",
            persist_state="session",
        )
        video_seleccionado = videos[indice_tracking]
        clave_t_punto = f"instante_punto_{video_seleccionado.file_id}"
        clave_punto = f"punto_tracking_{video_seleccionado.file_id}"
        instante_punto = st.number_input("Instante del clic (s)", min_value=0.0, value=0.0,
                                         step=0.1, key=clave_t_punto,
                                         persist_state="session",
                                         on_change=lambda k=clave_punto: st.session_state.pop(k, None))
        cuadro_tracking, tamano_tracking = cuadro_video_en_t(
            video_seleccionado.getvalue(), video_seleccionado.name, instante_punto
        )
        if cuadro_tracking is None or tamano_tracking is None:
            st.error(f"No se pudo leer el cuadro de t={instante_punto:g} s para preparar el seguimiento.")
        elif usar_punto_tracking:
            st.caption(
                f"Hacé clic en el punto exacto de la masa en el cuadro de t = {instante_punto:g} s. "
                "El seguimiento arranca en ese píxel y continúa por flujo óptico, sin buscar el color rojo."
            )
            ok, imagen_jpeg = cv2.imencode(
                ".jpg", cv2.cvtColor(cuadro_tracking, cv2.COLOR_RGB2BGR)
            )
            if not ok:
                raise RuntimeError("No se pudo preparar el cuadro para seleccionar el punto de tracking.")
            imagen_data = "data:image/jpeg;base64," + base64.b64encode(
                imagen_jpeg.tobytes()
            ).decode("ascii")
            if st.button(
                "Ampliar cuadro",
                key=f"ampliar_tracking_{video_seleccionado.file_id}",
            ):
                st.session_state["selector_zoom"] = {
                    "image_data": imagen_data,
                    "image_width": tamano_tracking[0],
                    "image_height": tamano_tracking[1],
                    "selection_mode": "point",
                    "selected_points": [],
                    "selected_point": st.session_state.get(clave_punto),
                    "state_key": clave_punto,
                    "component_key": f"selector_{video_seleccionado.file_id}",
                }
                st.rerun(scope="app")
            clave_selector_tracking = f"selector_{video_seleccionado.file_id}"
            if (
                st.session_state.get("selector_zoom", {}).get("component_key")
                != clave_selector_tracking
            ):
                punto_seleccionado = seleccionar_punto_tracking(
                    image_data=imagen_data,
                    image_width=tamano_tracking[0],
                    image_height=tamano_tracking[1],
                    selected_point=st.session_state.get(clave_punto),
                    display_width="100%",
                    default=None,
                    tema=st.session_state.get("tema_interfaz", "claro"),
                    key=clave_selector_tracking,
                )
                if isinstance(punto_seleccionado, dict):
                    try:
                        x = int(punto_seleccionado["x"])
                        y = int(punto_seleccionado["y"])
                    except (KeyError, TypeError, ValueError):
                        st.session_state.pop(clave_punto, None)
                    else:
                        if 0 <= x < tamano_tracking[0] and 0 <= y < tamano_tracking[1]:
                            st.session_state[clave_punto] = {"x": x, "y": y}
            punto_guardado = st.session_state.get(clave_punto)
            if isinstance(punto_guardado, dict):
                punto_tracking = (punto_guardado["x"], punto_guardado["y"])
            if punto_tracking is not None:
                st.success(
                    f"Punto inicial seleccionado: ({punto_tracking[0]}, {punto_tracking[1]}) px. "
                    "Podés volver a hacer clic para cambiarlo."
                )
            else:
                st.info("Seleccioná el punto inicial de la masa para habilitar el tracking.")
        else:
            st.caption(
                "MOG2 detecta las regiones que se mueven en el cuadro completo. "
                "No hace falta marcar la masa."
            )

        if usar_punto_tracking:
            sin_punto_propio = [
                f"{video.name} (t={float(st.session_state.get('instante_punto_' + video.file_id, 0.0)):g} s)"
                for video in videos
                if not isinstance(st.session_state.get(f"punto_tracking_{video.file_id}"), dict)
            ]
            if sin_punto_propio:
                st.warning(
                    "Falta marcar la masa en el instante elegido de: "
                    + ", ".join(sin_punto_propio)
                    + ". Cada video debe tener su propio punto; no se reutiliza el punto de otro video."
                )

        if col_boton.button(
            "Ver seguimiento",
            type="secondary",
            disabled=usar_punto_tracking and punto_tracking is None,
        ):
            barra_tracking = st.progress(0, text="Preparando la vista del tracking…")

            def actualizar_progreso_tracking(actual, total):
                if total:
                    porcentaje = min(int(100 * actual / total), 99)
                    barra_tracking.progress(
                        porcentaje,
                        text=f"Procesando cuadro {actual:,} de {total:,} ({porcentaje}%)",
                    )
                else:
                    barra_tracking.progress(
                        0, text=f"Procesando cuadro {actual:,}… (duración no informada)"
                    )

            try:
                with st.spinner("Siguiendo la masa y preparando la vista…"):
                    video_tracking, preanalisis_tracking = crear_video_tracking(
                        video_seleccionado.getvalue(),
                        video_seleccionado.name,
                        punto_inicial=(punto_tracking if usar_punto_tracking else None),
                        progreso=actualizar_progreso_tracking,
                        desde_s=instante_punto,
                    )
                st.session_state["vista_tracking"] = {
                    "firma": firma_videos,
                    "indice": indice_tracking,
                    "formato": "mp4",
                    "algoritmo": algoritmo_tracking,
                    "metodo_tracking": metodo_tracking,
                    "punto_inicial": punto_tracking if usar_punto_tracking else None,
                    "instante_punto_s": float(instante_punto),
                    "video": video_tracking,
                    "resumen": preanalisis_tracking["seguimiento"],
                    "preanalisis": preanalisis_tracking,
                }
                barra_tracking.progress(100, text="Vista de tracking lista")
            except Exception as exc:
                barra_tracking.empty()
                st.error(f"No se pudo generar la vista de tracking: {type(exc).__name__}: {exc}")

        vista_tracking = st.session_state.get("vista_tracking")
        if (
            vista_tracking
            and vista_tracking["firma"] == firma_videos
            and vista_tracking["indice"] == indice_tracking
            and vista_tracking.get("algoritmo") == algoritmo_tracking
            and vista_tracking.get("metodo_tracking") == metodo_tracking
            and vista_tracking.get("punto_inicial") == (punto_tracking if usar_punto_tracking else None)
            and vista_tracking.get("instante_punto_s", 0.0) == float(instante_punto)
        ):
            resumen = vista_tracking["resumen"]
            if vista_tracking.get("video"):
                st.video(vista_tracking["video"], format="video/mp4")
            else:
                st.info(
                    "El seguimiento se calculó, pero este equipo no pudo codificar el video "
                    "de vista previa. El análisis puede continuar con los datos guardados."
                )
            st.caption(
                f"Método: {metodo_tracking} · "
                f"Detecciones: {resumen['detectados']}/{resumen['cuadros']} cuadros · "
                f"Sin detección: {resumen['perdidos']} · "
                f"Saltos descartados: {resumen['saltos_descartados']}. "
                "El círculo verde marca la posición seguida; rojo indica un cuadro perdido."
            )
            if resumen["cuadros"] and resumen["perdidos"] / resumen["cuadros"] > 0.05:
                st.warning(
                    "Se perdió más del 5 % del seguimiento. Revisá el método elegido, "
                    "la visibilidad de la masa y posibles oclusiones."
                )

    if not st.session_state.get("masas_preparacion_inicializadas", False):
        if st.session_state.get("masas_confirmadas_chat", False):
            st.session_state["masa_preparacion_texto"] = (
                f"{st.session_state['masa_chat_analisis_g']:g}"
            )
            st.session_state["sigma_masa_preparacion_texto"] = (
                f"{st.session_state['sigma_masa_chat_analisis_g']:g}"
            )
            st.session_state["masa_resorte_preparacion_texto"] = (
                f"{st.session_state['masa_resorte_chat_analisis_g']:g}"
            )
            st.session_state["sigma_masa_resorte_preparacion_texto"] = (
                f"{st.session_state['sigma_masa_resorte_chat_analisis_g']:g}"
            )
            st.session_state["masa_resorte_desconocida_preparacion"] = bool(
                st.session_state.get("masa_resorte_aproximada_chat", False)
            )
        st.session_state["masas_preparacion_inicializadas"] = True

    if etapa_preparacion == "datos":
        if (
            st.session_state.get("modo_datos_dinamica_chat") not in ("masa", "k")
            and st.session_state.get("masas_confirmadas_chat", False)
        ):
            st.session_state["modo_datos_dinamica_chat"] = (
                "k"
                if st.session_state.get("masa_origen_chat")
                == "inferida desde k dinámica medida"
                else "masa"
            )
        st.caption(
            "Elegí si vas a ingresar las masas o una k medida. Con k, la masa colgante "
            "se estima a partir de los videos; la masa del resorte es opcional y, si la "
            "desconocés, se aproxima a cero."
        )
        with st.container(horizontal=True):
            if st.button(
                "Ingresar masas",
                key="elegir_masas_preparacion",
                type=(
                    "primary"
                    if st.session_state.get("modo_datos_dinamica_chat") == "masa"
                    else "secondary"
                ),
            ):
                _seleccionar_modo_dinamica_preparacion("masa")
                st.rerun(scope="app")
            if st.button(
                "Ingresar k",
                key="elegir_k_preparacion",
                type=(
                    "primary"
                    if st.session_state.get("modo_datos_dinamica_chat") == "k"
                    else "secondary"
                ),
            ):
                _seleccionar_modo_dinamica_preparacion("k")
                st.rerun(scope="app")

        modo_dinamica = st.session_state.get("modo_datos_dinamica_chat")
        if modo_dinamica == "masa":
            st.caption(
                "Ingresá la masa colgante y la masa del resorte con sus incertidumbres. "
                "Si no conocés la masa del resorte, podés aproximarla a cero."
            )
            masa_resorte_desconocida = st.checkbox(
                "Desconozco la masa del resorte; aproximarla a cero",
                key="masa_resorte_desconocida_preparacion",
                persist_state="session",
            )
            columna_masa, columna_resorte = st.columns(2)
            with columna_masa:
                st.text_input(
                    "Masa colgante (g) *",
                    key="masa_preparacion_texto",
                    placeholder="Ej.: 64,5",
                    persist_state="session",
                )
                st.text_input(
                    "Incertidumbre de la masa colgante (g) *",
                    key="sigma_masa_preparacion_texto",
                    placeholder="Ej.: 0,1",
                    persist_state="session",
                )
            with columna_resorte:
                st.text_input(
                    "Masa del resorte (g) *",
                    key="masa_resorte_preparacion_texto",
                    placeholder="Ej.: 9,7",
                    disabled=masa_resorte_desconocida,
                    persist_state="session",
                )
                st.text_input(
                    "Incertidumbre de la masa del resorte (g) *",
                    key="sigma_masa_resorte_preparacion_texto",
                    placeholder="Ej.: 0,1",
                    disabled=masa_resorte_desconocida,
                    persist_state="session",
                )
        elif modo_dinamica == "k":
            st.caption(
                "La masa colgante se estima usando k y los ajustes de los videos. "
                "Ingresá también la masa del resorte, o indicá que la desconocés "
                "para aproximarla a cero."
            )
            masa_resorte_desconocida = st.checkbox(
                "Desconozco la masa del resorte; aproximarla a cero",
                key="masa_resorte_desconocida_preparacion",
                persist_state="session",
            )
            columna_k, columna_sigma_k = st.columns(2)
            with columna_k:
                st.text_input(
                    "Constante elástica k (N/m) *",
                    key="k_preparacion_texto",
                    placeholder="Ej.: 12,4",
                    persist_state="session",
                )
            with columna_sigma_k:
                st.text_input(
                    "Incertidumbre de k (N/m) *",
                    key="sigma_k_preparacion_texto",
                    placeholder="Ej.: 0,3",
                    persist_state="session",
                )
            columna_resorte, columna_sigma_resorte = st.columns(2)
            with columna_resorte:
                st.text_input(
                    "Masa del resorte (g) *",
                    key="masa_resorte_preparacion_texto",
                    placeholder="Ej.: 9,7",
                    disabled=masa_resorte_desconocida,
                    persist_state="session",
                )
            with columna_sigma_resorte:
                st.text_input(
                    "Incertidumbre de la masa del resorte (g) *",
                    key="sigma_masa_resorte_preparacion_texto",
                    placeholder="Ej.: 0,1",
                    disabled=masa_resorte_desconocida,
                    persist_state="session",
                )
            k_dinamica = st.session_state.get("k_dinamica_chat")
            masa_inferida = st.session_state.get("masa_inferida_chat_g")
            if st.session_state.get("masas_confirmadas_chat") and k_dinamica and masa_inferida:
                st.success(
                    f"k = {k_dinamica[0]:g} ± {k_dinamica[1]:g} N/m guardada. "
                    f"Masa colgante estimada: {masa_inferida[0]:.4g} ± "
                    f"{masa_inferida[1]:.2g} g."
                )
        else:
            st.info("Elegí arriba si vas a ingresar las masas o una k medida.")

    if etapa_preparacion == "regla":
        st.caption(
            "Marcá dos extremos de la regla y decime por el chat la distancia real "
            "entre ellos con su incerteza. También podés ingresar las etiquetas visibles "
            "para calcularla automáticamente."
        )
        col_unidad, col_e1, col_e2 = st.columns(3)
        with col_unidad:
            unidad_etiquetas = st.selectbox(
                "Unidad de las etiquetas", options=["cm", "mm", "m"],
                key="unidad_etiquetas_regla_chat",
                persist_state="session",
            )
        with col_e1:
            texto_e1 = st.text_input(
                "Etiqueta del extremo 1", key="etiqueta1_regla_chat_texto",
                placeholder="Ej.: 55,0",
                persist_state="session",
            )
        with col_e2:
            texto_e2 = st.text_input(
                "Etiqueta del extremo 2", key="etiqueta2_regla_chat_texto",
                placeholder="Ej.: 100,0",
                persist_state="session",
            )
    else:
        unidad_etiquetas = st.session_state.get("unidad_etiquetas_regla_chat", "cm")
        texto_e1 = st.session_state.get("etiqueta1_regla_chat_texto", "")
        texto_e2 = st.session_state.get("etiqueta2_regla_chat_texto", "")

    errores_entrada_etiquetas = []
    try:
        etiqueta1 = _float_opcional(texto_e1)
    except ValueError as exc:
        etiqueta1 = None
        errores_entrada_etiquetas.append(f"Etiqueta 1: {exc}")
    try:
        etiqueta2 = _float_opcional(texto_e2)
    except ValueError as exc:
        etiqueta2 = None
        errores_entrada_etiquetas.append(f"Etiqueta 2: {exc}")

    if etapa_preparacion == "regla":
        modo_sigma = st.radio(
            "Incerteza de la longitud",
            options=["Incerteza de la longitud total", "Incertidumbres por etiqueta"],
            key="sigma_longitud_modo_chat",
            horizontal=True,
            persist_state="session",
        )
    else:
        modo_sigma = st.session_state.get(
            "sigma_longitud_modo_chat", "Incerteza de la longitud total"
        )
    sigma_longitud = None
    sigma_etiqueta1 = None
    sigma_etiqueta2 = None
    if modo_sigma == "Incerteza de la longitud total":
        if etapa_preparacion == "regla":
            texto_sigma = st.text_input(
                f"Incerteza de la longitud total ({unidad_etiquetas})",
                key="sigma_longitud_total_regla_chat_texto",
                placeholder="Ej.: 0,1",
                persist_state="session",
            )
        else:
            texto_sigma = st.session_state.get(
                "sigma_longitud_total_regla_chat_texto", ""
            )
        try:
            sigma_longitud = _float_opcional(texto_sigma)
        except ValueError as exc:
            sigma_longitud = None
            errores_entrada_etiquetas.append(f"Incerteza de la longitud: {exc}")
    else:
        if etapa_preparacion == "regla":
            col_s1, col_s2 = st.columns(2)
            with col_s1:
                t_s1 = st.text_input(
                    f"Incerteza etiqueta 1 ({unidad_etiquetas})",
                    key="sigma_etiqueta1_regla_chat_texto",
                    placeholder="Ej.: 0,1",
                    persist_state="session",
                )
            with col_s2:
                t_s2 = st.text_input(
                    f"Incerteza etiqueta 2 ({unidad_etiquetas})",
                    key="sigma_etiqueta2_regla_chat_texto",
                    placeholder="Ej.: 0,1",
                    persist_state="session",
                )
        else:
            t_s1 = st.session_state.get("sigma_etiqueta1_regla_chat_texto", "")
            t_s2 = st.session_state.get("sigma_etiqueta2_regla_chat_texto", "")
        try:
            sigma_etiqueta1 = _float_opcional(t_s1)
        except ValueError as exc:
            sigma_etiqueta1 = None
            errores_entrada_etiquetas.append(f"Incerteza de etiqueta 1: {exc}")
        try:
            sigma_etiqueta2 = _float_opcional(t_s2)
        except ValueError as exc:
            sigma_etiqueta2 = None
            errores_entrada_etiquetas.append(f"Incerteza de etiqueta 2: {exc}")

    etiquetas_tocadas = (
        bool((texto_e1 or "").strip())
        or bool((texto_e2 or "").strip())
        or sigma_longitud is not None
        or sigma_etiqueta1 is not None
        or sigma_etiqueta2 is not None
    )
    datos_etiquetas = None
    error_etiquetas = None
    if etiqueta1 is not None and etiqueta2 is not None and not errores_entrada_etiquetas:
        try:
            datos_etiquetas = longitud_desde_etiquetas(
                etiqueta1, etiqueta2, unidad_etiquetas,
                sigma_etiqueta1=sigma_etiqueta1,
                sigma_etiqueta2=sigma_etiqueta2,
                sigma_longitud=sigma_longitud,
            )
        except ValueError as exc:
            error_etiquetas = str(exc)

    if datos_etiquetas is not None:
        if etapa_preparacion == "regla":
            st.success(
                f"Longitud calculada: {datos_etiquetas['diferencia']:+g} {unidad_etiquetas} "
                f"→ {datos_etiquetas['longitud_m']:.6g} ± "
                f"{datos_etiquetas['sigma_longitud_m']:.3g} m "
                f"({datos_etiquetas['sigma_metodo']})."
            )
        st.session_state["etiquetas_regla_chat"] = datos_etiquetas
        st.session_state["longitud_regla_chat_m"] = datos_etiquetas["longitud_m"]
        st.session_state["sigma_longitud_regla_chat_m"] = datos_etiquetas["sigma_longitud_m"]
        st.session_state["longitud_unidad_chat"] = unidad_etiquetas
        st.session_state["longitud_confirmada_chat"] = True
        st.session_state["firma_regla_confirmada_chat"] = _firma_calibracion_datos_chat(videos)
    elif etiquetas_tocadas or st.session_state.get("etiquetas_regla_chat") is not None:
        st.session_state["etiquetas_regla_chat"] = None
        st.session_state["longitud_regla_chat_m"] = None
        st.session_state["sigma_longitud_regla_chat_m"] = None
        st.session_state["longitud_unidad_chat"] = None
        st.session_state["longitud_confirmada_chat"] = False
        if etapa_preparacion == "regla":
            if errores_entrada_etiquetas:
                for error in errores_entrada_etiquetas:
                    st.error(error)
            elif error_etiquetas:
                st.error(error_etiquetas)
            elif etiquetas_tocadas:
                st.warning(
                    "Completá las dos etiquetas y la incerteza para calcular la longitud."
                )

    masa_g = st.session_state["masa_chat_analisis_g"]
    sigma_masa_g = st.session_state["sigma_masa_chat_analisis_g"]
    masa_resorte_g = st.session_state["masa_resorte_chat_analisis_g"]
    sigma_masa_resorte_g = st.session_state["sigma_masa_resorte_chat_analisis_g"]
    regla_m = _float_opcional(st.session_state.get("longitud_regla_chat_m"))
    sigma_regla_m = _float_opcional(st.session_state.get("sigma_longitud_regla_chat_m"))
    masa = masa_g / 1000.0
    sigma_masa = sigma_masa_g / 1000.0
    masa_resorte = masa_resorte_g / 1000.0
    sigma_masa_resorte = sigma_masa_resorte_g / 1000.0
    if etapa_preparacion == "datos" and (
        st.session_state["masas_confirmadas_chat"]
        or st.session_state["longitud_confirmada_chat"]
    ):
        datos_cargados = []
        if st.session_state["masas_confirmadas_chat"]:
            if st.session_state.get("masa_origen_chat") == "inferida desde k dinámica medida":
                k_dinamica = st.session_state.get("k_dinamica_chat")
                datos_cargados.append(
                    f"k medida {k_dinamica[0]:g} ± {k_dinamica[1]:g} N/m, "
                    f"masa colgante estimada {masa_g:.3f} ± {sigma_masa_g:.3f} g, "
                    f"resorte {masa_resorte_g:.3f} ± {sigma_masa_resorte_g:.3f} g"
                )
            else:
                datos_cargados.append(
                    f"masa colgante {masa_g:.3f} ± {sigma_masa_g:.3f} g, "
                    f"resorte {masa_resorte_g:.3f} ± {sigma_masa_resorte_g:.3f} g"
                )
        if st.session_state["longitud_confirmada_chat"]:
            longitud_txt = (
                f"{regla_m:g} ± {sigma_regla_m:g} m"
                if regla_m is not None and sigma_regla_m is not None
                else "pendiente de completar"
            )
            datos_cargados.append(f"longitud {longitud_txt}")
        st.caption("Datos del experimento: " + "; ".join(datos_cargados) + ".")
    if etapa_preparacion == "datos" and st.session_state["masas_confirmadas_chat"]:
        sigma_efectiva_g = float(np.hypot(sigma_masa_g, sigma_masa_resorte_g / 3.0))
        st.info(
            f"Masa efectiva = masa colgante + (1/3)·masa del resorte = "
            f"**{masa_g + masa_resorte_g / 3.0:.3f} ± {sigma_efectiva_g:.3f} g**. "
            f"Componentes: colgante {masa_g:.3f} ± {sigma_masa_g:.3f} g; "
            f"resorte {masa_resorte_g:.3f} ± {sigma_masa_resorte_g:.3f} g "
            f"(fracción efectiva 1/3 = {masa_resorte_g / 3.0:.3f} g)."
        )

    puntos = (
        tuple((punto["x"], punto["y"]) for punto in puntos_regla)
        if len(puntos_regla) == 2
        else None
    )
    if etapa_preparacion == "regla":
        if videos and frame_size and puntos is None:
            st.info("Marcá los dos extremos de la regla en el cuadro de referencia.")
        sigma_click = st.number_input(
            "Incerteza del marcado de cada extremo (px)",
            min_value=0.1, max_value=20.0, value=1.0, step=0.1,
            key="sigma_click_calibracion_chat",
            persist_state="session",
        )
    else:
        sigma_click = st.session_state.get("sigma_click_calibracion_chat", 1.0)

    if etapa_preparacion == "fps":
        st.caption(
            "Revisá los FPS informados por los archivos. Podés confirmarlos como no "
            "verificados o aportar una medición con referencia temporal."
        )
    modo_fps = st.session_state.get("fps_modo_chat", "declarado")
    if etapa_preparacion == "fps":
        opciones_fps = (
            "FPS declarados por el video (no verificados)",
            "FPS medidos/verificados con referencia temporal",
        )
        indice_fps = 1 if modo_fps == "verificado" else 0
        fuente_fps = st.radio(
            "Fuente de FPS",
            options=opciones_fps,
            index=indice_fps,
            key="fuente_fps_preparacion",
            persist_state="session",
        )
        modo_fps = "declarado" if fuente_fps == opciones_fps[0] else "verificado"
        _aplicar_modo_fps_chat(modo_fps)
        if modo_fps == "declarado":
            st.session_state["fps_origen_chat"] = "declarado_no_verificado"
            st.session_state["fps_referencia_insuficiente_chat"] = False
            st.warning(
                "Los FPS declarados por el archivo quedan registrados como **no verificados**. "
                "Confirmarlos no los convierte en una medición experimental."
            )
            st.checkbox(
                "Confirmo usar los FPS declarados; no son FPS experimentales verificados",
                key="fps_declarados_confirmados_chat",
                persist_state="session",
            )
        else:
            valor_fps = st.number_input(
                "FPS medidos/verificados", min_value=0.0, max_value=100000.0,
                value=0.0, step=0.1, format="%.3f", key="fps_verificado_valor_chat",
                persist_state="session",
            )
            sigma_fps_ui = st.number_input(
                "Incertidumbre de los FPS verificados", min_value=0.0, max_value=100000.0,
                value=0.0, step=0.01, format="%.3f", key="fps_verificado_sigma_chat",
                persist_state="session",
            )
            referencia_fps = st.text_input(
                "Referencia temporal usada (LED, cronómetro u otra)",
                key="fps_verificado_referencia_chat",
                persist_state="session",
            )
            referencia_valida = (
                valor_fps > 0 and sigma_fps_ui > 0 and bool((referencia_fps or "").strip())
            )
            st.session_state["fps_referencia_insuficiente_chat"] = not referencia_valida
            if referencia_valida:
                st.session_state["fps_origen_chat"] = "verificado_con_referencia"
                st.session_state["fps_declarados_confirmados_chat"] = False
                st.success(
                    f"FPS verificados: {valor_fps:.3f} ± {sigma_fps_ui:.3f} fps "
                    f"según {referencia_fps.strip()}."
                )
            else:
                st.session_state["fps_origen_chat"] = "declarado_no_verificado"
                st.session_state["fps_declarados_confirmados_chat"] = False
                st.warning(
                    "No hay referencia temporal suficiente. El análisis conservará los FPS "
                    "declarados como **no verificados**."
                )

    usa_referencia = st.session_state.get("usar_referencia_calibracion_chat", False)
    if etapa_preparacion == "regla":
        usa_referencia = st.checkbox(
            "Comparar con una escala externa (opcional; no se usa para calcular)",
            key="usar_referencia_calibracion_chat",
            persist_state="session",
        )
    escala_ref = None
    sigma_ref = None
    errores_referencia = []
    if usa_referencia:
        if etapa_preparacion == "regla":
            col_ref, col_sigma_ref = st.columns(2)
            with col_ref:
                texto_escala_ref = st.text_input(
                    "Escala externa (px/m)", key="escala_referencia_chat_texto",
                    placeholder="Valor en px/m",
                    persist_state="session",
                )
            with col_sigma_ref:
                texto_sigma_ref = st.text_input(
                    "Incerteza (px/m)", key="sigma_escala_referencia_chat_texto",
                    placeholder="Ej.: 5",
                    persist_state="session",
                )
        else:
            texto_escala_ref = st.session_state.get("escala_referencia_chat_texto", "")
            texto_sigma_ref = st.session_state.get("sigma_escala_referencia_chat_texto", "")
        try:
            escala_ref = _float_opcional(texto_escala_ref)
        except ValueError as exc:
            errores_referencia.append(f"Escala externa: {exc}")
        try:
            sigma_ref = _float_opcional(texto_sigma_ref)
        except ValueError as exc:
            errores_referencia.append(f"Incerteza de referencia: {exc}")
        if etapa_preparacion == "regla":
            for error in errores_referencia:
                st.error(error)
        if not errores_referencia and (
                escala_ref is None or escala_ref <= 0 or sigma_ref is None or sigma_ref <= 0):
            if etapa_preparacion == "regla":
                st.warning(
                    "La referencia externa debe tener valor positivo e incerteza positiva; "
                    "si está incompleta se ignora."
                )
            escala_ref = sigma_ref = None
        elif errores_referencia:
            escala_ref = sigma_ref = None
    firma_calibracion_actual = _firma_calibracion_datos_chat(videos)
    if st.session_state.get("firma_calibracion_confirmada_chat") != firma_calibracion_actual:
        st.session_state["confirmar_calibracion_advertencias_chat"] = False
    if etapa_preparacion == "regla":
        confirma_adv = st.checkbox(
            "Confirmo explícitamente la calibración pese a sus advertencias",
            key="confirmar_calibracion_advertencias_chat",
            persist_state="session",
        )
    else:
        confirma_adv = st.session_state.get(
            "confirmar_calibracion_advertencias_chat", False
        )
    if confirma_adv:
        st.session_state["firma_calibracion_confirmada_chat"] = firma_calibracion_actual
    else:
        st.session_state["firma_calibracion_confirmada_chat"] = None

    escala_vista = None
    vista_validacion = None
    vista_error = None
    if puntos and regla_m and sigma_regla_m and sigma_click > 0:
        try:
            escala_vista = _construir_escala(
                puntos[0], puntos[1], regla_m, sigma_regla_m, sigma_click,
                frame_size[0] if frame_size else None,
                frame_size[1] if frame_size else None,
                confirma_adv, escala_ref, sigma_ref,
            )
            vista_validacion = escala_vista.validacion
        except ValueError as exc:
            vista_error = str(exc)
    if etapa_preparacion == "regla":
        with st.expander(
            "Revisar calibración espacial", expanded=bool(puntos and regla_m)
        ):
            st.caption(
                "Revisá estas marcas y datos antes de confirmar. La escala se calcula desde tus "
                "datos; no hay un valor predeterminado ni se ajusta para coincidir con otra corrida. "
                "Para corregir las marcas, volvé a hacer clic en el selector de arriba."
            )
            if not puntos:
                st.info("Marcá los dos extremos de la regla para ver la revisión.")
            elif regla_m is None or sigma_regla_m is None:
                st.info(
                    "Ingresá las etiquetas de la regla (o indicá la longitud por chat) con "
                    "su incerteza para ver la revisión."
                )
            elif vista_error:
                st.error(vista_error)
            elif escala_vista is not None:
                st.write(
                    f"p1 = {tuple(puntos[0])} px · p2 = {tuple(puntos[1])} px · "
                    f"d = {vista_validacion['distancia_px']:.1f} px · "
                    f"ℓ = {regla_m:g} ± {sigma_regla_m:g} m · "
                    f"σ clic = {sigma_click:g} px"
                )
                etiquetas_vista = escala_vista.metadatos.get("etiquetas")
                if etiquetas_vista:
                    st.write(
                        f"Etiquetas: {etiquetas_vista['etiqueta1']:g} y "
                        f"{etiquetas_vista['etiqueta2']:g} {etiquetas_vista['unidad']} "
                        f"→ diferencia {etiquetas_vista['diferencia']:+g} "
                        f"{etiquetas_vista['unidad']} = "
                        f"{etiquetas_vista['longitud_m']:.6g} m; "
                        f"σ = {etiquetas_vista['sigma_longitud_m']:.3g} m "
                        f"({etiquetas_vista['sigma_metodo']})."
                    )
                st.write(f"**s = {ufloat(escala_vista[0], escala_vista[1])} px/m**")
                if escala_vista.metadatos.get("m_por_px") is not None:
                    st.write(
                        f"**m/px = {escala_vista.metadatos['m_por_px']:.6g} ± "
                        f"{escala_vista.metadatos['sigma_m_por_px']:.3g} m/px**"
                    )
                st.write(
                    f"Estado: **{vista_validacion['estado']}** · "
                    f"incerteza relativa: {100 * vista_validacion['incerteza_relativa']:.2f} %"
                )
                for aviso in vista_validacion["advertencias"]:
                    st.warning(aviso)
                if vista_validacion["bloquea"]:
                    st.error("No se puede analizar: " + vista_validacion["motivo_bloqueo"])
                elif vista_validacion["advertencias"]:
                    st.success("Calibración aceptada con tu confirmación explícita.")
                else:
                    st.success("Calibración consistente con los criterios de revisión.")
                if escala_vista.metadatos.get("escala_referencia"):
                    comparacion = escala_vista.metadatos["escala_referencia"]
                    st.caption(
                        f"Referencia externa: {comparacion['referencia_px_por_m']:.6g} ± "
                        f"{comparacion['sigma_referencia_px_por_m']:.6g} px/m "
                        f"({comparacion['diferencia_relativa_pct']:+.2f} %). Sólo informativa."
                    )

    if videos and mostrar_calibracion:
        if etapa_preparacion == "confirmacion":
            bloquea_vista = bool(vista_error) or bool(
                vista_validacion and vista_validacion["bloquea"]
            )
            motivo_vista = vista_error or (
                vista_validacion.get("motivo_bloqueo") if vista_validacion else ""
            )
            pendientes_finales = _pendientes_analisis_chat(
                videos, bloquea_vista, motivo_vista
            )
            if pendientes_finales:
                st.warning(
                    "Todavía faltan datos para confirmar. Volvé a la etapa correspondiente:\n"
                    + "\n".join(
                        f"- {pendiente.capitalize()}" for pendiente in pendientes_finales
                    )
                )
            else:
                st.success(
                    "La preparación está completa. Revisá los datos y confirmá el análisis "
                    "con el botón que aparece debajo del panel."
                )
            st.caption(
                f"Regla: {regla_m:g} ± {sigma_regla_m:g} m"
                if regla_m is not None and sigma_regla_m is not None
                else "Regla: falta confirmar la longitud."
            )
            st.caption(f"Seguimiento: {metodo_tracking}.")
            if st.session_state.get("modo_datos_dinamica_chat") == "k":
                k_ingresada = st.session_state.get("k_dinamica_ingresada_chat")
                st.caption(
                    f"Dato dinámico: k = {k_ingresada['valor']:g} ± "
                    f"{k_ingresada['incerteza']:g} N/m."
                    if k_ingresada
                    else "Dato dinámico: falta ingresar k por chat."
                )
            elif st.session_state.get("masas_confirmadas_chat"):
                st.caption(
                    f"Masas: colgante {masa_g:g} ± {sigma_masa_g:g} g; "
                    f"resorte {masa_resorte_g:g} ± {sigma_masa_resorte_g:g} g."
                )
            else:
                st.caption("Masas: falta completar el dato elegido.")
            if st.session_state.get("fps_origen_chat") == "verificado_con_referencia":
                st.caption(
                    "FPS: verificados con referencia temporal."
                )
            elif st.session_state.get("fps_declarados_confirmados_chat"):
                st.caption("FPS: declarados por el video y confirmados como no verificados.")
            else:
                st.caption("FPS: falta confirmar la fuente.")
        else:
            pendientes_etapa = _pendientes_etapa_preparacion_chat(
                etapa_preparacion, videos
            )
            if etapa_preparacion == "regla":
                if vista_error:
                    pendientes_etapa.append("corregí la calibración: " + vista_error)
                elif vista_validacion and vista_validacion["bloquea"]:
                    pendientes_etapa.append(
                        "corregí la calibración: "
                        + vista_validacion["motivo_bloqueo"]
                    )
                elif (
                    vista_validacion
                    and vista_validacion["advertencias"]
                    and not confirma_adv
                ):
                    pendientes_etapa.append(
                        "confirmá explícitamente la calibración con advertencias"
                    )
            if pendientes_etapa:
                st.caption(
                    "Para avanzar, completá: "
                    + "; ".join(pendientes_etapa)
                    + "."
                )
        with st.container(horizontal=True):
            if etapa_preparacion != ETAPAS_PREPARACION_CHAT[0]:
                if st.button(
                    "Anterior",
                    key="etapa_preparacion_anterior",
                    icon=":material/arrow_back:",
                    type="secondary",
                ):
                    indice_anterior = ETAPAS_PREPARACION_CHAT.index(etapa_preparacion) - 1
                    etapa_anterior = ETAPAS_PREPARACION_CHAT[indice_anterior]
                    st.session_state["etapa_preparacion_chat"] = etapa_anterior
                    if etapa_anterior == "regla":
                        st.session_state["paso_datos_chat"] = "regla"
                    st.rerun(scope="app")
            if etapa_preparacion != "confirmacion":
                if st.button(
                    "Confirmar etapa y continuar",
                    key="etapa_preparacion_siguiente",
                    icon=":material/arrow_forward:",
                    type="primary",
                ):
                    error_guardado = None
                    if etapa_preparacion == "datos":
                        error_guardado = _guardar_datos_dinamicos_preparacion(videos)
                    pendientes_etapa = (
                        []
                        if error_guardado
                        else _pendientes_etapa_preparacion_chat(etapa_preparacion, videos)
                    )
                    if etapa_preparacion == "regla":
                        if vista_error:
                            pendientes_etapa.append(
                                "corregí la calibración: " + vista_error
                            )
                        elif vista_validacion and vista_validacion["bloquea"]:
                            pendientes_etapa.append(
                                "corregí la calibración: "
                                + vista_validacion["motivo_bloqueo"]
                            )
                        elif (
                            vista_validacion
                            and vista_validacion["advertencias"]
                            and not confirma_adv
                        ):
                            pendientes_etapa.append(
                                "confirmá explícitamente la calibración con advertencias"
                            )
                    if error_guardado:
                        st.error(error_guardado)
                    elif pendientes_etapa:
                        st.warning(
                            "No se puede avanzar todavía:\n"
                            + "\n".join(f"- {pendiente.capitalize()}" for pendiente in pendientes_etapa)
                        )
                    else:
                        indice_siguiente = ETAPAS_PREPARACION_CHAT.index(etapa_preparacion) + 1
                        etapa_siguiente = ETAPAS_PREPARACION_CHAT[indice_siguiente]
                        if (
                            etapa_siguiente == "datos"
                            and not st.session_state.get("masas_confirmadas_chat", False)
                            and not st.session_state.get("modo_datos_dinamica_chat")
                        ):
                            st.session_state["modo_datos_dinamica_chat"] = None
                        _avanzar_etapa_preparacion_chat(etapa_siguiente)
                        st.rerun(scope="app")

    ventana = st.session_state.get("ventana_analisis", 11)
    eje = st.session_state.get("eje_analisis", "auto")
    masas_texto = st.session_state.get("masas_estaticas_texto", "") or ""
    elongaciones_texto = st.session_state.get("elongaciones_estaticas_texto", "") or ""
    usar_sigma_elongacion = st.session_state.get("usar_sigma_elongacion", False)
    sigma_elongacion = st.session_state.get("sigma_elongacion_m", 0.001)

    firma = _firma_analisis_chat(videos)

    if (
        videos
        and etapa_preparacion == "confirmacion"
        and not st.session_state.get("analisis_ocupado", False)
    ):
        st.divider()
        bloquea_vista = bool(vista_error) or bool(vista_validacion and vista_validacion["bloquea"])
        motivo_vista = vista_error or (
            vista_validacion.get("motivo_bloqueo") if vista_validacion else ""
        )
        pendientes_boton = _pendientes_analisis_chat(videos, bloquea_vista, motivo_vista)
        if pendientes_boton:
            st.warning(
                "Falta completar antes de analizar:\n"
                + "\n".join(f"- {pendiente.capitalize()}." for pendiente in pendientes_boton)
            )
        if st.button(
            "Confirmar marcado y analizar",
            key="confirmar_marcado_chat",
            type="primary",
            width="stretch",
            disabled=bool(pendientes_boton),
        ):
            pendientes_confirmacion = _estado_preparacion_chat(videos)
            if (
                st.session_state.get("firma_regla_confirmada_chat") is not None
                and st.session_state["firma_regla_confirmada_chat"]
                != _firma_calibracion_datos_chat(videos)
            ):
                st.session_state["longitud_confirmada_chat"] = False
            if (
                st.session_state.get("masa_origen_chat")
                == "inferida desde k dinámica medida"
                and st.session_state.get("firma_masa_inferida_chat")
                != _firma_ajuste_chat(videos)
            ):
                st.session_state["masas_confirmadas_chat"] = False
                st.session_state["paso_datos_chat"] = None
                st.session_state["modo_datos_dinamica_chat"] = None
                st.session_state["k_dinamica_chat"] = None
                st.session_state.pop("masa_origen_chat", None)
                st.session_state.pop("k_dinamica_ingresada_chat", None)
                st.session_state.pop("masa_inferida_chat_g", None)
                st.session_state.pop("firma_masa_inferida_chat", None)

            if pendientes_confirmacion:
                faltantes_confirmacion = "\n".join(
                    f"- {pendiente.capitalize()}"
                    for pendiente in pendientes_confirmacion
                )
                _agregar_mensaje_chat(
                    "assistant",
                    "Antes de continuar, completá en el panel de preparación:\n"
                    + faltantes_confirmacion
                    + "\nDespués, volvé a tocar **Confirmar marcado y analizar**.",
                )
            elif not st.session_state.get("longitud_confirmada_chat"):
                st.session_state["paso_datos_chat"] = "regla"
                _agregar_mensaje_chat(
                    "assistant",
                    "¿Cuánto mide la regla entre las dos marcas? Indicá la longitud real "
                    "en m o cm; podés agregar la incertidumbre. Ej.: **30 ± 0,1 cm**.",
                )
            elif not st.session_state.get("masas_confirmadas_chat"):
                st.session_state["paso_datos_chat"] = "fuente_dinamica"
                _agregar_mensaje_chat(
                    "assistant",
                    "¿Tenés la **masa colgante** o una **k medida independientemente**? "
                    "Respondé **masa** o **k** y te pido ese dato.",
                )
            else:
                st.session_state["mostrar_calibracion_chat"] = False
                st.session_state["informe_analisis_abierto"] = False
                st.session_state["analisis_ocupado"] = True
                st.session_state.pop("error_analisis", None)
                _agregar_mensaje_chat("user", "Confirmo el marcado; analizá.")
                _agregar_mensaje_chat(
                    "assistant",
                    "Estoy leyendo los videos y analizando el movimiento. El chat queda disponible cuando termine.",
                    tipo="analisis_en_curso",
                )
            pila_herramientas.close()
            st.rerun(scope="app")

    pila_herramientas.close()

    if st.session_state.analisis_ocupado:

        st.session_state.pop("error_analisis", None)
        pendientes_ejecucion = _pendientes_analisis_chat(videos)
        if pendientes_ejecucion:
            st.session_state["error_analisis"] = (
                "No se puede analizar; faltan: "
                + "; ".join(pendientes_ejecucion)
                + "."
            )
            st.session_state["analisis_ocupado"] = False
        elif not videos:
            st.session_state["error_analisis"] = "Adjuntá al menos un video en el chat."
        elif usar_punto_tracking and punto_tracking is None:
            st.session_state["error_analisis"] = "Hacé clic en el punto de la masa antes de analizar."
        elif not frame_size or puntos is None:
            st.session_state["error_analisis"] = "No se pudo leer el primer cuadro para calibrar la regla. Revisá el video."
        else:
            try:
                if puntos[0] == puntos[1]:
                    raise ValueError("Los dos extremos de la regla deben ser puntos distintos.")
                if regla_m is None or sigma_regla_m is None:
                    raise ValueError(
                        "Falta la longitud de la regla o su incerteza; indicá por chat, "
                        "por ejemplo, 30 ± 0,1 cm."
                    )
                escala = _construir_escala(
                    puntos[0], puntos[1], regla_m, sigma_regla_m, sigma_click,
                    frame_size[0], frame_size[1],
                    confirma_adv, escala_ref, sigma_ref,
                )
                if escala.bloquea:
                    raise ValueError("Calibración bloqueada: " + escala.validacion["motivo_bloqueo"])

                masas_estaticas = leer_lista(masas_texto, "Masas estáticas")
                elongaciones = leer_lista(elongaciones_texto, "Elongaciones")
                if bool(masas_estaticas) != bool(elongaciones):
                    raise ValueError("Para el chequeo estático, completá tanto las masas como las elongaciones.")
                if masas_estaticas and (
                    len(masas_estaticas) != len(elongaciones) or len(masas_estaticas) < 3
                ):
                    raise ValueError("El chequeo estático requiere la misma cantidad de datos y al menos 3 puntos.")

                masa_origen = st.session_state.get("masa_origen_chat")
                k_dinamica_ingresada = st.session_state.get("k_dinamica_ingresada_chat")
                masa_inferida_chat = st.session_state.get("masa_inferida_chat_g")
                if k_dinamica_ingresada and masa_inferida_chat:
                    coincide_masa = np.isclose(masa_g, masa_inferida_chat[0]) and np.isclose(
                        sigma_masa_g, masa_inferida_chat[1]
                    )
                    if not coincide_masa:
                        masa_origen = "ingresada como medición"
                        k_dinamica_ingresada = None

                fps_verificado = st.session_state.get("fps_origen_chat") == "verificado_con_referencia"
                fps_led = _float_opcional(st.session_state.get("fps_verificado_valor_chat")) if fps_verificado else None
                fps_sigma = _float_opcional(st.session_state.get("fps_verificado_sigma_chat")) if fps_verificado else 0.0
                referencia_temporal = st.session_state.get("fps_verificado_referencia_chat") if fps_verificado else None
                tracking_inicial = []
                for video in videos:
                    punto_video = st.session_state.get(f"punto_tracking_{video.file_id}")
                    punto_px = (
                        [punto_video["x"], punto_video["y"]]
                        if isinstance(punto_video, dict) and "x" in punto_video and "y" in punto_video
                        else None
                    )
                    tracking_inicial.append({
                        "video": video.name,
                        "punto_inicial_px": punto_px,
                        "instante_inicial_s": float(
                            st.session_state.get(f"instante_punto_{video.file_id}", 0.0) or 0.0
                        ),
                    })
                args = SimpleNamespace(
                    masa=masa,
                    sigma_masa=sigma_masa,
                    masa_origen=masa_origen,
                    k_dinamica_ingresada=k_dinamica_ingresada,
                    masa_resorte=masa_resorte,
                    sigma_masa_resorte=sigma_masa_resorte,
                    fps_led=fps_led,
                    fps_sigma=fps_sigma or 0.0,
                    f_led=referencia_temporal,
                    fps_real=None,
                    ventana=ventana,
                    eje=eje,
                    inicio=None,
                    fin=None,
                    recorte_auto=True,
                    ventana_inicio=0.5,
                    umbral_inicio=0.15,
                    sigma_g=0.01,
                    sigma_elongacion=sigma_elongacion if usar_sigma_elongacion else None,
                    usar_sigma_elongacion=usar_sigma_elongacion,
                    sigma_elongacion_m=sigma_elongacion if usar_sigma_elongacion else None,
                    masas_estaticas=masas_estaticas,
                    elongaciones=elongaciones,
                    tracking_inicial=tracking_inicial,
                    fps_led_aviso=(
                        None if fps_verificado
                        else "FPS declarados por el video, sin verificación temporal."
                    ),
                    residuo_max_pct=8.0,
                    escala=escala,
                    escala_origen=escala.metadatos.get("origen", "regla marcada con clics"),
                    video_metadatos=st.session_state.get("video_metadatos_chat") or [],
                    fps_declarados=st.session_state.get("fps_declarados_chat") or [],
                    fps_estado="verificado" if fps_verificado else "declarado_no_verificado",
                    fps_referencia_temporal=referencia_temporal,
                    fps_declarados_confirmados=bool(
                        st.session_state.get("fps_declarados_confirmados_chat", False)
                    ),
                    longitud_unidad=st.session_state.get("longitud_unidad_chat"),
                    puntos_regla=[list(punto) for punto in puntos] if puntos else [],
                    sigma_click_px=sigma_click,
                    confirmaciones={
                        "longitud": bool(st.session_state.get("longitud_confirmada_chat", False)),
                        "masas": bool(st.session_state.get("masas_confirmadas_chat", False)),
                        "calibracion_advertencias": bool(confirma_adv),
                        "fps_declarados": bool(
                            st.session_state.get("fps_declarados_confirmados_chat", False)
                        ),
                    },
                    parametros_procesamiento={
                        "ventana": ventana,
                        "eje": eje,
                        "recorte_auto": True,
                        "ventana_inicio": 0.5,
                        "umbral_inicio": 0.15,
                        "sigma_g": 0.01,
                        "residuo_max_pct": 8.0,
                    },
                )
                args.masa_u, args.masa_resorte_u, args.corr_fps = variables_comunes(args)
                for aviso in advertencias_comunes(args):
                    print("ADVERTENCIA: " + aviso)
                    st.warning(aviso)
                k_e = (
                    k_estatico(
                        masas_estaticas,
                        elongaciones,
                        sigma_g=args.sigma_g,
                        sigma_elongacion=args.sigma_elongacion,
                    )
                    if masas_estaticas and elongaciones
                    else None
                )

                barra = barra_progreso_chat
                if barra is None:
                    raise RuntimeError("No se pudo mostrar el progreso del análisis en el chat.")
                barra.progress(0, text="0%")
                with tempfile.TemporaryDirectory(prefix="analisis-resorte-") as temp_dir:
                    videos_dir = Path(temp_dir) / "videos"
                    salidas_dir = Path(temp_dir) / "salidas"
                    videos_dir.mkdir()
                    salidas_dir.mkdir()
                    rutas = []
                    for index, video in enumerate(videos):
                        ruta = videos_dir / f"{index}_{Path(video.name).name}"
                        ruta.write_bytes(video.getvalue())
                        rutas.append(str(ruta))

                    resultados = []
                    fallidos = []
                    for index, ruta in enumerate(rutas):
                        video_actual = videos[index]
                        guardado = st.session_state.get(f"punto_tracking_{video_actual.file_id}")
                        instante_video = float(st.session_state.get(f"instante_punto_{video_actual.file_id}", 0.0))
                        if not usar_punto_tracking:
                            punto_video = None
                        elif isinstance(guardado, dict):
                            punto_video = (guardado["x"], guardado["y"])
                        else:
                            punto_video = None

                        def actualizar_progreso(actual, total, indice=index, cantidad=len(rutas)):
                            if total:
                                fraccion = min(actual / total, 1.0)
                            else:
                                fraccion = 0.0
                            porcentaje = int(95 * (indice + fraccion) / cantidad)
                            barra.progress(porcentaje, text=f"{porcentaje}%")

                        try:
                            if usar_punto_tracking and punto_video is None:
                                raise ValueError(
                                    f"{video_actual.name}: falta marcar la masa en el cuadro de t={instante_video:g} s; "
                                    "cada video debe tener su propio punto de tracking."
                                )
                            preanalisis = None
                            guardado_chat = st.session_state.get("trayectorias_chat", {}).get(
                                video_actual.file_id
                            )
                            if (
                                guardado_chat
                                and guardado_chat.get("clave")
                                == _clave_tracking_chat(video_actual, metodo_tracking)
                            ):
                                preanalisis = guardado_chat.get("preanalisis")
                            vista_actual = st.session_state.get("vista_tracking")
                            if (
                                preanalisis is None
                                and vista_actual
                                and vista_actual.get("firma") == firma_videos
                                and vista_actual.get("indice") == index
                                and vista_actual.get("algoritmo") == algoritmo_tracking
                                and vista_actual.get("metodo_tracking") == metodo_tracking
                                and vista_actual.get("punto_inicial") == punto_video
                                and vista_actual.get("instante_punto_s", 0.0) == instante_video
                            ):
                                preanalisis = vista_actual.get("preanalisis")
                            resultado = analizar(
                                ruta,
                                args,
                                escala,
                                str(salidas_dir),
                                progreso=actualizar_progreso,
                                punto_inicial=punto_video,
                                preanalisis=preanalisis,
                                desde_s=instante_video,
                            )
                            for aviso in resultado.get("advertencias", []):
                                print("ADVERTENCIA: " + aviso)
                            resultados.append(resultado)
                        except Exception as exc:
                            fallidos.append((Path(ruta).name, str(exc)))
                        porcentaje_video = int(95 * (index + 1) / len(rutas))
                        barra.progress(porcentaje_video, text=f"{porcentaje_video}%")

                    barra.progress(98, text="98%")

                    informe_path = salidas_dir / "informe.md"
                    escribir_informe(resultados, fallidos, args, escala, k_e, str(informe_path))
                    json_path = salidas_dir / "resultados.json"
                    json_path.write_text(
                        json.dumps(resultados_json(resultados, args, escala), indent=2, ensure_ascii=False),
                        encoding="utf-8",
                    )
                    archivos = {
                        path.relative_to(salidas_dir).as_posix(): path.read_bytes()
                        for path in salidas_dir.rglob("*")
                        if path.is_file()
                    }
                    informe = informe_path.read_text(encoding="utf-8")
                    paquete = io.BytesIO()
                    with zipfile.ZipFile(paquete, "w", zipfile.ZIP_DEFLATED) as archivo_zip:
                        for nombre, contenido in archivos.items():
                            archivo_zip.writestr(nombre, contenido)
                    st.session_state["ultimo_analisis"] = {
                        "firma": firma,
                        "informe": informe,
                        "resultados": json.loads(json_path.read_text(encoding="utf-8")),
                        "archivos": archivos,
                        "zip": paquete.getvalue(),
                        "fallidos": fallidos,
                    }
                    st.session_state["informe_analisis_abierto"] = False
                    _actualizar_mensaje_analisis(
                        _resumen_analisis_chat(st.session_state["ultimo_analisis"]),
                        estado="analisis_completado",
                        acciones=True,
                    )
                    barra.progress(100, text="100%")
            except (ValueError, RuntimeError) as exc:
                st.session_state["error_analisis"] = str(exc)
            except Exception as exc:
                st.session_state["error_analisis"] = f"{type(exc).__name__}: {exc}"
        if st.session_state.get("error_analisis"):
            _actualizar_mensaje_analisis(
                "No pude completar el análisis: " + st.session_state["error_analisis"],
                estado="analisis_fallido",
            )
        st.session_state.analisis_ocupado = False
        st.session_state["mostrar_calibracion_chat"] = False
        st.rerun()

    if st.session_state.get("error_analisis"):
        st.error(st.session_state.pop("error_analisis"))

    analisis = st.session_state.get("ultimo_analisis")
    if (
        analisis
        and analisis["firma"] == firma
        and st.session_state.get("informe_analisis_abierto", False)
    ):
        pila_reporte = ExitStack()
        columna_titulo_informe, columna_cerrar_informe = st.columns(
            [5, 1], vertical_alignment="center"
        )
        columna_titulo_informe.subheader("Informe del análisis")
        if columna_cerrar_informe.button(
            "Cerrar",
            key="cerrar_informe_analisis",
            icon=":material/close:",
            help="Cerrar el informe y centrar el chat",
            width="stretch",
        ):
            st.session_state["informe_analisis_abierto"] = False
            pila_reporte.close()
            st.rerun(scope="app")
        pila_reporte.enter_context(
            st.container(height=700, key="informe_analisis_scroll")
        )
        st.subheader("Resultados")
        if analisis["resultados"]:
            datos = analisis["resultados"]
            filas_resumen = []
            for video in datos.get("videos", []):
                r = video["resultados"]
                seg = video["seguimiento"]

                def mostrar_medida(medida):
                    if not medida:
                        return "—"
                    valor = f"{medida['valor']:.5g}"
                    if "incerteza" in medida:
                        valor += f" ± {medida['incerteza']:.2g}"
                    return f"{valor} {medida.get('unidad', '')}".strip()

                def mostrar(nombre):
                    return mostrar_medida(r.get(nombre))

                etiquetas_estado = {
                    "aceptable": "Aceptable", "revisar": "Revisar", "invalido": "Inválido"
                }
                ajuste = video.get("ajuste", {})
                t_cruces = ajuste.get("T_cruces_s")
                rms_pct = ajuste.get("rms_residuo_pct_amplitud")
                filas_resumen.append({
                    "Video": video["video"],
                    "Estado": etiquetas_estado.get(video["estado"], video["estado"]),
                    "Estado anterior": etiquetas_estado.get(video.get("estado_anterior"), video.get("estado_anterior")),
                    "Método": seg.get("metodo", "No informado"),
                    "Seguimiento": f"{seg['cuadros_detectados']}/{seg['cuadros_totales']} cuadros",
                    "Período T": mostrar("periodo"),
                    "T cruces (s)": "—" if t_cruces is None else f"{t_cruces:.6f}",
                    "RMS/A (%)": "—" if rms_pct is None else f"{rms_pct:.2f}",
                    "Frecuencia angular ω": mostrar("frecuencia_angular"),
                    "Amortiguamiento γ": mostrar("amortiguamiento"),
                    "Amplitud": mostrar("amplitud"),
                    "x_eq esperada": mostrar_medida(video.get("extension_estatica_esperada")),
                    "k con masa efectiva": mostrar("constante_elastica_con_masa_efectiva"),
                })
            if filas_resumen:
                st.dataframe(filas_resumen, hide_index=True)
            escala_json = datos.get("escala")
            if escala_json:
                st.caption(
                    f"Escala: {escala_json['valor']:.6g} ± {escala_json['sigma']:.3g} px/m "
                    f"(origen: {escala_json['origen']})."
                )
            for aviso in datos.get("advertencias", []):
                st.warning(aviso)
            for video in datos.get("videos", []):
                if video.get("alertas"):
                    st.warning(f"{video['video']}: " + "; ".join(video["alertas"]))
            agregado = datos.get("resultado_agregado")
            if agregado:
                st.markdown("**Promedio de las repeticiones**")
                filas_agregado = []
                for nombre, medida in agregado["magnitudes"].items():
                    filas_agregado.append({
                        "Magnitud": nombre.replace("_", " "),
                        "Media": f"{medida['valor']:.5g} {medida['unidad']}",
                        "Incerteza estadística": f"{medida['incerteza_estadistica']:.2g} {medida['unidad']}",
                        "Incerteza sistemática": f"{medida['incerteza_sistematica']:.2g} {medida['unidad']}",
                        "Incerteza total": f"{medida['incerteza_total']:.2g} {medida['unidad']}",
                    })
                st.dataframe(filas_agregado, hide_index=True)
            with st.expander("Ver JSON completo"):
                st.json(datos)
        else:
            st.warning("No se pudo analizar ninguno de los videos. Revisá los errores en el informe.")
        for nombre, error in analisis["fallidos"]:
            st.warning(f"{nombre}: {error}")

        columnas = st.columns([1, 1, 2])
        columnas[0].download_button(
            "Descargar informe",
            icon=":material/description:",
            data=analisis["informe"],
            file_name="informe.md",
            mime="text/markdown",
            width="stretch",
        )
        columnas[1].download_button(
            "Descargar resultados JSON",
            icon=":material/data_object:",
            data=json.dumps(analisis["resultados"], indent=2),
            file_name="resultados.json",
            mime="application/json",
            width="stretch",
        )
        columnas[2].download_button(
            "Descargar todos los resultados (ZIP)",
            icon=":material/archive:",
            data=analisis["zip"],
            file_name="resultados_resorte.zip",
            mime="application/zip",
            width="stretch",
        )

        imagenes = [
            (nombre, contenido)
            for nombre, contenido in analisis["archivos"].items()
            if nombre.lower().endswith(".png")
        ]
        if imagenes:
            st.subheader("Gráficos")
            columnas = st.columns(min(2, len(imagenes)))
            for indice, (nombre, contenido) in enumerate(imagenes):
                with columnas[indice % len(columnas)]:
                    st.image(contenido, caption=nombre, width="stretch")

        with st.expander("Informe completo"):
            st.markdown(analisis["informe"])
        pila_reporte.close()

if st.session_state.get("selector_zoom"):
    _mostrar_selector_ampliado()

layout_chat = (
    "chat_layout_with_report"
    if st.session_state.get("ultimo_analisis")
    and st.session_state.get("informe_analisis_abierto", False)
    else "chat_layout_with_panel"
    if hay_panel_analisis
    else "chat_layout_full_width"
)
with st.container(
    key=layout_chat
):
    if hay_panel_analisis:
        proporcion_columnas = (
            [0.85, 1.35]
            if layout_chat == "chat_layout_with_report"
            else [1, 1]
        )
        columna_chat, columna_analisis = st.columns(
            proporcion_columnas, gap="large", vertical_alignment="top"
        )
        with columna_chat:
            mostrar_chat()
        with columna_analisis:
            mostrar_panel_analisis()
    else:
        mostrar_chat()
        if st.session_state.get("analisis_ocupado", False):
            with st.container(key="ejecucion_analisis_sin_panel"):
                mostrar_panel_analisis(_progreso_analisis_chat["barra"])

if not st.session_state.get("interfaz_cargada", False):
    skeleton_interfaz.empty()
    st.session_state["interfaz_cargada"] = True
