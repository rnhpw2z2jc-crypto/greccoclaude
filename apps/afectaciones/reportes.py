"""
Generación de reportes Excel y PDF de SIGARM (Sección GRECCO - SAM DIROPESP).

Este módulo NO contiene lógica de negocio: solo formatea en Excel/PDF los
datos ya calculados por `ReporteAfectacionService`.
"""

from __future__ import annotations

import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter as PAGESIZE_LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.afectaciones.services import FichaCargoPersonal

# --- Identidad institucional ---
INSTITUCION = "POLICÍA NACIONAL DEL PERÚ"
DIRECCION = "DIRECCIÓN NACIONAL DE OPERACIONES ESPECIALES (DIROES)"
UNIDAD = "SAM DIROPESP - SECCION OPERADORES ESPECIALES"
SISTEMA = "SIGARM - Sistema de Gestión de Armamento y Equipamiento Táctico"

# --- Paleta institucional (verde/oscuro, tono táctico) ---
COLOR_ENCABEZADO = "1B3A2B"
COLOR_SUBENCABEZADO = "2E5940"
COLOR_TABLA_HEADER = "3D6B4F"
COLOR_TEXTO_CLARO = "FFFFFF"
COLOR_FILA_ALTERNA = "EAF0EC"

FUENTE_TITULO = Font(name="Calibri", size=14, bold=True, color=COLOR_TEXTO_CLARO)
FUENTE_SUBTITULO = Font(name="Calibri", size=11, bold=True, color=COLOR_TEXTO_CLARO)
FUENTE_ENCABEZADO_TABLA = Font(name="Calibri", size=10, bold=True, color=COLOR_TEXTO_CLARO)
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
def generar_excel_ficha_cargo(ficha: FichaCargoPersonal) -> io.BytesIO:
    """Genera un Excel (.xlsx) con la ficha de cargo unificada de UN efectivo."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Ficha de Cargo"

    ultima_columna = len(COLUMNAS_TABLA)
    _dibujar_membrete(ws, ultima_columna, subtitulo="FICHA DE CARGO DE ARMAMENTO Y EQUIPAMIENTO")
    fila_actual = _dibujar_datos_personal(ws, ficha, fila_inicio=6, ultima_columna=ultima_columna)
    fila_actual = _dibujar_tabla_items(ws, ficha.items, fila_inicio=fila_actual + 2)
    _dibujar_pie_firma(ws, fila_inicio=fila_actual + 3, ultima_columna=ultima_columna)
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
        _dibujar_pie_firma(ws, fila_inicio=fila_actual + 3, ultima_columna=ultima_columna)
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
    ws.title = "Reporte General GRECCO"

    columnas = [
        ("CIP", 12), ("Apellidos y Nombres", 32), ("Grado", 18),
        ("Tipo de Equipamiento", 24), ("Modelo", 18), ("N° de Serie", 16),
        ("Cantidad", 10), ("Fecha de Afectación", 20),
    ]
    ultima_columna = len(columnas)

    _dibujar_membrete(ws, ultima_columna, subtitulo="REPORTE GENERAL DE DOTACIÓN - BATALLÓN GRECCO")

    fila = 6
    ws.cell(row=fila, column=1, value="Total de efectivos con equipamiento afectado:").font = FUENTE_ETIQUETA
    ws.cell(row=fila, column=3, value=sum(1 for f in fichas if f.total_items > 0)).font = FUENTE_NORMAL
    fila += 2

    fila_encabezado = fila
    for col_idx, (titulo, ancho) in enumerate(columnas, start=1):
        celda = ws.cell(row=fila_encabezado, column=col_idx, value=titulo)
        celda.font = FUENTE_ENCABEZADO_TABLA
        celda.fill = PatternFill("solid", fgColor=COLOR_TABLA_HEADER)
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
def generar_pdf_ficha_cargo(ficha: FichaCargoPersonal) -> io.BytesIO:
    """Genera un PDF con la ficha de cargo unificada de UN efectivo."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    elementos = _construir_encabezado_pdf("FICHA DE CARGO DE ARMAMENTO Y EQUIPAMIENTO")
    elementos += _construir_bloque_persona_pdf(ficha)
    doc.build(elementos)
    buffer.seek(0)
    return buffer


# ======================================================================
# PDF — Reporte de VARIOS efectivos (una sección por efectivo, con salto de página)
# ======================================================================
def generar_pdf_reporte_multiple(
    fichas: list[FichaCargoPersonal],
    titulo: str = "REPORTE DE DOTACIÓN - EFECTIVOS SELECCIONADOS",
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
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    elementos: list = []
    for indice, ficha in enumerate(fichas):
        elementos += _construir_encabezado_pdf(titulo)
        elementos += _construir_bloque_persona_pdf(ficha)
        if indice < len(fichas) - 1:
            elementos.append(PageBreak())

    doc.build(elementos)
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

    fecha_generacion = timezone.now().strftime("%d/%m/%Y %H:%M")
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
    for col_idx, (titulo, _ancho) in enumerate(COLUMNAS_TABLA, start=1):
        celda = ws.cell(row=fila, column=col_idx, value=titulo)
        celda.font = FUENTE_ENCABEZADO_TABLA
        celda.fill = PatternFill("solid", fgColor=COLOR_TABLA_HEADER)
        celda.alignment = Alignment(horizontal="center", vertical="center")
        celda.border = BORDE_FINO
    fila += 1

    fila_datos_inicio = fila
    if not items:
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=len(COLUMNAS_TABLA))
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

    _aplicar_zebra(ws, fila_datos_inicio, fila - 1, len(COLUMNAS_TABLA))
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


