"""Parser de documentos Word de comisión (SIGARM)."""

from __future__ import annotations

from docx import Document

from apps.operaciones.parsers.base import BaseParser, ParserError
from apps.operaciones.parsers.utils import to_str

CAMPOS_CABECERA = (
    "CÓDIGO", "CODIGO", "DESTINO", "DEPARTAMENTO", "PROVINCIA",
    "FECHA INICIO", "FECHA FIN", "MOTIVO", "RESPONSABLE",
    "AUTORIZADO POR", "DOCUMENTO",
)


class WordComisionParser(BaseParser):
    """Parser de comisión a partir de un documento Word (.docx).

    Espera: párrafos "CLAVE: valor" para la cabecera, tabla 0 = NÓMINA
    (CIP, GRADO, NOMBRES Y APELLIDOS, ROL) y tabla 1 = EQUIPOS
    (CIP PORTADOR, TIPO EQUIPO, N° SERIE).
    """

    def parse(self, file_path: str) -> dict:
        try:
            doc = Document(file_path)
        except Exception as exc:  # noqa: BLE001 - estructura de archivo inválida
            raise ParserError(f"No se pudo leer el documento Word: {exc}") from exc

        cabecera = self._parse_cabecera(doc)
        nomina = self._parse_nomina(doc)
        equipos = self._parse_equipos(doc)

        errores: list[dict] = []
        if not cabecera.get("CÓDIGO"):
            errores.append({"fila": 0, "campo": "CÓDIGO", "msg": "Obligatorio"})

        return {"cabecera": cabecera, "nomina": nomina, "equipos": equipos, "errores": errores}

    def _parse_cabecera(self, doc) -> dict:
        cab: dict[str, str] = {}
        for p in doc.paragraphs:
            text = p.text.strip()
            if ":" not in text:
                continue
            key, _, val = text.partition(":")
            key = key.strip().upper()
            val = val.strip()
            if key in CAMPOS_CABECERA:
                cab[key] = val
        return cab

    def _parse_nomina(self, doc) -> list:
        if not doc.tables:
            return []
        nomina = []
        for n, fila in enumerate(doc.tables[0].rows[1:], start=2):
            celdas = [c.text.strip() for c in fila.cells]
            if not celdas or not to_str(celdas[0]):
                continue
            nomina.append(
                {
                    "nro": celdas[0],
                    "cip": celdas[1] if len(celdas) > 1 else "",
                    "grado": celdas[2] if len(celdas) > 2 else "",
                    "nombres": celdas[3] if len(celdas) > 3 else "",
                    "rol": (celdas[4] if len(celdas) > 4 else "") or "OPERADOR",
                    "fila_excel": n,
                }
            )
        return nomina

    def _parse_equipos(self, doc) -> list:
        if len(doc.tables) < 2:
            return []
        equipos = []
        for n, fila in enumerate(doc.tables[1].rows[1:], start=2):
            celdas = [c.text.strip() for c in fila.cells]
            if not celdas or not to_str(celdas[0]):
                continue
            equipos.append(
                {
                    "nro": celdas[0],
                    "cip_portador": celdas[1] if len(celdas) > 1 else "",
                    "tipo_equipo": celdas[2] if len(celdas) > 2 else "",
                    "numero_serie": celdas[5] if len(celdas) > 5 else "",
                    "origen": (celdas[6] if len(celdas) > 6 else "") or "AFECTADO",
                    "fila_excel": n,
                }
            )
        return equipos