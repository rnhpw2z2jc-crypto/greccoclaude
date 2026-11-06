"""
Parser de plantillas Excel de Servicio Diario y Comisión (SIGARM).

Lee las hojas CABECERA / DETALLE (servicio) y CABECERA / NOMINA / EQUIPOS
(comisión) definidas por `apps.operaciones.plantillas`.
"""

from __future__ import annotations

from openpyxl import load_workbook

from apps.operaciones.parsers.base import BaseParser, ParserError
from apps.operaciones.parsers.utils import to_date, to_str, to_time

TIPOS_EQUIPO_VALIDOS = {
    "PISTOLA", "FUSIL", "CARABINA", "GRILLETE", "MIRA",
    "LINTERNA", "CASCO BALISTICO", "CASCO BALÍSTICO",
    "PLACA BALISTICA", "PLACA BALÍSTICA", "ESCUDO BALISTICO", "ESCUDO BALÍSTICO",
}

MAX_POR_TIPO = {"PLACA BALISTICA": 2, "PLACA BALÍSTICA": 2}


class ExcelServicioParser(BaseParser):
    HOJA_CABECERA = "CABECERA"
    HOJA_DETALLE = "DETALLE"

    def parse(self, file_path: str) -> dict:
        wb = load_workbook(file_path, data_only=True)
        if self.HOJA_CABECERA not in wb.sheetnames:
            raise ParserError(f"Falta la hoja {self.HOJA_CABECERA}")
        if self.HOJA_DETALLE not in wb.sheetnames:
            raise ParserError(f"Falta la hoja {self.HOJA_DETALLE}")

        cabecera = self._parse_cabecera(wb[self.HOJA_CABECERA])
        detalle = self._parse_detalle(wb[self.HOJA_DETALLE])
        errores = self._validar(cabecera, detalle)

        return {"cabecera": cabecera, "detalle": detalle, "errores": errores}

    def _parse_cabecera(self, ws) -> dict:
        return {
            "fecha": to_date(ws["B3"].value),
            "grupo": to_str(ws["B4"].value).upper(),
            "turno": to_str(ws["B5"].value).upper(),
            "tipo_servicio": to_str(ws["B6"].value).upper(),
            "abierto_por_cip": to_str(ws["B7"].value),
            "autorizado_por_cip": to_str(ws["B8"].value),
            "observaciones": to_str(ws["B9"].value),
        }

    def _parse_detalle(self, ws) -> list:
        detalle = []
        for n, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or not row[0]:
                continue
            detalle.append(
                {
                    "nro": row[0],
                    "cip": to_str(row[1]),
                    "grado": to_str(row[2]),
                    "nombres": to_str(row[3]),
                    "tipo_equipo": to_str(row[4]).upper(),
                    "marca": to_str(row[5]),
                    "modelo": to_str(row[6]),
                    "numero_serie": to_str(row[7]),
                    "origen": to_str(row[8]).upper() or "AFECTADO",
                    "motivo": to_str(row[9]),
                    "hora_salida": to_time(row[10]),
                    "hora_retorno": to_time(row[11]),
                    "observaciones": to_str(row[12]),
                    "fila_excel": n,
                }
            )
        return detalle

    def _validar(self, cabecera: dict, detalle: list) -> list:
        errores: list[dict] = []

        if cabecera["grupo"] not in ("ALFA", "BRAVO"):
            errores.append({"fila": 4, "campo": "GRUPO", "msg": "Debe ser ALFA o BRAVO"})
        if cabecera["turno"] not in ("DIA", "NOCHE"):
            errores.append({"fila": 5, "campo": "TURNO", "msg": "Debe ser DIA o NOCHE"})
        if not cabecera["fecha"]:
            errores.append({"fila": 3, "campo": "FECHA", "msg": "Formato AAAA-MM-DD"})

        from apps.armamento.models import Equipamiento
        from apps.personal.models import Personal

        series: set[str] = set()
        conteo_por_persona: dict[str, dict[str, int]] = {}

        for item in detalle:
            fila = item["fila_excel"]

            if item["cip"] and not Personal.objects.filter(cip=item["cip"]).exists():
                errores.append(
                    {"fila": fila, "campo": "CIP", "msg": f"CIP {item['cip']} no existe"}
                )

            if item["numero_serie"]:
                if not Equipamiento.objects.filter(numero_serie=item["numero_serie"]).exists():
                    errores.append(
                        {"fila": fila, "campo": "N° SERIE", "msg": "No existe en inventario"}
                    )
                if item["numero_serie"] in series:
                    errores.append(
                        {"fila": fila, "campo": "N° SERIE", "msg": "Duplicado en la hoja"}
                    )
                series.add(item["numero_serie"])
            else:
                errores.append({"fila": fila, "campo": "N° SERIE", "msg": "Obligatorio"})

            if item["origen"] not in ("AFECTADO", "NO_AFECTADO", "EXCEPCION"):
                errores.append(
                    {"fila": fila, "campo": "ORIGEN", "msg": "Valor inválido"}
                )
            elif item["origen"] != "AFECTADO" and not item["motivo"]:
                errores.append(
                    {"fila": fila, "campo": "MOTIVO", "msg": "Obligatorio si ORIGEN ≠ AFECTADO"}
                )

            tipo = item["tipo_equipo"]
            if tipo not in TIPOS_EQUIPO_VALIDOS:
                errores.append(
                    {"fila": fila, "campo": "TIPO EQUIPO", "msg": f"Tipo '{tipo}' no reconocido"}
                )
            maximo = MAX_POR_TIPO.get(tipo, 1)
            conteo = conteo_por_persona.setdefault(item["cip"], {})
            conteo[tipo] = conteo.get(tipo, 0) + 1
            if conteo[tipo] > maximo:
                errores.append(
                    {"fila": fila, "campo": "TIPO EQUIPO", "msg": f"Excede máximo de {maximo} para {tipo}"}
                )

        return errores


