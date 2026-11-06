"""
Generación de reportes PDF y Excel del módulo OPERACIONES (SIGARM).

No contiene lógica de negocio: solo formatea datos de los modelos:
- Relación de Servicio Diario (PDF + Excel).
- Acta de Inicio de Comisión (PDF firmable).
- Acta de Cierre de Comisión (PDF firmable).
- Historial de equipo (PDF).

Sigue la identidad institucional de `apps.afectaciones.reportes`.
"""

from __future__ import annotations

import io
from datetime import datetime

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
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.operaciones.models import (
    ComisionServicio,
    MovimientoEquipo,
    ServicioDiario,
)
from apps.personal.models import Personal

_MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

INSTITUCION = "POLICÍA NACIONAL DEL PERÚ"
DIRECCION = "DIRECCIÓN NACIONAL DE OPERACIONES ESPECIALES"
UNIDAD = "SAM DIROPESP"
SISTEMA = "SIGARM - Sistema de Gestión de Armamento y Equipamiento Táctico"


def _fecha_en_palabras(dt) -> str:
    if dt is None:
        dt = timezone.now()
    return f"{dt.day} de {_MESES_ES[dt.month - 1]} del año {dt.year}"


def _fecha_hora(dt) -> str:
    if dt is None:
        return "—"
    return timezone.localtime(dt).strftime("%d/%m/%Y %H:%M")


def _fecha_corta(dt) -> str:
    if dt is None:
        return "—"
    if isinstance(dt, datetime):
        return dt.strftime("%d/%m/%Y")
    return dt.strftime("%d/%m/%Y")


# ----------------------------------------------------------------------
# Paleta institucional PDF (headers con fondo negro, texto blanco)
# ----------------------------------------------------------------------
def _construir_encabezado_pdf(subtitulo: str) -> list:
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

    return [
        texto_institucional,
        Spacer(1, 6),
        Paragraph(subtitulo, estilo_subtitulo),
        Spacer(1, 8),
    ]


def _estilos_documento():
    estilos = getSampleStyleSheet()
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
    return {
        "seccion": estilo_seccion, "label": estilo_label, "valor": estilo_valor,
        "parrafo": estilo_parrafo, "nota": estilo_nota, "encabezado": estilo_encabezado,
        "celda": estilo_celda, "celda_centro": estilo_celda_centro,
        "firma_titulo": estilo_firma_titulo, "firma_cip": estilo_firma_cip,
        "firma_nombre": estilo_firma_nombre, "firma_grado": estilo_firma_grado,
    }


def _tabla_firma(st, cip, nombre, grado, cargo) -> Table:
    from reportlab.platypus import Spacer as _Sp

    filas = [
        [_Sp(1, 40)],
        [Paragraph(f"CIP: {cip}", st["firma_cip"])],
        [Paragraph(nombre, st["firma_nombre"])],
        [Paragraph(f"{grado} PNP", st["firma_grado"])],
        [Paragraph(cargo.upper(), st["firma_titulo"])],
    ]
    tabla = Table(filas, colWidths=[8.5 * cm])
    tabla.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEABOVE", (0, 1), (0, 1), 1.2, colors.black),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return tabla


def _persona_firma(persona: Personal | None):
    if persona is None:
        return "", "", ""
    return persona.cip, f"{persona.nombres} {persona.apellidos.upper()}", str(persona.grado)


def _pie_pagina(canvas, doc) -> None:
    fecha_generacion = timezone.localtime().strftime("%d/%m/%Y %H:%M")
    canvas.saveState()
    canvas.setFont("Helvetica-Oblique", 7)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawRightString(
        doc.pagesize[0] - 1.5 * cm, 0.7 * cm,
        f"{SISTEMA} — Generado el {fecha_generacion}",
    )
    canvas.restoreState()


