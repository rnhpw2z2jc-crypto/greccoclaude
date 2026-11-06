"""
Generación de plantillas Excel descargables del módulo OPERACIONES.

Siguen la estructura definida en `requisitos/requerimientos.md` (§7):
- Servicio Diario: hojas CABECERA / DETALLE / INSTRUCCIONES.
- Comisión: hojas CABECERA / NOMINA / EQUIPOS / INSTRUCCIONES.

Paleta institucional blanco/negro (mismo estándar que los reportes).
"""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

TIPOS_EQUIPO = [
    "PISTOLA", "FUSIL", "CARABINA", "GRILLETE", "MIRA",
    "LINTERNA", "CASCO BALISTICO", "PLACA BALISTICA", "ESCUDO BALISTICO",
]

DEPARTAMENTOS = [
    "AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO", "CAJAMARCA",
    "CALLAO", "CUSCO", "HUANCAVELICA", "HUANUCO", "ICA", "JUNIN",
    "LA LIBERTAD", "LAMBAYEQUE", "LIMA", "LORETO", "MADRE DE DIOS",
    "MOQUEGUA", "PASCO", "PIURA", "PUNO", "SAN MARTIN", "TACNA",
    "TUMBES", "UCAYALI",
]

FUENTE_TITULO = Font(name="Calibri", size=14, bold=True, color="000000")
FUENTE_ENCAVEZADO = Font(name="Calibri", size=10, bold=True, color="000000")
FUENTE_NORMAL = Font(name="Calibri", size=10)
FUENTE_ETIQUETA = Font(name="Calibri", size=10, bold=True)

BORDE_FINO = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)


def _titulo(ws, texto: str, n_cols: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_cols)
    c = ws.cell(row=1, column=1, value=texto)
    c.font = FUENTE_TITULO
    c.alignment = Alignment(horizontal="center")
    ws.row_dimensions[1].height = 24


def _cabecera_campos(ws, campos: list[tuple[str, str]]) -> None:
    for i, (label, default) in enumerate(campos, start=3):
        celda_l = ws.cell(row=i, column=1, value=label)
        celda_l.font = FUENTE_ETIQUETA
        celda_l.border = BORDE_FINO
        ws.cell(row=i, column=2, value=default).font = FUENTE_NORMAL
        ws.cell(row=i, column=2).border = BORDE_FINO


def _encabezados(ws, headers: list[str], fila=1) -> None:
    for col, h in enumerate(headers, start=1):
        c = ws.cell(row=fila, column=col, value=h)
        c.font = FUENTE_ENCAVEZADO
        c.border = BORDE_FINO
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(col)].width = 18


def _instrucciones(ws, lineas: list[str]) -> None:
    ws.column_dimensions["A"].width = 100
    ws.cell(row=1, column=1, value="INSTRUCCIONES").font = FUENTE_TITULO
    for i, linea in enumerate(lineas, start=3):
        ws.cell(row=i, column=1, value=linea).font = FUENTE_NORMAL