class ExcelComisionParser(BaseParser):
    HOJA_CABECERA = "CABECERA"
    HOJA_NOMINA = "NOMINA"
    HOJA_EQUIPOS = "EQUIPOS"

    def parse(self, file_path: str) -> dict:
        wb = load_workbook(file_path, data_only=True)
        for hoja in (self.HOJA_CABECERA, self.HOJA_NOMINA, self.HOJA_EQUIPOS):
            if hoja not in wb.sheetnames:
                raise ParserError(f"Falta la hoja {hoja}")

        cabecera = self._parse_cabecera(wb[self.HOJA_CABECERA])
        nomina = self._parse_simple(wb[self.HOJA_NOMINA])
        equipos = self._parse_equipos(wb[self.HOJA_EQUIPOS])
        errores = self._validar(cabecera, nomina, equipos)

        return {
            "cabecera": cabecera,
            "nomina": nomina,
            "equipos": equipos,
            "errores": errores,
        }

    def _parse_cabecera(self, ws) -> dict:
        return {
            "codigo": to_str(ws["B3"].value),
            "destino": to_str(ws["B4"].value),
            "departamento": to_str(ws["B5"].value).upper(),
            "provincia": to_str(ws["B6"].value),
            "fecha_inicio": to_date(ws["B7"].value),
            "fecha_fin_prevista": to_date(ws["B8"].value),
            "motivo": to_str(ws["B9"].value),
            "responsable_cip": to_str(ws["B10"].value),
            "autorizado_por_cip": to_str(ws["B11"].value),
            "documento_autorizacion": to_str(ws["B12"].value),
            "observaciones": to_str(ws["B13"].value),
        }

    def _parse_simple(self, ws) -> list:
        nomina = []
        for n, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or not row[0]:
                continue
            nomina.append(
                {
                    "nro": row[0],
                    "cip": to_str(row[1]),
                    "grado": to_str(row[2]),
                    "nombres": to_str(row[3]),
                    "rol": to_str(row[4]).upper() or "OPERADOR",
                    "fila_excel": n,
                }
            )
        return nomina

    def _parse_equipos(self, ws) -> list:
        equipos = []
        for n, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or not row[0]:
                continue
            equipos.append(
                {
                    "nro": row[0],
                    "cip_portador": to_str(row[1]),
                    "tipo_equipo": to_str(row[2]).upper(),
                    "marca": to_str(row[3]),
                    "modelo": to_str(row[4]),
                    "numero_serie": to_str(row[5]),
                    "origen": to_str(row[6]).upper() or "AFECTADO",
                    "motivo": to_str(row[7]),
                    "hora_salida": to_time(row[8]),
                    "fecha_retorno": to_date(row[9]),
                    "observaciones": to_str(row[10]),
                    "fila_excel": n,
                }
            )
        return equipos

    def _validar(self, cabecera: dict, nomina: list, equipos: list) -> list:
        errores: list[dict] = []

        if not cabecera["codigo"]:
            errores.append({"fila": 3, "campo": "CÓDIGO", "msg": "Obligatorio"})
        if not cabecera["destino"]:
            errores.append({"fila": 4, "campo": "DESTINO", "msg": "Obligatorio"})
        if not cabecera["departamento"]:
            errores.append({"fila": 5, "campo": "DEPARTAMENTO", "msg": "Obligatorio"})
        if not cabecera["fecha_inicio"]:
            errores.append({"fila": 7, "campo": "FECHA INICIO", "msg": "Formato AAAA-MM-DD"})

        from apps.armamento.models import Equipamiento
        from apps.personal.models import Personal

        cips_nomina = {p["cip"] for p in nomina if p["cip"]}
        series: set[str] = set()

        for item in nomina:
            if item["cip"] and not Personal.objects.filter(cip=item["cip"]).exists():
                errores.append(
                    {"fila": item["fila_excel"], "campo": "CIP", "msg": f"CIP {item['cip']} no existe"}
                )

        for item in equipos:
            fila = item["fila_excel"]
            if item["cip_portador"] and item["cip_portador"] not in cips_nomina:
                errores.append(
                    {"fila": fila, "campo": "CIP PORTADOR", "msg": "Debe estar en NOMINA"}
                )
            if item["numero_serie"]:
                if not Equipamiento.objects.filter(numero_serie=item["numero_serie"]).exists():
                    errores.append(
                        {"fila": fila, "campo": "N° SERIE", "msg": "No existe en inventario"}
                    )
                if item["numero_serie"] in series:
                    errores.append(
                        {"fila": fila, "campo": "N° SERIE", "msg": "Duplicado en la hoja"}
                    )
                series.add(item["numero_serie"])
            else:
                errores.append({"fila": fila, "campo": "N° SERIE", "msg": "Obligatorio"})

            if item["origen"] not in ("AFECTADO", "NO_AFECTADO", "EXCEPCION"):
                errores.append(
                    {"fila": fila, "campo": "ORIGEN", "msg": "Valor inválido"}
                )
            elif item["origen"] != "AFECTADO" and not item["motivo"]:
                errores.append(
                    {"fila": fila, "campo": "MOTIVO", "msg": "Obligatorio si ORIGEN ≠ AFECTADO"}
                )

        return errores