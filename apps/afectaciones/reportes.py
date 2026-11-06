"""
Generación de reportes Excel y PDF de SIGARM (Sección OPERADORES ESPECIALES - SAM DIROPESP).

Este módulo NO contiene lógica de negocio: solo formatea en Excel/PDF los
datos ya calculados por `ReporteAfectacionService`.
"""

from __future__ import annotations

import io
import re

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib.pagesizes import letter as PAGESIZE_LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.afectaciones.services import FichaCargoPersonal, correlativo_acta_por_efectivo

_MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def _fecha_en_palabras(dt) -> str:
    """Formatea un datetime como '14 de septiembre del año 2026'."""
    return (
        f"{dt.day} de {_MESES_ES[dt.month - 1]} del año {dt.year}"
    )

# --- Identidad institucional ---
INSTITUCION = "POLICÍA NACIONAL DEL PERÚ"
DIRECCION = "DIRECCIÓN NACIONAL DE OPERACIONES ESPECIALES"
UNIDAD = "SAM DIROPESP"
SISTEMA = "SIGARM - Sistema de Gestión de Armamento y Equipamiento Táctico"

# --- Paleta institucional (blanco/negro) ---
COLOR_ENCABEZADO = "FFFFFF"
COLOR_SUBENCABEZADO = "FFFFFF"
COLOR_TABLA_HEADER = "FFFFFF"
COLOR_TEXTO_OSCURO = "000000"
COLOR_FILA_ALTERNA = "FFFFFF"

FUENTE_TITULO = Font(name="Calibri", size=14, bold=True, color=COLOR_TEXTO_OSCURO)
FUENTE_SUBTITULO = Font(name="Calibri", size=11, bold=True, color=COLOR_TEXTO_OSCURO)
FUENTE_ENCABEZADO_TABLA = Font(name="Calibri", size=10, bold=True, color=COLOR_TEXTO_OSCURO)
FUENTE_NORMAL = Font(name="Calibri", size=10)
FUENTE_ETIQUETA = Font(name="Calibri", size=10, bold=True)

BORDE_FINO = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)

COLUMNAS_TABLA = [
    ("Tipo de Equipamiento", 26),
    ("Modelo", 20),
    ("N° de Serie", 18),
    ("Cantidad", 10),
    ("Fecha de Afectación", 20),
    ("Autorizado por (CIP)", 18),
    ("Observaciones", 30),
]


# ======================================================================
# EXCEL — Ficha individual
# ======================================================================
def generar_excel_ficha_cargo(
    ficha: FichaCargoPersonal, firmante=None
) -> io.BytesIO:
    """Genera un Excel (.xlsx) con la ficha de cargo unificada de UN efectivo."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Ficha de Cargo"

    ultima_columna = len(COLUMNAS_TABLA)
    _dibujar_membrete(ws, ultima_columna, subtitulo="FICHA DE CARGO DE ARMAMENTO Y EQUIPAMIENTO")
    fila_actual = _dibujar_datos_personal(ws, ficha, fila_inicio=6, ultima_columna=ultima_columna)
    fila_actual = _dibujar_tabla_items(ws, ficha.items, fila_inicio=fila_actual + 2)
    _dibujar_pie_firma(
        ws, fila_inicio=fila_actual + 3, ultima_columna=ultima_columna,
        ficha=ficha, firmante=firmante,
    )
    _ajustar_anchos_columna(ws)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


# ======================================================================
# EXCEL — Reporte de VARIOS efectivos (una hoja por efectivo)
# ======================================================================
def generar_excel_reporte_multiple(
    fichas: list[FichaCargoPersonal],
    titulo: str = "REPORTE DE DOTACIÓN - EFECTIVOS SELECCIONADOS",
    firmante=None,
) -> io.BytesIO:
    """
    Genera un Excel con UNA HOJA POR CADA EFECTIVO seleccionado, cada una
    con su ficha de cargo completa e independiente (mismo formato que la
    ficha individual, pero agrupadas en un solo archivo descargable).

    Args:
        fichas: Lista de fichas de cargo de los efectivos a incluir.
        titulo: Subtítulo institucional del reporte.

    Returns:
        Buffer en memoria (`io.BytesIO`) listo para descarga.
    """
    wb = Workbook()
    wb.remove(wb.active)  # se crea una hoja por efectivo, ninguna hoja "default"

    for ficha in fichas:
        # Nombre de hoja válido en Excel: máx 31 caracteres, sin caracteres especiales.
        nombre_hoja = f"{ficha.cip}"[:31]
        ws = wb.create_sheet(title=nombre_hoja)

        ultima_columna = len(COLUMNAS_TABLA)
        _dibujar_membrete(ws, ultima_columna, subtitulo=titulo)
        fila_actual = _dibujar_datos_personal(ws, ficha, fila_inicio=6, ultima_columna=ultima_columna)
        fila_actual = _dibujar_tabla_items(ws, ficha.items, fila_inicio=fila_actual + 2)
        _dibujar_pie_firma(
            ws, fila_inicio=fila_actual + 3, ultima_columna=ultima_columna,
            ficha=ficha, firmante=firmante,
        )
        _ajustar_anchos_columna(ws)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


# ======================================================================
# EXCEL — Reporte general (todo el batallón, una fila por ítem)
# ======================================================================
def generar_excel_reporte_general(fichas: list[FichaCargoPersonal]) -> io.BytesIO:
    """Genera un Excel con el reporte GENERAL de dotación (una fila = un ítem)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Reporte General OPERADORES ESPECIALES"

    columnas = [
        ("CIP", 12), ("Apellidos y Nombres", 32), ("Grado", 18),
        ("Tipo de Equipamiento", 24), ("Modelo", 18), ("N° de Serie", 16),
        ("Cantidad", 10), ("Fecha de Afectación", 20),
    ]
    ultima_columna = len(columnas)

    _dibujar_membrete(ws, ultima_columna, subtitulo="REPORTE GENERAL DE DOTACIÓN")

    fila = 6
    ws.cell(row=fila, column=1, value="Total de efectivos con equipamiento afectado:").font = FUENTE_ETIQUETA
    ws.cell(row=fila, column=3, value=sum(1 for f in fichas if f.total_items > 0)).font = FUENTE_NORMAL
    fila += 2

    fila_encabezado = fila
    for col_idx, (titulo, ancho) in enumerate(columnas, start=1):
        celda = ws.cell(row=fila_encabezado, column=col_idx, value=titulo)
        celda.font = Font(name="Calibri", size=10, bold=True, color="000000")
        celda.fill = PatternFill("solid", fgColor="FFFFFF")
        celda.alignment = Alignment(horizontal="center", vertical="center")
        celda.border = BORDE_FINO
    fila += 1

    fila_datos_inicio = fila
    for ficha in fichas:
        if not ficha.items:
            continue
        for item in ficha.items:
            _escribir_fila_reporte_general(ws, fila, ficha, item)
            fila += 1

    _aplicar_zebra(ws, fila_datos_inicio, fila - 1, ultima_columna)
    _ajustar_anchos_columna(ws)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


