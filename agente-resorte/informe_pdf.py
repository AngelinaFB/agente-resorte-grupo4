"""Convierte el informe Markdown del análisis en un PDF legible."""

import html
import io
import re
from pathlib import Path

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


_COLOR_TEXTO = colors.HexColor("#14171c")
_COLOR_ACENTO = colors.HexColor("#0f5c6b")
_COLOR_FILA = colors.HexColor("#eef3f5")
_COLOR_BORDE = colors.HexColor("#b8c2cc")


def _registrar_fuentes():
    if "DejaVu" in pdfmetrics.getRegisteredFontNames():
        return
    carpeta = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    pdfmetrics.registerFont(TTFont("DejaVu", str(carpeta / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(carpeta / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Italic", str(carpeta / "DejaVuSans-Oblique.ttf")))
    pdfmetrics.registerFont(
        TTFont("DejaVu-BoldItalic", str(carpeta / "DejaVuSans-BoldOblique.ttf"))
    )
    pdfmetrics.registerFont(TTFont("DejaVuMono", str(carpeta / "DejaVuSansMono.ttf")))
    pdfmetrics.registerFontFamily(
        "DejaVu",
        normal="DejaVu",
        bold="DejaVu-Bold",
        italic="DejaVu-Italic",
        boldItalic="DejaVu-BoldItalic",
    )


def _estilos():
    comun = dict(fontName="DejaVu", textColor=_COLOR_TEXTO, alignment=TA_LEFT,
                 splitLongWords=1)
    return {
        "titulo": ParagraphStyle("titulo", fontName="DejaVu-Bold", fontSize=17,
                                 leading=21, textColor=_COLOR_ACENTO,
                                 spaceAfter=10),
        "seccion": ParagraphStyle("seccion", fontName="DejaVu-Bold", fontSize=12,
                                  leading=15, textColor=_COLOR_ACENTO,
                                  spaceBefore=10, spaceAfter=5),
        "subseccion": ParagraphStyle("subseccion", fontName="DejaVu-Bold", fontSize=10,
                                     leading=13, textColor=_COLOR_TEXTO,
                                     spaceBefore=7, spaceAfter=4),
        "cuerpo": ParagraphStyle("cuerpo", fontSize=8.5, leading=11.5,
                                 spaceAfter=5, **comun),
        "lista": ParagraphStyle("lista", fontSize=8.5, leading=11.5,
                                leftIndent=12, bulletIndent=3, spaceAfter=2, **comun),
        "celda": ParagraphStyle("celda", fontSize=6.2, leading=7.6, **comun),
        "celda_titulo": ParagraphStyle("celda_titulo", fontName="DejaVu-Bold",
                                       fontSize=6.2, leading=7.6,
                                       textColor=colors.white),
        "codigo": ParagraphStyle("codigo", fontName="DejaVuMono", fontSize=7,
                                 leading=9, leftIndent=6, spaceAfter=5,
                                 backColor=_COLOR_FILA, textColor=_COLOR_TEXTO),
    }


def _en_linea(texto):
    seguro = html.escape(texto, quote=False)
    seguro = re.sub(
        r"`([^`]+)`",
        r'<font face="DejaVuMono" size="7.5">\1</font>',
        seguro,
    )
    seguro = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", seguro)
    return seguro


def _es_separador(celdas):
    return bool(celdas) and all(
        re.fullmatch(r":?-{2,}:?", celda.strip()) for celda in celdas
    )


def _celdas(linea):
    return [parte.strip() for parte in linea.strip().strip("|").split("|")]


def _tabla(lineas, estilos, ancho_disponible):
    filas = [_celdas(linea) for linea in lineas]
    if len(filas) > 1 and _es_separador(filas[1]):
        cabecera = filas[0]
        cuerpo = filas[2:]
    else:
        cabecera = filas[0]
        cuerpo = filas[1:]
    n = len(cabecera)
    datos = [[Paragraph(_en_linea(c), estilos["celda_titulo"]) for c in cabecera]]
    datos += [[Paragraph(_en_linea(c), estilos["celda"]) for c in fila] for fila in cuerpo]
    peso = [
        max(len(lineas[0].strip("|").split("|")[i]) if i < n else 1, 4)
        for i in range(n)
    ]
    total = sum(peso)
    anchos = [ancho_disponible * p / total for p in peso]
    tabla = Table(datos, colWidths=anchos, repeatRows=1, hAlign="LEFT")
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _COLOR_ACENTO),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _COLOR_FILA]),
        ("GRID", (0, 0), (-1, -1), 0.35, _COLOR_BORDE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return tabla


def _historia(texto_markdown, estilos, ancho_disponible):
    historia = []
    lineas = texto_markdown.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i].rstrip()
        if not linea.strip():
            i += 1
            continue
        if linea.startswith("```"):
            i += 1
            bloque = []
            while i < len(lineas) and not lineas[i].startswith("```"):
                bloque.append(html.escape(lineas[i].rstrip()))
                i += 1
            historia.append(Paragraph("<br/>".join(bloque) or "&nbsp;", estilos["codigo"]))
            historia.append(Spacer(1, 4))
            i += 1
            continue
        if linea.startswith("|"):
            bloque = []
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                bloque.append(lineas[i])
                i += 1
            historia.append(_tabla(bloque, estilos, ancho_disponible))
            historia.append(Spacer(1, 7))
            continue
        if linea.startswith("### "):
            historia.append(Paragraph(_en_linea(linea[4:]), estilos["subseccion"]))
        elif linea.startswith("## "):
            historia.append(Paragraph(_en_linea(linea[3:]), estilos["seccion"]))
        elif linea.startswith("# "):
            historia.append(Paragraph(_en_linea(linea[2:]), estilos["titulo"]))
        elif linea.lstrip().startswith("- "):
            historia.append(Paragraph(_en_linea(linea.strip()[2:]), estilos["lista"],
                                      bulletText="•"))
        else:
            historia.append(Paragraph(_en_linea(linea), estilos["cuerpo"]))
        i += 1
    return historia


def _pie(canvas, documento):
    canvas.saveState()
    canvas.setFont("DejaVu", 7)
    canvas.setFillColor(colors.HexColor("#5b6572"))
    canvas.drawString(2 * cm, 1.1 * cm, "Informe del análisis del resorte")
    canvas.drawRightString(landscape(A4)[0] - 2 * cm, 1.1 * cm, f"Página {documento.page}")
    canvas.restoreState()


def escribir_informe_pdf(texto_markdown, ruta):
    """Escribe el informe en PDF. Acepta una ruta o un objeto similar a archivo."""
    _registrar_fuentes()
    estilos = _estilos()
    margen_horizontal = 1.7 * cm
    margen_superior = 1.5 * cm
    margen_inferior = 1.7 * cm
    ancho_pagina, alto_pagina = landscape(A4)
    documento = BaseDocTemplate(
        str(ruta) if isinstance(ruta, (str, Path)) else ruta,
        pagesize=landscape(A4),
        leftMargin=margen_horizontal,
        rightMargin=margen_horizontal,
        topMargin=margen_superior,
        bottomMargin=margen_inferior,
        title="Informe del análisis del resorte",
        author="Laboratorio de Resortes",
    )
    marco = Frame(
        margen_horizontal,
        margen_inferior,
        ancho_pagina - 2 * margen_horizontal,
        alto_pagina - margen_superior - margen_inferior,
        id="cuerpo",
    )
    documento.addPageTemplates([
        PageTemplate(id="informe", frames=[marco], onPage=_pie)
    ])
    documento.build(
        _historia(texto_markdown, estilos, ancho_pagina - 2 * margen_horizontal)
    )


def informe_pdf_bytes(texto_markdown):
    """Devuelve el informe en PDF como bytes, sin escribir en disco."""
    destino = io.BytesIO()
    escribir_informe_pdf(texto_markdown, destino)
    return destino.getvalue()