# ======================================================================
# PDF — Relación de Servicio Diario
# ======================================================================
def generar_pdf_servicio_diario(servicio: ServicioDiario, firmante: Personal | None = None) -> io.BytesIO:
    st = _estilos_documento()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
    )

    elementos = _construir_encabezado_pdf("RELACIÓN DE SERVICIO DIARIO")

    # ── Datos del servicio ───────────────────────────────────────────
    datos = [
        ["Fecha de Servicio:", _fecha_corta(servicio.fecha)],
        ["Grupo Operativo:", f"{servicio.grupo.nombre} — Turno: {servicio.get_turno_display()}"],
        ["Tipo de Servicio:", servicio.tipo_servicio.nombre],
        ["Abierto por:", f"{servicio.abierto_por.cip} - {servicio.abierto_por.apellidos}, {servicio.abierto_por.nombres}"],
        ["Autorizado por:", f"{servicio.autorizado_por.cip} - {servicio.autorizado_por.apellidos}, {servicio.autorizado_por.nombres}"],
        ["Estado:", servicio.get_estado_display()],
    ]
    if servicio.cerrado_por:
        datos.append(
            ["Cerrado por:", f"{servicio.cerrado_por.cip} - {servicio.cerrado_por.apellidos}, {servicio.cerrado_por.nombres}"]
        )
    filas_datos = [
        [Paragraph(t, st["label"]), Paragraph(v, st["valor"])] for t, v in datos
    ]
    tabla_datos = Table(filas_datos, colWidths=[4.5 * cm, 12.5 * cm])
    tabla_datos.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    # ── Tabla de movimientos ─────────────────────────────────────────
    encabezados = ["N°", "PORTADOR (CIP)", "CLASE DE EQUIPO", "MARCA / MODELO", "N° SERIE", "HORA SALIDA", "HORA RETORNO", "ESTADO"]
    anchos = [0.8 * cm, 3.4 * cm, 3.0 * cm, 3.4 * cm, 2.3 * cm, 2.2 * cm, 2.2 * cm, 2.4 * cm]
    filas = [[Paragraph(h, st["encabezado"]) for h in encabezados]]

    def _celda(v, centro=False):
        return Paragraph(str(v), st["celda_centro"] if centro else st["celda"])

    movs = servicio.movimientos.select_related("personal", "equipamiento", "equipamiento__tipo").all()
    if not movs:
        filas.append([_celda("No hay equipos registrados en este servicio.")] + [_celda("") for _ in range(7)])
    else:
        for i, m in enumerate(movs, start=1):
            filas.append([
                _celda(i, centro=True),
                _celda(f"{m.personal.apellidos}, {m.personal.nombres} ({m.personal.cip})"),
                _celda(m.equipamiento.tipo.nombre.upper()),
                _celda(f"{m.equipamiento.marca or '—'} / {m.equipamiento.modelo}"),
                _celda(m.equipamiento.numero_serie or "—", centro=True),
                _celda(_fecha_hora(m.hora_salida), centro=True),
                _celda(_fecha_hora(m.hora_retorno_real or m.hora_retorno_prevista), centro=True),
                _celda(m.get_estado_salida_display(), centro=True),
            ])

    tabla_items = Table(filas, colWidths=anchos, repeatRows=1)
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
    for fila_idx in range(1, len(filas)):
        if fila_idx % 2 == 0:
            estilo_tabla.append(("BACKGROUND", (0, fila_idx), (-1, fila_idx), colors.HexColor("#F2F2F2")))
    tabla_items.setStyle(TableStyle(estilo_tabla))

    elementos.append(Paragraph("1. DATOS DEL SERVICIO", st["seccion"]))
    elementos.append(tabla_datos)
    elementos.append(Paragraph("2. EQUIPAMIENTO EN SERVICIO", st["seccion"]))
    elementos.append(tabla_items)

    if servicio.observaciones:
        elementos.append(Paragraph("3. OBSERVACIONES", st["seccion"]))
        elementos.append(Paragraph(servicio.observaciones, st["parrafo"]))

    # ── Firmas ───────────────────────────────────────────────────────
    cip1, nom1, grad1 = _persona_firma(servicio.abierto_por)
    cip2, nom2, grad2 = _persona_firma(servicio.cerrado_por or firmante or servicio.autorizado_por)

    firma_izq = _tabla_firma(st, cip1, nom1, grad1, "ABRIÓ EL SERVICIO")
    firma_der = _tabla_firma(st, cip2, nom2, grad2, "ENCARGADO SAM DIROPESP")

    elementos.append(Spacer(1, 14))
    tabla_firmas = Table([[firma_izq, firma_der]], colWidths=[9 * cm, 9 * cm])
    tabla_firmas.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    elementos.append(tabla_firmas)
    elementos.append(Spacer(1, 10))

    doc.build(elementos, onFirstPage=_pie_pagina, onLaterPages=_pie_pagina)
    buffer.seek(0)
    return buffer