# ======================================================================
# PDF — Ficha individual
# ======================================================================
def _nro_acta(ficha: FichaCargoPersonal) -> int:
    """Número de acta por correlativo de EFECTIVO (no por ítem): devuelve el
    ordinal del policía según el orden cronológico de su primera afectación."""
    if not ficha.items:
        return 1
    return correlativo_acta_por_efectivo(ficha.personal_id)


def generar_pdf_ficha_cargo(
    ficha: FichaCargoPersonal, firmante=None
) -> io.BytesIO:
    """Genera un PDF con el ACTA DE AFECTACIÓN TEMPORAL de UN efectivo."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1 * cm, bottomMargin=2.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    # Una sola hoja con margen superior mínimo y mayor espacio inferior.
    nro = _nro_acta(ficha)
    titulo = f"ACTA DE AFECTACIÓN TEMPORAL PARA EL SERVICIO N° {nro:05d}-{timezone.localtime().year}"
    elementos = _construir_encabezado_pdf(titulo, codigo_barra_cip=ficha.cip)
    elementos += _construir_bloque_persona_pdf(ficha, firmante=firmante, nro_acta=nro)
    doc.build(
        elementos,
        onFirstPage=_dibujar_pie_pagina,
        onLaterPages=_dibujar_pie_pagina,
    )
    buffer.seek(0)
    return buffer


# ======================================================================
# PDF — Reporte de VARIOS efectivos (una sección por efectivo, con salto de página)
# ======================================================================
def generar_pdf_reporte_multiple(
    fichas: list[FichaCargoPersonal],
    titulo: str = "REPORTE DE DOTACIÓN - EFECTIVOS SELECCIONADOS",
    firmante=None,
) -> io.BytesIO:
    """
    Genera un único PDF que contiene la ficha de cargo de VARIOS efectivos,
    uno detrás de otro (cada uno inicia en una página nueva), útil cuando
    se solicita el reporte impreso de un grupo específico de policías.

    Args:
        fichas: Lista de fichas de cargo a incluir.
        titulo: Subtítulo institucional del reporte.

    Returns:
        Buffer en memoria (`io.BytesIO`) listo para descarga/impresión.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1 * cm, bottomMargin=2.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    elementos: list = []
    for indice, ficha in enumerate(fichas):
        elementos += _construir_encabezado_pdf(titulo, codigo_barra_cip=ficha.cip)
        elementos += _construir_bloque_persona_pdf(
            ficha, firmante=firmante, nro_acta=_nro_acta(ficha)
        )
        if indice < len(fichas) - 1:
            elementos.append(PageBreak())

    doc.build(
        elementos,
        onFirstPage=_dibujar_pie_pagina,
        onLaterPages=_dibujar_pie_pagina,
    )
    buffer.seek(0)
    return buffer


# ======================================================================
# Helpers internos — EXCEL
# ======================================================================
def _dibujar_membrete(ws: Worksheet, ultima_columna: int, subtitulo: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ultima_columna)
    c = ws.cell(row=1, column=1, value=INSTITUCION)
    c.font = FUENTE_TITULO
    c.fill = PatternFill("solid", fgColor=COLOR_ENCABEZADO)
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 22

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ultima_columna)
    c = ws.cell(row=2, column=1, value=DIRECCION)
    c.font = FUENTE_SUBTITULO
    c.fill = PatternFill("solid", fgColor=COLOR_SUBENCABEZADO)
    c.alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=ultima_columna)
    c = ws.cell(row=3, column=1, value=UNIDAD)
    c.font = FUENTE_SUBTITULO
    c.fill = PatternFill("solid", fgColor=COLOR_SUBENCABEZADO)
    c.alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells(start_row=4, start_column=1, end_row=4, end_column=ultima_columna)
    c = ws.cell(row=4, column=1, value=subtitulo)
    c.font = Font(name="Calibri", size=12, bold=True)
    c.alignment = Alignment(horizontal="center", vertical="center")

    fecha_generacion = timezone.localtime().strftime("%d/%m/%Y %H:%M")
    ws.merge_cells(start_row=5, start_column=1, end_row=5, end_column=ultima_columna)
    c = ws.cell(row=5, column=1, value=f"{SISTEMA} — Generado el {fecha_generacion}")
    c.font = Font(name="Calibri", size=8, italic=True, color="666666")
    c.alignment = Alignment(horizontal="center")


def _dibujar_datos_personal(
    ws: Worksheet, ficha: FichaCargoPersonal, fila_inicio: int, ultima_columna: int
) -> int:
    datos = [
        ("CIP:", ficha.cip, "DNI:", ficha.dni),
        ("Apellidos y Nombres:", f"{ficha.apellidos}, {ficha.nombres}", "Grado:", ficha.grado),
        ("Categoría:", ficha.categoria, "Estado:", ficha.estado),
        ("Total de ítems a cargo:", str(ficha.total_items), "", ""),
    ]
    fila = fila_inicio
    for etiqueta_1, valor_1, etiqueta_2, valor_2 in datos:
        ws.cell(row=fila, column=1, value=etiqueta_1).font = FUENTE_ETIQUETA
        ws.cell(row=fila, column=2, value=valor_1).font = FUENTE_NORMAL
        if etiqueta_2:
            ws.cell(row=fila, column=4, value=etiqueta_2).font = FUENTE_ETIQUETA
            ws.cell(row=fila, column=5, value=valor_2).font = FUENTE_NORMAL
        fila += 1
    return fila


