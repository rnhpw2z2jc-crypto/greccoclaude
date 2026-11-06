"""Parser de documentos PDF de comisión (SIGARM, texto no escaneado)."""

from __future__ import annotations

import pdfplumber

from apps.operaciones.parsers.base import BaseParser, ParserError

CAMPOS_CABECERA = (
    "CÓDIGO", "CODIGO", "DESTINO", "DEPARTAMENTO", "PROVINCIA",
    "FECHA INICIO", "FECHA FIN", "MOTIVO", "RESPONSABLE",
    "AUTORIZADO POR", "DOCUMENTO",
)


class PDFComisionParser(BaseParser):
    """Parser de comisión a partir de un PDF con texto seleccionable."""

    def parse(self, file_path: str) -> dict:
        try:
            with pdfplumber.open(file_path) as pdf:
                texto_completo = "\n".join(
                    page.extract_text() or "" for page in pdf.pages
                )
                tablas = []
                for page in pdf.pages:
                    t = page.extract_table()
                    if t:
                        tablas.append(t)
        except Exception as exc:  # noqa: BLE001 - archivo inválido o corrupto
            raise ParserError(f"No se pudo leer el documento PDF: {exc}") from exc

        cabecera = self._parse_cabecera(texto_completo)
        nomina, equipos = self._parse_tablas(tablas)
        return {"cabecera": cabecera, "nomina": nomina, "equipos": equipos, "errores": []}

    def _parse_cabecera(self, texto: str) -> dict:
        cab: dict[str, str] = {}
        for linea in texto.split("\n"):
            if ":" not in linea:
                continue
            key, _, val = linea.partition(":")
            key = key.strip().upper()
            val = val.strip()
            if key in CAMPOS_CABECERA:
                cab[key] = val
        return cab

    def _parse_tablas(self, tablas: list) -> tuple[list, list]:
        nomina: list[dict] = []
        equipos: list[dict] = []

        if tablas:
            for n, fila in enumerate(tablas[0][1:], start=2):
                if not fila or not (fila[0] or "").strip():
                    continue
                nomina.append(
                    {
                        "nro": fila[0],
                        "cip": fila[1] if len(fila) > 1 else "",
                        "grado": fila[2] if len(fila) > 2 else "",
                        "nombres": fila[3] if len(fila) > 3 else "",
                        "rol": (fila[4] if len(fila) > 4 else "") or "OPERADOR",
                        "fila_excel": n,
                    }
                )

        if len(tablas) > 1:
            for n, fila in enumerate(tablas[1][1:], start=2):
                if not fila or not (fila[0] or "").strip():
                    continue
                equipos.append(
                    {
                        "nro": fila[0],
                        "cip_portador": fila[1] if len(fila) > 1 else "",
                        "tipo_equipo": fila[2] if len(fila) > 2 else "",
                        "numero_serie": fila[5] if len(fila) > 5 else "",
                        "origen": (fila[6] if len(fila) > 6 else "") or "AFECTADO",
                        "fila_excel": n,
                    }
                )

        return nomina, equipos