# ======================================================================
# PDF — Acta de inicio de Comisión
# ======================================================================
def generar_pdf_comision_inicio(comision: ComisionServicio, firmante: Personal | None = None) -> io.BytesIO:
    st = _estilos_documento()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
    )

    elementos = _construir_encabezado_pdf("ACTA DE INICIO DE COMISIÓN DE SERVICIO")

    datos = [
        ["Código de Comisión:", comision.codigo],
        ["Destino:", f"{comision.destino} — {comision.departamento} {comision.provincia}".rstrip()],
        ["Período:", f"{_fecha_corta(comision.fecha_inicio)} al {_fecha_corta(comision.fecha_fin_prevista)}"],
        ["Motivo:", comision.motivo],
        ["Responsable:", f"{comision.responsable.cip} - {comision.responsable.apellidos}, {comision.responsable.nombres}"],
        ["Autorizado por:", f"{comision.autorizado_por.cip} - {comision.autorizado_por.apellidos}, {comision.autorizado_por.nombres}"],
    ]
    if comision.documento_autorizacion:
        datos.append(["Documento:", comision.documento_autorizacion])

    filas_datos = [
        [Paragraph(t, st["label"]), Paragraph(v, st["valor"])] for t, v in datos
    ]
    tabla_datos = Table(filas_datos, colWidths=[4.5 * cm, 12.5 * cm])
    tabla_datos.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    encabezados = ["N°", "PORTADOR (CIP)", "CLASE DE EQUIPO", "MARCA / MODELO", "N° SERIE", "HORA SALIDA"]
    anchos = [0.8 * cm, 3.6 * cm, 3.2 * cm, 3.6 * cm, 2.6 * cm, 2.9 * cm]
    filas = [[Paragraph(h, st["encabezado"]) for h in encabezados]]

    def _celda(v, centro=False):
        return Paragraph(str(v), st["celda_centro"] if centro else st["celda"])

    movs = comision.movimientos.select_related("personal", "equipamiento", "equipamiento__tipo").all()
    if not movs:
        filas.append([_celda("No hay equipos registrados.")] + [_celda("") for _ in range(5)])
    else:
        for i, m in enumerate(movs, start=1):
            filas.append([
                _celda(i, centro=True),
                _celda(f"{m.personal.apellidos}, {m.personal.nombres} ({m.personal.cip})"),
                _celda(m.equipamiento.tipo.nombre.upper()),
                _celda(f"{m.equipamiento.marca or '—'} / {m.equipamiento.modelo}"),
                _celda(m.equipamiento.numero_serie or "—", centro=True),
                _celda(_fecha_hora(m.hora_salida), centro=True),
            ])

    tabla_items = Table(filas, colWidths=anchos, repeatRows=1)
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
    for fila_idx in range(1, len(filas)):
        if fila_idx % 2 == 0:
            estilo_tabla.append(("BACKGROUND", (0, fila_idx), (-1, fila_idx), colors.HexColor("#F2F2F2")))
    tabla_items.setStyle(TableStyle(estilo_tabla))

    preambulo = (
        "En la sede de la Base DIROESP, siendo las "
        f"{_fecha_en_palabras(comision.fecha_inicio)}, se deja constancia del inicio de la "
        "comisión de servicio detallada y del equipamiento asignado a cada efectivo "
        "participante, el cual permanece bajo su cargo y responsabilidad operativa:"
    )

    elementos.append(Paragraph(preambulo, st["parrafo"]))
    elementos.append(Paragraph("1. DATOS DE LA COMISIÓN", st["seccion"]))
    elementos.append(tabla_datos)
    elementos.append(Paragraph("2. EQUIPAMIENTO ASIGNADO", st["seccion"]))
    elementos.append(tabla_items)

    cip1, nom1, grad1 = _persona_firma(comision.responsable)
    cip2, nom2, grad2 = _persona_firma(firmante or comision.autorizado_por)

    elementos.append(Spacer(1, 14))
    firma_izq = _tabla_firma(st, cip1, nom1, grad1, "RESPONSABLE DE COMISIÓN")
    firma_der = _tabla_firma(st, cip2, nom2, grad2, "ENCARGADO SAM DIROPESP")
    tabla_firmas = Table([[firma_izq, firma_der]], colWidths=[9 * cm, 9 * cm])
    tabla_firmas.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    elementos.append(tabla_firmas)
    elementos.append(Spacer(1, 10))

    doc.build(elementos, onFirstPage=_pie_pagina, onLaterPages=_pie_pagina)
    buffer.seek(0)
    return buffer