def _dibujar_tabla_items(ws: Worksheet, items: list, fila_inicio: int) -> int:
    fila = fila_inicio
    ultima_columna = len(COLUMNAS_TABLA)
    for col_idx, (titulo, _ancho) in enumerate(COLUMNAS_TABLA, start=1):
        celda = ws.cell(row=fila, column=col_idx, value=titulo)
        celda.font = Font(name="Calibri", size=10, bold=True, color="000000")
        celda.fill = PatternFill("solid", fgColor="FFFFFF")
        celda.alignment = Alignment(horizontal="center", vertical="center")
        celda.border = BORDE_FINO
    fila += 1

    fila_datos_inicio = fila
    if not items:
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=ultima_columna)
        celda = ws.cell(row=fila, column=1, value="El efectivo no tiene equipamiento afectado actualmente.")
        celda.font = Font(name="Calibri", size=10, italic=True, color="888888")
        celda.alignment = Alignment(horizontal="center")
        fila += 1
    else:
        for item in items:
            valores = [
                item.tipo_equipamiento,
                item.modelo,
                item.numero_serie or "— (por lote) —",
                item.cantidad,
                item.fecha_afectacion.strftime("%d/%m/%Y %H:%M"),
                item.autorizado_por or "—",
                item.observaciones or "—",
            ]
            for col_idx, valor in enumerate(valores, start=1):
                celda = ws.cell(row=fila, column=col_idx, value=valor)
                celda.font = FUENTE_NORMAL
                celda.border = BORDE_FINO
                celda.alignment = Alignment(
                    horizontal="center" if col_idx in (3, 4) else "left", vertical="center"
                )
            fila += 1

    _aplicar_zebra(ws, fila_datos_inicio, fila - 1, ultima_columna)
    return fila


def _escribir_fila_reporte_general(ws: Worksheet, fila: int, ficha: FichaCargoPersonal, item) -> None:
    valores = [
        ficha.cip,
        f"{ficha.apellidos}, {ficha.nombres}",
        ficha.grado,
        item.tipo_equipamiento,
        item.modelo,
        item.numero_serie or "— (por lote) —",
        item.cantidad,
        item.fecha_afectacion.strftime("%d/%m/%Y %H:%M"),
    ]
    for col_idx, valor in enumerate(valores, start=1):
        celda = ws.cell(row=fila, column=col_idx, value=valor)
        celda.font = FUENTE_NORMAL
        celda.border = BORDE_FINO


def _dibujar_pie_firma(
    ws: Worksheet,
    fila_inicio: int,
    ultima_columna: int,
    ficha: FichaCargoPersonal | None = None,
    firmante=None,
) -> None:
    def _bloque_izquierdo() -> str:
        lineas = [
            "___________________________________",
            "",
            f"CIP: {ficha.cip}",
            f"{ficha.nombres} {ficha.apellidos.upper()}",
            f"{ficha.grado} PNP",
            "RECIBIÓ CONFORME",
        ]
        return "\n".join(lineas)

    def _bloque_derecho() -> str:
        entregador = firmante
        if ficha and ficha.encargado_cip and ficha.encargado_apellidos:
            entregador = ficha
        if entregador is ficha:
            cip = ficha.encargado_cip
            nombre = f"{ficha.encargado_nombres} {ficha.encargado_apellidos.upper()}"
            grado = f"{ficha.encargado_grado} PNP"
        else:
            cip = entregador.cip if entregador else ""
            nombre = f"{entregador.nombres} {entregador.apellidos.upper()}" if entregador else ""
            grado = f"{entregador.grado} PNP" if entregador else ""
        lineas = [
            "___________________________________",
            "",
            f"CIP: {cip}",
            nombre,
            grado,
            "ENTREGÓ CONFORME",
        ]
        return "\n".join(lineas)

    alineacion = Alignment(horizontal="center", vertical="top", wrap_text=True)
    n_filas = 8
    fila = fila_inicio + 2

    col_separador = (ultima_columna // 2) + 1
    izquierda_fin = col_separador - 1
    derecha_ini = col_separador + 1
    if derecha_ini > ultima_columna:
        derecha_ini = ultima_columna

    ws.merge_cells(
        start_row=fila, start_column=1,
        end_row=fila + n_filas - 1, end_column=izquierda_fin,
    )
    celda = ws.cell(row=fila, column=1, value=_bloque_izquierdo())
    celda.font = FUENTE_NORMAL
    celda.alignment = alineacion

    ws.merge_cells(
        start_row=fila, start_column=derecha_ini,
        end_row=fila + n_filas - 1, end_column=ultima_columna,
    )
    celda = ws.cell(row=fila, column=derecha_ini, value=_bloque_derecho())
    celda.font = FUENTE_NORMAL
    celda.alignment = alineacion

    for r in range(fila, fila + n_filas):
        ws.row_dimensions[r].height = 14


def _aplicar_zebra(ws: Worksheet, fila_inicio: int, fila_fin: int, ultima_columna: int) -> None:
    for fila in range(fila_inicio, fila_fin + 1):
        if (fila - fila_inicio) % 2 == 1:
            for col in range(1, ultima_columna + 1):
                ws.cell(row=fila, column=col).fill = PatternFill("solid", fgColor=COLOR_FILA_ALTERNA)


def _ajustar_anchos_columna(ws: Worksheet) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        longitud_max = max(
            (len(str(c.value)) for c in col_cells if c.value is not None), default=0
        )
        ws.column_dimensions[col_letter].width = min(max(longitud_max + 4, 12), 40)


# ======================================================================
# Helpers internos — PDF
# ======================================================================
class _CodigoBarrasVertical(Flowable):
    """Código de barras Code128 dibujado en orientación vertical (90°)."""

    def __init__(self, valor: str, bar_height: float = 16, bar_width: float = 1.1):
        from reportlab.graphics.barcode import createBarcodeDrawing

        super().__init__()
        self._dibujo = createBarcodeDrawing(
            "Code128",
            value=str(valor),
            barHeight=bar_height,
            barWidth=bar_width,
            quiet=1,
        )

    def wrap(self, availWidth, availHeight):
        # Al rotar 90°, el alto visual = ancho del código y viceversa.
        self.width = self._dibujo.height
        self.height = self._dibujo.width
        return self.width, self.height

    def draw(self):
        canv = self.canv
        canv.saveState()
        canv.translate(self._dibujo.height, 0)
        canv.rotate(90)
        self._dibujo.drawOn(canv, 0, 0)
        canv.restoreState()


def _construir_encabezado_pdf(subtitulo: str, codigo_barra_cip: str | None = None) -> list:
    """Construye el encabezado del ACTA: membrete institucional centrado (en
    blanco y negro) y, al lado derecho, el código de barras VERTICAL generado
    a partir del CIP del efectivo que recibe el equipamiento."""
    estilos = getSampleStyleSheet()

    estilo_institucion = ParagraphStyle(
        "Institucion", parent=estilos["Normal"], fontSize=14, leading=18,
        alignment=TA_CENTER, fontName="Helvetica-Bold",
    )
    estilo_direccion = ParagraphStyle(
        "Direccion", parent=estilos["Normal"], fontSize=10, leading=14,
        alignment=TA_CENTER, fontName="Helvetica-Bold",
    )
    estilo_subtitulo = ParagraphStyle(
        "Subtitulo", parent=estilos["Normal"], fontSize=12, leading=16,
        alignment=TA_CENTER, fontName="Helvetica-Bold", spaceAfter=4,
    )

    texto_institucional = Table(
        [
            [Paragraph(INSTITUCION, estilo_institucion)],
            [Paragraph(DIRECCION, estilo_direccion)],
            [Paragraph(UNIDAD, estilo_direccion)],
        ],
        colWidths=[15 * cm],
    )
    texto_institucional.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    encabezado = texto_institucional
    if codigo_barra_cip:
        barra = _CodigoBarrasVertical(codigo_barra_cip)
        # Columna fantasma izquierda balancea el ancho del barcode derecho
        # para que el membrete quede centrado exactamente en la página.
        ancho_barra = 1.6 * cm
        encabezado = Table(
            [[None, texto_institucional, barra]],
            colWidths=[ancho_barra, 15 * cm, ancho_barra],
            hAlign="CENTER",
        )
        encabezado.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 0), (1, 0), "CENTER"),
            ("ALIGN", (2, 0), (2, 0), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))

    return [
        encabezado,
        Spacer(1, 6),
        Paragraph(subtitulo, estilo_subtitulo),
        Spacer(1, 8),
    ]