def generar_plantilla_servicio() -> io.BytesIO:
    wb = Workbook()

    ws = wb.active
    ws.title = "CABECERA"
    _titulo(ws, "SERVICIO DIARIO SIGARM", 2)
    _cabecera_campos(
        ws,
        [
            ("FECHA", "AAAA-MM-DD"),
            ("GRUPO", "ALFA"),
            ("TURNO", "DIA"),
            ("TIPO DE SERVICIO", "PATRULLAJE"),
            ("ABIERTO POR (CIP)", ""),
            ("AUTORIZADO POR (CIP)", ""),
            ("OBSERVACIONES", ""),
        ],
    )
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 28

    dv_grupo = DataValidation(type="list", formula1='"ALFA,BRAVO"', allow_blank=False)
    ws.add_data_validation(dv_grupo)
    dv_grupo.add("B4")

    dv_turno = DataValidation(type="list", formula1='"DIA,NOCHE"', allow_blank=False)
    ws.add_data_validation(dv_turno)
    dv_turno.add("B5")

    dv_tipo = DataValidation(
        type="list", formula1='"PATRULLAJE,OPERATIVO,SEGURIDAD,OTROS"', allow_blank=False
    )
    ws.add_data_validation(dv_tipo)
    dv_tipo.add("B6")

    ws2 = wb.create_sheet("DETALLE")
    _encabezados(
        ws2,
        [
            "N°", "CIP", "GRADO", "NOMBRES Y APELLIDOS", "TIPO EQUIPO",
            "MARCA", "MODELO", "N° SERIE", "ORIGEN", "MOTIVO",
            "HORA SALIDA", "HORA RETORNO", "OBSERVACIONES",
        ],
    )
    dv_eq = DataValidation(
        type="list", formula1=f'"{",".join(TIPOS_EQUIPO)}"', allow_blank=True, showErrorMessage=True
    )
    ws2.add_data_validation(dv_eq)
    dv_eq.add("E2:E200")

    dv_origen = DataValidation(
        type="list", formula1='"AFECTADO,NO_AFECTADO,EXCEPCION"', allow_blank=True
    )
    ws2.add_data_validation(dv_origen)
    dv_origen.add("I2:I200")

    ws3 = wb.create_sheet("INSTRUCCIONES")
    _instrucciones(
        ws3,
        [
            "1. Complete primero la hoja CABECERA.",
            "2. En la hoja DETALLE, una fila por cada equipo que sale.",
            "3. REGLAS:",
            "   - CIP debe existir en el sistema.",
            "   - N° SERIE debe existir en el inventario.",
            "   - Si el equipo NO está afectado al policía, ORIGEN = NO_AFECTADO y MOTIVO obligatorio.",
            "   - Un N° SERIE no puede repetirse.",
            "   - Un CIP no puede repetirse con el mismo tipo, EXCEPTO Placa Balística (siempre 2 filas).",
            "4. Fechas: AAAA-MM-DD. Horas: HH:MM (24h).",
            "5. No modifique encabezados ni inserte filas vacías.",
        ],
    )

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def generar_plantilla_comision() -> io.BytesIO:
    wb = Workbook()

    ws = wb.active
    ws.title = "CABECERA"
    _titulo(ws, "COMISIÓN DE SERVICIO SIGARM", 2)
    _cabecera_campos(
        ws,
        [
            ("CÓDIGO", ""),
            ("DESTINO", ""),
            ("DEPARTAMENTO", "LIMA"),
            ("PROVINCIA", ""),
            ("FECHA INICIO", "AAAA-MM-DD"),
            ("FECHA FIN PREVISTA", ""),
            ("MOTIVO", ""),
            ("RESPONSABLE (CIP)", ""),
            ("AUTORIZADO POR (CIP)", ""),
            ("DOCUMENTO AUTORIZACIÓN", ""),
            ("OBSERVACIONES", ""),
        ],
    )
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 30

    dv_dep = DataValidation(
        type="list", formula1=f'"{",".join(DEPARTAMENTOS)}"', allow_blank=True
    )
    ws.add_data_validation(dv_dep)
    dv_dep.add("B5")

    ws2 = wb.create_sheet("NOMINA")
    _encabezados(ws2, ["N°", "CIP", "GRADO", "NOMBRES Y APELLIDOS", "ROL", "OBSERVACIONES"])

    ws3 = wb.create_sheet("EQUIPOS")
    _encabezados(
        ws3,
        [
            "N°", "CIP PORTADOR", "TIPO EQUIPO", "MARCA", "MODELO",
            "N° SERIE", "ORIGEN", "MOTIVO", "FECHA SALIDA",
            "FECHA RETORNO", "OBSERVACIONES",
        ],
    )
    dv_eq = DataValidation(
        type="list", formula1=f'"{",".join(TIPOS_EQUIPO)}"', allow_blank=True
    )
    ws3.add_data_validation(dv_eq)
    dv_eq.add("C2:C200")

    dv_origen = DataValidation(
        type="list", formula1='"AFECTADO,NO_AFECTADO,EXCEPCION"', allow_blank=True
    )
    ws3.add_data_validation(dv_origen)
    dv_origen.add("G2:G200")

    ws4 = wb.create_sheet("INSTRUCCIONES")
    _instrucciones(
        ws4,
        [
            "1. Complete primero la hoja CABECERA.",
            "2. NOMINA: todo el personal que participa (ROL = OPERADOR).",
            "3. EQUIPOS: una fila por cada equipo.",
            "   - CIP PORTADOR debe estar en NOMINA.",
            "   - Si no está afectado al portador, ORIGEN = NO_AFECTADO y MOTIVO obligatorio.",
            "4. FECHA FIN puede quedar vacía si es indefinida.",
            "5. Fechas: AAAA-MM-DD.",
            "6. No modifique encabezados ni inserte filas vacías.",
        ],
    )

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer