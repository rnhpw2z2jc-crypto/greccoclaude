"""
Dispatcher de parsers de documentos del módulo OPERACIONES.

Elige el parser según la extensión del archivo subido:
- .xlsx → ExcelServicioParser / ExcelComisionParser
- .docx → WordComisionParser
- .pdf  → PDFComisionParser (texto; el OCR es opcional y queda fuera)
"""

from __future__ import annotations

from apps.operaciones.parsers.base import ParserError

__all__ = ["ParserError", "parse_servicio", "parse_comision"]

EXTENSIONES_EXCEL = {".xlsx", ".xlsm"}
EXTENSIONES_WORD = {".docx"}


def _nombre(mime: str) -> str:
    return mime.lower()


def parse_servicio(file_path: str) -> dict:
    if _nombre(file_path).endswith(".xlsx") or _nombre(file_path).endswith(".xlsm"):
        from apps.operaciones.parsers.excel_parser import ExcelServicioParser

        return ExcelServicioParser().parse(file_path)
    raise ParserError("Para Servicio Diario solo se soporta .xlsx")


def parse_comision(file_path: str) -> dict:
    ext = _nombre(file_path)
    if ext.endswith(".xlsx") or ext.endswith(".xlsm"):
        from apps.operaciones.parsers.excel_parser import ExcelComisionParser

        return ExcelComisionParser().parse(file_path)
    if ext.endswith(".docx"):
        from apps.operaciones.parsers.word_parser import WordComisionParser

        return WordComisionParser().parse(file_path)
    if ext.endswith(".pdf"):
        from apps.operaciones.parsers.pdf_parser import PDFComisionParser

        return PDFComisionParser().parse(file_path)
    raise ParserError("Extensión no soportada: use .xlsx, .docx o .pdf")