def _dibujar_pie_pagina(canvas, doc) -> None:
    """Pie de página fijo en todo el documento: sistema + fecha/hora de generación."""
    fecha_generacion = timezone.localtime().strftime("%d/%m/%Y %H:%M")
    canvas.saveState()
    canvas.setFont("Helvetica-Oblique", 7)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawRightString(
        doc.pagesize[0] - 1.5 * cm,
        0.7 * cm,
        f"{SISTEMA} — Generado el {fecha_generacion}",
    )
    canvas.restoreState()


def _construir_bloque_persona_pdf(
    ficha: FichaCargoPersonal, firmante=None, nro_acta: int | None = None
) -> list:
    """Construye el ACTA DE AFECTACIÓN TEMPORAL: datos del efectivo, autorizador,
    encargado y su tabla de equipamiento afectado, para el PDF."""
    estilos = getSampleStyleSheet()

    # ── Estilos ──────────────────────────────────────────────────────
    estilo_seccion = ParagraphStyle(
        "Seccion", parent=estilos["Normal"], fontName="Helvetica-Bold",
        fontSize=9.5, leading=13, spaceBefore=7, spaceAfter=2,
    )
    estilo_label = ParagraphStyle(
        "Label", parent=estilos["Normal"], fontName="Helvetica-Bold",
        fontSize=9, leading=12, alignment=TA_LEFT,
    )
    estilo_valor = ParagraphStyle(
        "Valor", parent=estilos["Normal"], fontSize=9, leading=12, alignment=TA_LEFT,
    )
    estilo_parrafo = ParagraphStyle(
        "Parrafo", parent=estilos["Normal"], fontSize=8.5, leading=11.5,
        alignment=TA_JUSTIFY, spaceAfter=5,
    )
    estilo_nota = ParagraphStyle(
        "Nota", parent=estilos["Normal"], fontSize=7.8, leading=10,
        alignment=TA_JUSTIFY, spaceAfter=4,
    )
    estilo_encabezado = ParagraphStyle(
        "EncabezadoTabla", parent=estilos["Normal"], fontName="Helvetica-Bold",
        fontSize=7.5, leading=9, alignment=TA_CENTER, textColor=colors.white,
        wordWrap="LTR",
    )
    estilo_celda = ParagraphStyle(
        "CeldaTabla", parent=estilos["Normal"], fontSize=7.5, leading=9.5,
        alignment=TA_LEFT, wordWrap="LTR",
    )
    estilo_celda_centro = ParagraphStyle(
        "CeldaTablaCentro", parent=estilo_celda, alignment=TA_CENTER,
    )

    # ── 1. DATOS DEL PERSONAL POLICIAL AFECTADO ─────────────────────
    datos_personales = [
        ["Grado Policial:", f"{ficha.grado} PNP"],
        ["Apellidos y Nombres:", f"{ficha.apellidos}, {ficha.nombres}."],
        ["CIP / DNI:", f"CIP N° {ficha.cip} / DNI N° {ficha.dni}"],
    ]
    filas_datos = [[Paragraph(t, estilo_label), Paragraph(v, estilo_valor)] for t, v in datos_personales]
    tabla_datos = Table(filas_datos, colWidths=[4.5 * cm, 12.5 * cm])
    tabla_datos.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    # ── 2. AUTORIZADO / ENTREGADO POR ───────────────────────────────
    jefe_que_autoriza = "—"
    if ficha.autorizado_cip and ficha.autorizado_apellidos:
        jefe_que_autoriza = (
            f"{ficha.autorizado_grado or ''} PNP {ficha.autorizado_apellidos}, "
            f"{ficha.autorizado_nombres or ''} – CIP {ficha.autorizado_cip}"
        ).strip(" ")
    encargado_dato = firmante
    if ficha.encargado_cip and ficha.encargado_apellidos:
        encargado_dato = ficha
    encargado = "—"
    if encargado_dato:
        if encargado_dato is ficha:
            encargado = (
                f"{ficha.encargado_grado} PNP {ficha.encargado_apellidos}, "
                f"{ficha.encargado_nombres} – CIP {ficha.encargado_cip}"
            )
        else:
            encargado = (
                f"{firmante.grado} PNP {firmante.apellidos}, {firmante.nombres} – CIP {firmante.cip}"
            )
    autorizado = [
        ["Jefe que Autoriza:", jefe_que_autoriza],
        ["Encargado:", encargado],
    ]
    filas_autorizado = [[Paragraph(t, estilo_label), Paragraph(v, estilo_valor)] for t, v in autorizado]
    tabla_autorizado = Table(filas_autorizado, colWidths=[4.5 * cm, 12.5 * cm])
    tabla_autorizado.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    # ── 3. INVENTARIO DE EQUIPAMIENTO EN AFECTACIÓN ─────────────────
    encabezados = ["CLASE DE EQUIPO", "MARCA / MODELO", "N° SERIE / CÓDIGO", "LOTE", "FECHA ASIG."]
    anchos_tabla = [4.2 * cm, 4.4 * cm, 3.9 * cm, 2.6 * cm, 2.4 * cm]

    filas_items = [[Paragraph(h, estilo_encabezado) for h in encabezados]]

    def _celda(valor: str, centro: bool = False) -> Paragraph:
        return Paragraph(valor, estilo_celda_centro if centro else estilo_celda)

    if not ficha.items:
        filas_items.append([_celda("Sin equipamiento afectado actualmente.")] + [_celda("") for _ in range(4)])
    else:
        for item in ficha.items:
            marca_modelo = item.modelo
            if getattr(item, "marca", None):
                marca_modelo = f"{item.marca} / {item.modelo}"
            filas_items.append([
                _celda(item.tipo_equipamiento.upper()),
                _celda(marca_modelo),
                _celda(item.numero_serie or "—"),
                _celda(item.lote_codigo or "—", centro=True),
                _celda(item.fecha_afectacion.strftime("%d/%m/%Y"), centro=True),
            ])

    tabla_items = Table(
        filas_items,
        colWidths=anchos_tabla,
        repeatRows=1,
    )
    estilo_tabla = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.black),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#333333")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for fila_idx in range(1, len(filas_items)):
        if fila_idx % 2 == 0:
            estilo_tabla.append(
                ("BACKGROUND", (0, fila_idx), (-1, fila_idx), colors.HexColor("#F2F2F2"))
            )
    tabla_items.setStyle(TableStyle(estilo_tabla))

    # ── 4. OBSERVACIONES GENERALES ──────────────────────────────────
    fecha_referencia = timezone.now()
    if ficha.items:
        fecha_referencia = min(i.fecha_afectacion for i in ficha.items)

    observaciones = "EL MATERIAL SE ENCUENTRA OPERATIVO Y EN BUEN ESTADO DE CONSERVACIÓN."
    notas_texto = [
        "<b>DECLARACIÓN DE COMPROMISO Y CUSTODIA:</b> El efectivo policial receptor se compromete a "
        "mantener la integridad, operatividad y buen uso del equipamiento táctico asignado en "
        "afectación temporal, asumiendo la responsabilidad física y legal de su custodia. En "
        "cumplimiento con la Directiva N° 04-09-2018-DIRGEN-PNP/DIVLOG-B (RD N° 192-2018-DIRGEN/DIRCOAS-PNP) "
        "y la Ley N° 30714 (Régimen Disciplinario de la PNP), queda prohibido el uso no autorizado, "
        "ceder o modificar el equipo de propiedad del Estado.",
        "<b>NOTA IMPORTANTE:</b> De igual forma, el efectivo policial queda obligado a comunicar "
        "oportunamente cualquier salida de COMISIÓN o periodo de VACACIONES, a fin de que la Oficina "
        "SAM DIROPESP realice la verificación de la operatividad de todos sus equipos afectados.",
    ]

    # ── Firmas ──────────────────────────────────────────────────────
    estilo_firma_espacio = ParagraphStyle(
        "FirmaEspacio", parent=estilos["Normal"], fontSize=2, leading=58.5,
        alignment=TA_CENTER,
    )
    estilo_firma_titulo = ParagraphStyle(
        "FirmaCargo", parent=estilos["Normal"], fontSize=9, leading=12,
        alignment=TA_CENTER, fontName="Helvetica-Bold",
    )
    estilo_firma_cip = ParagraphStyle(
        "FirmaCIP", parent=estilos["Normal"], fontSize=10, leading=13,
        alignment=TA_CENTER, fontName="Helvetica-Bold",
    )
    estilo_firma_nombre = ParagraphStyle(
        "FirmaNombre", parent=estilos["Normal"], fontSize=10, leading=13,
        alignment=TA_CENTER, fontName="Helvetica-Bold",
    )
    estilo_firma_grado = ParagraphStyle(
        "FirmaGrado", parent=estilos["Normal"], fontSize=9.5, leading=12,
        alignment=TA_CENTER, fontName="Helvetica-Bold",
    )

    def _tabla_firma(cip, nombre, grado, cargo) -> Table:
        """Tabla de firma oficial PNP: espacio para firmar (con línea trazada
        clara), CIP → nombre → grado PNP → cargo."""
        filas = [
            [Spacer(1, 42.5)],
            [Paragraph(f"CIP: {cip}", estilo_firma_cip)],
            [Paragraph(nombre, estilo_firma_nombre)],
            [Paragraph(f"{grado} PNP", estilo_firma_grado)],
            [Paragraph(cargo.upper(), estilo_firma_titulo)],
        ]
        tabla = Table(filas, colWidths=[8.5 * cm])
        tabla.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            # Línea de firma: trazo sobre la celda CIP, dejando el espacio
            # superior (fila 0) libre para estampar la firma.
            ("LINEABOVE", (0, 1), (0, 1), 1.2, colors.black),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]))
        return tabla

    firma_izq = _tabla_firma(
        cip=ficha.cip,
        nombre=f"{ficha.nombres} {ficha.apellidos.upper()}",
        grado=ficha.grado,
        cargo="RECIBIÓ CONFORME",
    )

    entregador = firmante
    if ficha.encargado_cip and ficha.encargado_apellidos:
        entregador = ficha
    if entregador:
        if entregador is ficha:
            firma_der = _tabla_firma(
                cip=ficha.encargado_cip,
                nombre=f"{ficha.encargado_nombres} {ficha.encargado_apellidos.upper()}",
                grado=ficha.encargado_grado,
                cargo="ENTREGÓ CONFORME",
            )
        else:
            firma_der = _tabla_firma(
                cip=firmante.cip,
                nombre=f"{firmante.nombres} {firmante.apellidos.upper()}",
                grado=firmante.grado,
                cargo="ENTREGÓ CONFORME",
            )
    else:
        firma_der = _tabla_firma(
            cip="", nombre="", grado="", cargo="ENTREGÓ CONFORME",
        )

    tabla_firmas = Table([[firma_izq, firma_der]], colWidths=[9 * cm, 9 * cm])
    tabla_firmas.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))

    preambulo = (
        "En la sede de la Base DIROESP, siendo las horas del día "
        f"{_fecha_en_palabras(fecha_referencia)}, se hace constar de manera detallada el "
        "equipamiento policial que el efectivo abajo firmante mantiene BAJO SU CARGO Y "
        "RESPONSABILIDAD OPERATIVA, conforme al siguiente inventario unificado:"
    )

    return [
        Paragraph(preambulo, estilo_parrafo),
        Paragraph("1. DATOS DEL PERSONAL POLICIAL AFECTADO", estilo_seccion),
        tabla_datos,
        Paragraph("2. AUTORIZADO / ENTREGADO POR", estilo_seccion),
        tabla_autorizado,
        Paragraph("3. INVENTARIO DE EQUIPAMIENTO EN AFECTACIÓN", estilo_seccion),
        tabla_items,
        Paragraph("4. OBSERVACIONES GENERALES", estilo_seccion),
        Paragraph(observaciones, estilo_parrafo),
        Paragraph(notas_texto[0], estilo_nota),
        Paragraph(notas_texto[1], estilo_nota),
        Spacer(1, 12),
        tabla_firmas,
        Spacer(1, 8),
    ]


# ======================================================================
# PDF — ACTA DE COMPROMISO DE REGULARIZACIÓN
# ======================================================================
def _estilos_acta_compromiso(estilos):
    """Estilos tipográficos del acta de compromiso (tabla resumen + firmas)."""
    return {
        "seccion": ParagraphStyle(
            "AcSeccion", parent=estilos["Normal"], fontName="Helvetica-Bold",
            fontSize=9.5, leading=13, spaceBefore=8, spaceAfter=3,
        ),
        "parrafo": ParagraphStyle(
            "AcParrafo", parent=estilos["Normal"], fontSize=8.5, leading=11.5,
            alignment=TA_JUSTIFY, spaceAfter=5,
        ),
        "nota": ParagraphStyle(
            "AcNota", parent=estilos["Normal"], fontSize=7.6, leading=10,
            alignment=TA_JUSTIFY, spaceAfter=4,
        ),
        "label": ParagraphStyle(
            "AcLabel", parent=estilos["Normal"], fontName="Helvetica-Bold",
            fontSize=9, leading=12,
        ),
        "valor": ParagraphStyle(
            "AcValor", parent=estilos["Normal"], fontSize=9, leading=12,
        ),
        "celda": ParagraphStyle(
            "AcCelda", parent=estilos["Normal"], fontSize=7.2, leading=9,
            wordWrap="LTR",
        ),
        "celda_centro": ParagraphStyle(
            "AcCeldaCentro", parent=estilos["Normal"], fontSize=7.2, leading=9,
            alignment=TA_CENTER, wordWrap="LTR",
        ),
        "th": ParagraphStyle(
            "AcTh", parent=estilos["Normal"], fontName="Helvetica-Bold",
            fontSize=7.2, leading=9, alignment=TA_CENTER, textColor=colors.white,
            wordWrap="LTR",
        ),
        # Estilos de firma equivalentes a los de la ficha de cargo (afectaciones):
        # mismas tipografías y tamaños para que el bloque se vea idéntico.
        "firma_cip": ParagraphStyle(
            "AcFirmaCip", parent=estilos["Normal"], fontSize=10, leading=13,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        ),
        "firma_nombre": ParagraphStyle(
            "AcFirmaNombre", parent=estilos["Normal"], fontSize=10, leading=13,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        ),
        "firma_grado": ParagraphStyle(
            "AcFirmaGrado", parent=estilos["Normal"], fontSize=9.5, leading=12,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        ),
        "firma_titulo": ParagraphStyle(
            "AcFirmaTitulo", parent=estilos["Normal"], fontName="Helvetica-Bold",
            fontSize=9, leading=12, alignment=TA_CENTER,
        ),
    }