def _dibujar_pie_firma(ws: Worksheet, fila_inicio: int, ultima_columna: int) -> None:
    fila = fila_inicio + 2
    columna_izq = 1
    columna_der = max(ultima_columna - 2, 4)

    ws.cell(row=fila, column=columna_izq, value="_______________________________")
    ws.cell(row=fila, column=columna_der, value="_______________________________")
    fila += 1
    ws.cell(row=fila, column=columna_izq, value="Firma del Efectivo Policial").font = FUENTE_NORMAL
    ws.cell(row=fila, column=columna_der, value="V°B° Responsable SAM DIROPESP").font = FUENTE_NORMAL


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
def _construir_encabezado_pdf(subtitulo: str) -> list:
    """Construye los elementos del membrete institucional para el PDF."""
    estilos = getSampleStyleSheet()

    estilo_institucion = ParagraphStyle(
        "Institucion", parent=estilos["Normal"], fontSize=14, leading=18,
        alignment=TA_CENTER, textColor=colors.white, fontName="Helvetica-Bold",
    )
    estilo_direccion = ParagraphStyle(
        "Direccion", parent=estilos["Normal"], fontSize=10, leading=14,
        alignment=TA_CENTER, textColor=colors.white, fontName="Helvetica-Bold",
    )
    estilo_subtitulo = ParagraphStyle(
        "Subtitulo", parent=estilos["Normal"], fontSize=12, leading=16,
        alignment=TA_CENTER, fontName="Helvetica-Bold", spaceAfter=4,
    )
    estilo_pie = ParagraphStyle(
        "Pie", parent=estilos["Normal"], fontSize=7, leading=9,
        alignment=TA_CENTER, textColor=colors.HexColor("#666666"), fontName="Helvetica-Oblique",
    )

    tabla_membrete = Table(
        [
            [Paragraph(INSTITUCION, estilo_institucion)],
            [Paragraph(DIRECCION, estilo_direccion)],
            [Paragraph(UNIDAD, estilo_direccion)],
        ],
        colWidths=[18 * cm],
    )
    tabla_membrete.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), colors.HexColor(f"#{COLOR_ENCABEZADO}")),
        ("BACKGROUND", (0, 1), (0, 2), colors.HexColor(f"#{COLOR_SUBENCABEZADO}")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))

    fecha_generacion = timezone.now().strftime("%d/%m/%Y %H:%M")
    return [
        tabla_membrete,
        Spacer(1, 10),
        Paragraph(subtitulo, estilo_subtitulo),
        Paragraph(f"{SISTEMA} — Generado el {fecha_generacion}", estilo_pie),
        Spacer(1, 14),
    ]


def _construir_bloque_persona_pdf(ficha: FichaCargoPersonal) -> list:
    """Construye los datos del efectivo + su tabla de equipamiento, para el PDF."""
    estilos = getSampleStyleSheet()
    estilo_normal = estilos["Normal"]

    datos_personales = [
        ["CIP:", ficha.cip, "DNI:", ficha.dni],
        ["Apellidos y Nombres:", f"{ficha.apellidos}, {ficha.nombres}", "Grado:", ficha.grado],
        ["Categoría:", ficha.categoria, "Estado:", ficha.estado],
        ["Total de ítems a cargo:", str(ficha.total_items), "", ""],
    ]
    tabla_datos = Table(datos_personales, colWidths=[4 * cm, 6 * cm, 3 * cm, 5 * cm])
    tabla_datos.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    encabezado_tabla = ["Tipo", "Modelo", "N° Serie", "Cant.", "Fecha Afect.", "Autorizado"]
    filas_items = [encabezado_tabla]

    if not ficha.items:
        filas_items.append(["Sin equipamiento afectado actualmente.", "", "", "", "", ""])
    else:
        for item in ficha.items:
            filas_items.append([
                item.tipo_equipamiento,
                item.modelo,
                item.numero_serie or "— (lote) —",
                str(item.cantidad),
                item.fecha_afectacion.strftime("%d/%m/%Y"),
                item.autorizado_por or "—",
            ])

    tabla_items = Table(
        filas_items,
        colWidths=[3.5 * cm, 3 * cm, 3 * cm, 1.5 * cm, 3 * cm, 3 * cm],
        repeatRows=1,
    )
    estilo_tabla = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(f"#{COLOR_TABLA_HEADER}")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("ALIGN", (3, 0), (3, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    for fila_idx in range(1, len(filas_items)):
        if fila_idx % 2 == 0:
            estilo_tabla.append(
                ("BACKGROUND", (0, fila_idx), (-1, fila_idx), colors.HexColor(f"#{COLOR_FILA_ALTERNA}"))
            )
    tabla_items.setStyle(TableStyle(estilo_tabla))

    firma_izq = Paragraph("_______________________________<br/>Firma del Efectivo Policial", estilo_normal)
    firma_der = Paragraph("_______________________________<br/>V°B° Responsable SAM DIROPESP", estilo_normal)
    tabla_firmas = Table([[firma_izq, firma_der]], colWidths=[9 * cm, 9 * cm])

    return [
        tabla_datos,
        Spacer(1, 10),
        tabla_items,
        Spacer(1, 30),
        tabla_firmas,
        Spacer(1, 20),
    ]