# ======================================================================
# PDF — Seguimiento de Comisión (reporte semanal de avance)
# ======================================================================
def generar_pdf_comision_seguimiento(comision: ComisionServicio) -> io.BytesIO:
    st = _estilos_documento()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
    )

    elementos = _construir_encabezado_pdf("REPORTE DE SEGUIMIENTO DE COMISIÓN")

    datos = [
        ["Código de Comisión:", comision.codigo],
        ["Destino:", f"{comision.destino} — {comision.departamento} {comision.provincia}".rstrip()],
        ["Período:", f"{_fecha_corta(comision.fecha_inicio)} al {_fecha_corta(comision.fecha_fin_prevista)}"],
        ["Estado:", comision.get_estado_display()],
        ["Responsable:", f"{comision.responsable.cip} - {comision.responsable.apellidos}, {comision.responsable.nombres}"],
    ]
    filas_datos = [
        [Paragraph(t, st["label"]), Paragraph(v, st["valor"])] for t, v in datos
    ]
    tabla_datos = Table(filas_datos, colWidths=[4.5 * cm, 12.5 * cm])
    tabla_datos.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    encabezados = ["N°", "PORTADOR (CIP)", "CLASE DE EQUIPO", "N° SERIE", "ESTADO ACTUAL", "OBSERVACIONES"]
    anchos = [0.8 * cm, 4.0 * cm, 3.2 * cm, 2.6 * cm, 2.8 * cm, 4.3 * cm]
    filas = [[Paragraph(h, st["encabezado"]) for h in encabezados]]

    def _celda(v, centro=False):
        return Paragraph(str(v), st["celda_centro"] if centro else st["celda"])

    movs = comision.movimientos.select_related("personal", "equipamiento", "equipamiento__tipo").all()
    if not movs:
        filas.append([_celda("Sin movimientos registrados.")] + [_celda("") for _ in range(5)])
    else:
        for i, m in enumerate(movs, start=1):
            filas.append([
                _celda(i, centro=True),
                _celda(f"{m.personal.apellidos}, {m.personal.nombres} ({m.personal.cip})"),
                _celda(m.equipamiento.tipo.nombre.upper()),
                _celda(m.equipamiento.numero_serie or "—", centro=True),
                _celda(m.get_estado_salida_display(), centro=True),
                _celda(m.observaciones_retorno or "—"),
            ])

    tabla_items = Table(filas, colWidths=anchos, repeatRows=1)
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
    for fila_idx in range(1, len(filas)):
        if fila_idx % 2 == 0:
            estilo_tabla.append(("BACKGROUND", (0, fila_idx), (-1, fila_idx), colors.HexColor("#F2F2F2")))
    tabla_items.setStyle(TableStyle(estilo_tabla))

    elementos.append(Paragraph("1. DATOS DE LA COMISIÓN", st["seccion"]))
    elementos.append(tabla_datos)
    elementos.append(Paragraph("2. SITUACIÓN DEL EQUIPAMIENTO", st["seccion"]))
    elementos.append(tabla_items)

    elementos.append(Paragraph("3. OBSERVACIONES", st["seccion"]))
    elementos.append(Paragraph(comision.observaciones or "Sin observaciones.", st["parrafo"]))

    doc.build(elementos, onFirstPage=_pie_pagina, onLaterPages=_pie_pagina)
    buffer.seek(0)
    return buffer


# ======================================================================
# PDF — Acta de cierre de Comisión
# ======================================================================
def generar_pdf_comision_cierre(comision: ComisionServicio, firmante: Personal | None = None) -> io.BytesIO:
    st = _estilos_documento()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=PAGESIZE_LETTER,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
    )

    elementos = _construir_encabezado_pdf("ACTA DE CIERRE DE COMISIÓN DE SERVICIO")

    datos = [
        ["Código de Comisión:", comision.codigo],
        ["Destino:", f"{comision.destino} — {comision.departamento} {comision.provincia}".rstrip()],
        ["Inicio:", _fecha_corta(comision.fecha_inicio_real or comision.fecha_inicio)],
        ["Cierre:", _fecha_corta(comision.fecha_fin_real or comision.fecha_cierre)],
        ["Responsable:", f"{comision.responsable.cip} - {comision.responsable.apellidos}, {comision.responsable.nombres}"],
    ]

    filas_datos = [
        [Paragraph(t, st["label"]), Paragraph(v, st["valor"])] for t, v in datos
    ]
    tabla_datos = Table(filas_datos, colWidths=[4.5 * cm, 12.5 * cm])
    tabla_datos.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    encabezados = ["N°", "PORTADOR (CIP)", "CLASE DE EQUIPO", "N° SERIE", "ESTADO", "ESTADO DEL BIEN", "OBSERVACIONES"]
    anchos = [0.8 * cm, 3.6 * cm, 2.8 * cm, 2.2 * cm, 2.2 * cm, 2.4 * cm, 2.9 * cm]
    filas = [[Paragraph(h, st["encabezado"]) for h in encabezados]]

    def _celda(v, centro=False):
        return Paragraph(str(v), st["celda_centro"] if centro else st["celda"])

    movs = comision.movimientos.select_related("personal", "equipamiento", "equipamiento__tipo").all()
    if not movs:
        filas.append([_celda("Sin movimientos registrados.")] + [_celda("") for _ in range(6)])
    else:
        for i, m in enumerate(movs, start=1):
            filas.append([
                _celda(i, centro=True),
                _celda(f"{m.personal.apellidos}, {m.personal.nombres} ({m.personal.cip})"),
                _celda(m.equipamiento.tipo.nombre.upper()),
                _celda(m.equipamiento.numero_serie or "—", centro=True),
                _celda(m.get_estado_salida_display(), centro=True),
                _celda(m.get_estado_bien_display() or "—", centro=True),
                _celda(m.observaciones_retorno or "—"),
            ])

    tabla_items = Table(filas, colWidths=anchos, repeatRows=1)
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
    for fila_idx in range(1, len(filas)):
        if fila_idx % 2 == 0:
            estilo_tabla.append(("BACKGROUND", (0, fila_idx), (-1, fila_idx), colors.HexColor("#F2F2F2")))
    tabla_items.setStyle(TableStyle(estilo_tabla))

    preambulo = (
        f"En la sede de la Base DIROESP, siendo las {_fecha_en_palabras(comision.fecha_cierre)}, "
        "se deja constancia del cierre de la comisión y de la verificación física "
        "del estado de cada equipo asignado:"
    )

    elementos.append(Paragraph(preambulo, st["parrafo"]))
    elementos.append(Paragraph("1. DATOS DE LA COMISIÓN", st["seccion"]))
    elementos.append(tabla_datos)
    elementos.append(Paragraph("2. RESULTADO DE EQUIPAMIENTO", st["seccion"]))
    elementos.append(tabla_items)

    cip1, nom1, grad1 = _persona_firma(comision.responsable)
    cip2, nom2, grad2 = _persona_firma(firmante or comision.autorizado_por)

    elementos.append(Spacer(1, 14))
    firma_izq = _tabla_firma(st, cip1, nom1, grad1, "RESPONSABLE DE COMISIÓN")
    firma_der = _tabla_firma(st, cip2, nom2, grad2, "ENCARGADO SAM DIROPESP")
    tabla_firmas = Table([[firma_izq, firma_der]], colWidths=[9 * cm, 9 * cm])
    tabla_firmas.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    elementos.append(tabla_firmas)
    elementos.append(Spacer(1, 10))

    doc.build(elementos, onFirstPage=_pie_pagina, onLaterPages=_pie_pagina)
    buffer.seek(0)
    return buffer


# ======================================================================
# EXCEL — Relación de Servicio Diario
# ======================================================================
def generar_excel_servicio_diario(servicio: ServicioDiario) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Servicio Diario"

    movs = list(
        servicio.movimientos.select_related(
            "personal", "equipamiento", "equipamiento__tipo"
        ).all()
    )

    # Matriz: filas = portadores, columnas = clase de equipo (tipo.nombre).
    # La celda se llena con el N° de serie, o el lote para ítems sin serie.
    clases = sorted({m.equipamiento.tipo.nombre for m in movs})
    portadores: list[Personal] = []
    indice_por_pk: dict[int, int] = {}
    celdas: list[dict[str, list[str]]] = []
    for m in movs:
        p = m.personal
        j = indice_por_pk.get(p.pk)
        if j is None:
            j = len(portadores)
            indice_por_pk[p.pk] = j
            portadores.append(p)
            celdas.append({})
        clase = m.equipamiento.tipo.nombre
        token = m.equipamiento.numero_serie or m.equipamiento.lote_codigo or "——"
        celdas[j].setdefault(clase, []).append(str(token))

    n_cols = max(9, 2 + len(clases) + 1)
    _dibujar_membrete(ws, n_cols, "RELACIÓN DE SERVICIO DIARIO")

    fila = 5
    datos_fijos = [
        ("Fecha de Servicio:", _fecha_corta(servicio.fecha)),
        ("Grupo Operativo:", f"{servicio.grupo.nombre} — Turno: {servicio.get_turno_display()}"),
        ("Tipo de Servicio:", servicio.tipo_servicio.nombre),
        ("Abierto por:", f"{servicio.abierto_por.cip} - {servicio.abierto_por.apellidos}, {servicio.abierto_por.nombres}"),
        ("Autorizado por:", f"{servicio.autorizado_por.cip} - {servicio.autorizado_por.apellidos}, {servicio.autorizado_por.nombres}"),
        ("Estado:", servicio.get_estado_display()),
    ]
    for lab, val in datos_fijos:
        ws.cell(row=fila, column=1, value=lab).font = FUENTE_ETIQUETA
        ws.cell(row=fila, column=2, value=val).font = FUENTE_NORMAL
        fila += 1

    fila += 1
    ws.cell(row=fila, column=1, value="EQUIPAMIENTO EN SERVICIO (POR CLASE DE EQUIPO)").font = FUENTE_TITULO
    fila += 1

    encabezados = ["PORTADOR", "CIP"] + clases + ["TOTAL"]
    for col_idx, h in enumerate(encabezados, start=1):
        celda = ws.cell(row=fila, column=col_idx, value=h)
        celda.font = FUENTE_ENCABEZADO_TABLA
        celda.border = BORDE_FINO
        celda.fill = PatternFill("solid", fgColor="FFFFFF")
    fila += 1

    for j, p in enumerate(portadores):
        valores = [f"{p.apellidos}, {p.nombres}", p.cip]
        total = 0
        for clase in clases:
            tokens = celdas[j].get(clase, [])
            total += len(tokens)
            valores.append("; ".join(tokens))
        valores.append(total)
        for col_idx, valor in enumerate(valores, start=1):
            celda = ws.cell(row=fila, column=col_idx, value=valor)
            celda.font = FUENTE_NORMAL
            celda.border = BORDE_FINO
            celda.alignment = Alignment(wrap_text=True, vertical="top")
        fila += 1

    if not portadores:
        ws.cell(row=fila, column=1, value="Sin movimientos registrados.").font = FUENTE_NORMAL
        fila += 1

    fila += 1
    ws.cell(row=fila, column=1, value="DETALLE DE ENTREGA POR PORTADOR").font = FUENTE_TITULO
    fila += 1

    encabezados_detalle = ["N°", "PORTADOR", "CIP", "CLASE DE EQUIPO", "MARCA / MODELO", "N° SERIE / LOTE", "HORA SALIDA", "HORA RETORNO", "ESTADO"]
    for col_idx, h in enumerate(encabezados_detalle, start=1):
        celda = ws.cell(row=fila, column=col_idx, value=h)
        celda.font = FUENTE_ENCABEZADO_TABLA
        celda.border = BORDE_FINO
        celda.fill = PatternFill("solid", fgColor="FFFFFF")
    fila += 1

    for i, m in enumerate(movs, start=1):
        valores = [
            i,
            f"{m.personal.apellidos}, {m.personal.nombres}",
            m.personal.cip,
            m.equipamiento.tipo.nombre.upper(),
            f"{m.equipamiento.marca or '—'} / {m.equipamiento.modelo}",
            m.equipamiento.numero_serie or m.equipamiento.lote_codigo or "—",
            _fecha_hora(m.hora_salida),
            _fecha_hora(m.hora_retorno_real or m.hora_retorno_prevista),
            m.get_estado_salida_display(),
        ]
        for col_idx, valor in enumerate(valores, start=1):
            ws.cell(row=fila, column=col_idx, value=valor).font = FUENTE_NORMAL
            ws.cell(row=fila, column=col_idx).border = BORDE_FINO
        fila += 1

    _ajustar_anchos(ws)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


# ======================================================================
# Helpers EXCEL (paleta blanco/negro institucional)
# ======================================================================
FUENTE_TITULO = Font(name="Calibri", size=14, bold=True, color="000000")
FUENTE_SUBTITULO = Font(name="Calibri", size=11, bold=True, color="000000")
FUENTE_ENCABEZADO_TABLA = Font(name="Calibri", size=10, bold=True, color="000000")
FUENTE_NORMAL = Font(name="Calibri", size=10)
FUENTE_ETIQUETA = Font(name="Calibri", size=10, bold=True)

BORDE_FINO = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)


def _dibujar_membrete(ws: Worksheet, n_cols: int, subtitulo: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_cols)
    c = ws.cell(row=1, column=1, value=INSTITUCION)
    c.font = FUENTE_TITULO
    c.alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n_cols)
    c = ws.cell(row=2, column=1, value=DIRECCION)
    c.font = FUENTE_ETIQUETA
    c.alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=n_cols)
    c = ws.cell(row=3, column=1, value=UNIDAD)
    c.font = FUENTE_ETIQUETA
    c.alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=4, start_column=1, end_row=4, end_column=n_cols)
    c = ws.cell(row=4, column=1, value=subtitulo)
    c.font = FUENTE_SUBTITULO
    c.alignment = Alignment(horizontal="center")


def _ajustar_anchos(ws: Worksheet) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        longitud_max = max(
            (len(str(c.value)) for c in col_cells if c.value is not None), default=0
        )
        ws.column_dimensions[col_letter].width = min(max(longitud_max + 4, 12), 45)