# Patrón de trazo punteado para las líneas de firma del acta.
_DASH_PUNTEADO = (1, 2)


def _bloque_firma_participante(participante, est) -> Table:
    """Espacio de firma individual del efectivo obligado (línea + CIP + nombre)."""
    filas = [
        [Spacer(1, 42.5)],
        [Paragraph(f"CIP: {participante.cip}", est["firma_cip"])],
        [Paragraph(
            f"{participante.nombres} {participante.apellidos.upper()}", est["firma_nombre"]
        )],
        [Paragraph(
            f"{participante.grado} PNP" if participante.grado else "", est["firma_grado"]
        )],
        [Paragraph("FIRMA DEL COMPROMETIDO", est["firma_titulo"])],
    ]
    tabla = Table(filas, colWidths=[8.6 * cm])
    tabla.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        # Línea de firma punteada sobre la celda CIP; la fila 0 queda libre
        # para estampar la rúbrica.
        ("LINEABOVE", (0, 1), (0, 1), 1, colors.black, 1, _DASH_PUNTEADO),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return tabla


def _datos_firma_encargado(acta) -> tuple[str, str, str]:
    """
    Devuelve (CIP, nombre, grado) del encargado que constata la falta.

    Se prefiere el efectivo enlazado; si no estuviera disponible se
    reconstruyen los datos desde el texto congelado al emitir
    (``"<grado> PNP <apellidos>, <nombres> - CIP <n>"``).
    """
    encargado = getattr(acta, "encargado", None)
    if encargado is not None:
        grado = encargado.grado.nombre if getattr(encargado, "grado", None) else ""
        nombre = f"{encargado.nombres} {encargado.apellidos.upper()}".strip()
        return encargado.cip or "", nombre, grado

    texto = (acta.encargado_texto or "").strip()
    if not texto:
        return "", "", ""
    cip = ""
    coincidencia_cip = re.search(r"CIP\s*([0-9]+)", texto, re.IGNORECASE)
    if coincidencia_cip:
        cip = coincidencia_cip.group(1)
    base = re.sub(r"\s*-\s*CIP\s*[0-9]+\s*$", "", texto, flags=re.IGNORECASE).strip()
    coincidencia = re.match(r"^(.*?)\s+PNP\s+(.+)$", base)
    if coincidencia:
        return cip, coincidencia.group(2).strip(), coincidencia.group(1).strip()
    return cip, base, ""


def _bloque_firma_encargado(acta, est) -> Table:
    """
    Espacio de firma del ENCARGADO que constata la falta y concede el plazo.

    Mismo diseño que la ficha de cargo (afectaciones): CIP, nombres, grado PNP
    y cargo, con la línea de firma punteada. Se usan los datos congelados al
    emitir para que el documento no cambie después.
    """
    cip, nombre, grado = _datos_firma_encargado(acta)
    filas = [
        [Spacer(1, 42.5)],
        [Paragraph(f"CIP: {cip}" if cip else "CIP: —", est["firma_cip"])],
        [Paragraph(nombre or "—", est["firma_nombre"])],
        [Paragraph(f"{grado} PNP" if grado else "—", est["firma_grado"])],
        [Paragraph("CONSTATA LA FALTA", est["firma_titulo"])],
    ]
    tabla = Table(filas, colWidths=[9 * cm], hAlign="CENTER")
    tabla.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEABOVE", (0, 1), (0, 1), 1, colors.black, 1, _DASH_PUNTEADO),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return tabla


def _tabla_firmas_en_linea(participantes, est) -> Table:
    """Varias firmas en la misma página, repartidas en filas de dos columnas."""
    firmas = [_bloque_firma_participante(p, est) for p in participantes]
    filas = []
    for i in range(0, len(firmas), 2):
        pareja = firmas[i : i + 2]
        if len(pareja) == 1:
            pareja.append(Spacer(1, 1))
        filas.append([pareja[0], pareja[1]])
    tabla = Table(filas, colWidths=[9 * cm, 9 * cm], hAlign="CENTER")
    tabla.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return tabla


def generar_pdf_acta_compromiso(acta) -> io.BytesIO:
    """
    Genera el PDF del ACTA DE COMPROMISO DE REGULARIZACIÓN.

    El acta tiene respaldo digital (esta tabla en la BD) y respaldo físico (el
    PDF que imprime y firma cada efectivo). Con hasta dos firmantes las firmas
    caben en una sola hoja; con más de dos, cada efectivo tiene su propia hoja
    con el detalle de lo que debe y su espacio de firma.
    """
    estilos_base = getSampleStyleSheet()
    est = _estilos_acta_compromiso(estilos_base)
    participantes = list(acta.participantes.all())

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1 * cm, bottomMargin=2.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )

    # ── Encabezado institucional + título ──
    elementos = _construir_encabezado_pdf(
        f"ACTA DE COMPROMISO DE REGULARIZACIÓN N° {acta.codigo}"
    )

    # ── Datos del acta ──
    emitido = timezone.localtime(acta.fecha_emision)
    # "Emitida por" es el ENCARGADO que constata la falta y concede el plazo,
    # no el usuario del sistema que pulsó el botón. Se usa el texto congelado
    # al emitir para que el documento no cambie si luego se actualiza el
    # efectivo.
    emitidor = acta.encargado_texto or "—"

    fecha_emision_legible = f"{emitido:%d/%m/%Y}"
    hora_emision = f"{emitido:%H:%M}"
    fecha_limite_legible = f"{acta.fecha_limite:%d/%m/%Y}"

    datos_acta = [
        ["Lugar y fecha:", f"{acta.lugar}, {fecha_emision_legible} a las {hora_emision} horas."],
        ["Código de acta:", f"{acta.codigo}"],
        ["Plazo de compromiso:", f"{acta.plazo_dias} días calendario."],
        ["Fecha límite:", fecha_limite_legible],
        ["Emitida por:", emitidor],
    ]
    tabla_datos = Table(
        [[Paragraph(t, est["label"]), Paragraph(v, est["valor"])] for t, v in datos_acta],
        colWidths=[4.5 * cm, 12.5 * cm],
    )
    tabla_datos.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#BBBBBB")),
    ]))

    # ── Declaración de compromiso ──
    if acta.motivo:
        cabecera_motivo = f"<b>Motivo de la convocatoria:</b> {acta.motivo}"
    else:
        cabecera_motivo = (
            "<b>Motivo de la convocatoria:</b> regularización de accesorios faltantes "
            "y de equipamiento pendiente de devolución."
        )

    declaracion = (
        f"{cabecera_motivo}<br/><br/>"
        "En la sede de la Oficina SAM DIROPESP, siendo las horas del día "
        f"{_fecha_en_palabras(emitido)}, el oficial ENCARGADO, quien constata la falta "
        f"y concede el plazo de <b>{acta.plazo_dias} días "
        "calendario</b> contados desde la emisión de la presente acta, deja constancia "
        "que los efectivos policiales que la suscriben se obligan a regularizar los "
        "elementos detallados en el cuadro siguiente, sean accesorios faltantes o "
        "equipamiento pendiente de devolución, y hacen constar que asumen la "
        "responsabilidad de su entrega oportuna en las mismas condiciones en que "
        "fueron recibidos."
    )

    elementos += [
        tabla_datos,
        Spacer(1, 8),
        Paragraph(declaracion, est["parrafo"]),
        Paragraph("1. RELACIÓN DE EFECTIVOS COMPROMETIDOS", est["seccion"]),
    ]

    # ── Cuadro resumen de comprometidos ──
    encabezados = ["N°", "CIP", "GRADO", "APELLIDOS Y NOMBRES", "MOTIVO / PENDIENTE", "DÍAS"]
    anchos = [0.9 * cm, 2.1 * cm, 2.4 * cm, 4.6 * cm, 5.0 * cm, 1.4 * cm]
    filas = [[Paragraph(h, est["th"]) for h in encabezados]]
    for i, p in enumerate(participantes, start=1):
        motivo = (p.motivo_novedad or "").strip() or "Equipamiento pendiente de devolución."
        filas.append([
            Paragraph(str(i), est["celda_centro"]),
            Paragraph(p.cip, est["celda_centro"]),
            Paragraph(p.grado or "—", est["celda_centro"]),
            Paragraph(f"{p.apellidos}, {p.nombres}", est["celda"]),
            Paragraph(motivo[:220], est["celda"]),
            Paragraph(str(p.dias_pendientes_max) if p.dias_pendientes_max else "—", est["celda_centro"]),
        ])

    tabla_resumen = Table(filas, colWidths=anchos, repeatRows=1)
    estilo_resumen = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.black),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#333333")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for idx in range(1, len(filas)):
        if idx % 2 == 0:
            estilo_resumen.append(
                ("BACKGROUND", (0, idx), (-1, idx), colors.HexColor("#F2F2F2"))
            )
    tabla_resumen.setStyle(TableStyle(estilo_resumen))

    elementos += [
        tabla_resumen,
        Spacer(1, 10),
        Paragraph(
            "Los firmantes se comprometen a presentar la justificación correspondiente "
            "ante la Oficina SAM DIROPESP hasta la fecha límite indicada. El incumplimiento "
            "habilita a esa Oficina a requerir el equipo y a informar al mando.",
            est["nota"],
        ),
    ]

    # ── Firmas: en línea si son pocos, hoja por efectivo si son muchos ──
    if len(participantes) <= 2:
        elementos += [
            Spacer(1, 6),
            Paragraph("2. FIRMAS DE LOS COMPROMETIDOS", est["seccion"]),
            _tabla_firmas_en_linea(participantes, est),
            Spacer(1, 4),
            Paragraph("3. CONSTATA LA FALTA Y CONCEDE EL PLAZO", est["seccion"]),
            _bloque_firma_encargado(acta, est),
        ]
    else:
        # La hoja de relación lleva la firma del encargado; cada efectivo
        # firma en su propia hoja.
        elementos += [
            Spacer(1, 6),
            Paragraph("2. CONSTATA LA FALTA Y CONCEDE EL PLAZO", est["seccion"]),
            _bloque_firma_encargado(acta, est),
        ]
        for i, p in enumerate(participantes, start=1):
            elementos.append(PageBreak())
            elementos += _hoja_firma_individual(p, est, i, len(participantes), doc)

    doc.build(
        elementos,
        onFirstPage=_dibujar_pie_pagina,
        onLaterPages=_dibujar_pie_pagina,
    )
    buffer.seek(0)
    return buffer


def _hoja_firma_individual(participante, est, indice: int, total: int, doc) -> list:
    """Hoja individual: recordatorio de lo que debe ese efectivo + su firma."""
    encabezado = (
        f"ACTA DE COMPROMISO DE REGULARIZACIÓN — {participante.cip} "
        f"({indice}/{total})"
    )
    elementos = _construir_encabezado_pdf(encabezado)

    identidad = [
        ["Grado Policial:", f"{participante.grado} PNP" if participante.grado else "—"],
        ["Apellidos y Nombres:", f"{participante.apellidos}, {participante.nombres}."],
        ["CIP / DNI:", f"CIP N° {participante.cip} / DNI N° {participante.dni or '—'}"],
        ["Días sin regularizar:", str(participante.dias_pendientes_max or "—")],
    ]
    tabla_identidad = Table(
        [[Paragraph(t, est["label"]), Paragraph(v, est["valor"])] for t, v in identidad],
        colWidths=[4.5 * cm, 12.5 * cm],
    )
    tabla_identidad.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    elementos += [
        Paragraph("1. IDENTIFICACIÓN DEL COMPROMETIDO", est["seccion"]),
        tabla_identidad,
        Paragraph("2. MOTIVO DEL COMPROMISO", est["seccion"]),
        Paragraph(
            (participante.motivo_novedad or "").strip()
            or "Equipamiento pendiente de devolución.",
            est["parrafo"],
        ),
    ]

    equipos = participante.equipos or []
    if equipos:
        encabezados = ["CLASE DE EQUIPO", "MARCA / MODELO", "N° SERIE / CÓDIGO", "FECHA ASIG.", "DÍAS"]
        filas = [[Paragraph(h, est["th"]) for h in encabezados]]
        for e in equipos:
            modelo = " / ".join(x for x in [e.get("marca"), e.get("modelo")] if x)
            filas.append([
                Paragraph((e.get("tipo") or "—").upper(), est["celda"]),
                Paragraph(modelo or "—", est["celda"]),
                Paragraph(e.get("numero_serie") or "—", est["celda_centro"]),
                Paragraph(e.get("fecha_afectacion") or "—", est["celda_centro"]),
                Paragraph(str(e.get("dias_pendientes", 0)), est["celda_centro"]),
            ])
        tabla_equipos = Table(
            filas,
            colWidths=[4.2 * cm, 4.6 * cm, 4.2 * cm, 2.2 * cm, 1.6 * cm],
            repeatRows=1,
        )
        estilo_eq = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.black),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#333333")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]
        for idx in range(1, len(filas)):
            if idx % 2 == 0:
                estilo_eq.append(
                    ("BACKGROUND", (0, idx), (-1, idx), colors.HexColor("#F2F2F2"))
                )
        tabla_equipos.setStyle(TableStyle(estilo_eq))
        elementos += [Paragraph("3. EQUIPAMIENTO A REGULARIZAR", est["seccion"]), tabla_equipos]

    elementos += [
        Spacer(1, 14),
        Paragraph(
            "Declaro que me comprometo a regularizar los elementos descritos en el plazo "
            "otorgado, y que soy responsable de su integridad mientras permanezcan bajo "
            "mi custodia.",
            est["nota"],
        ),
        Spacer(1, 10),
        _tabla_firmas_en_linea([participante], est),
    ]
    return elementos