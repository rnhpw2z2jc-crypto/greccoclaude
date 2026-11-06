"""
Importa efectivos desde un Excel (data/usuarios/usuarios.xlsx) al modelo
`Personal` de GRECCOCLAUDE.

Columnas esperadas (en cualquier orden):
    GRADO | PNP | APELLIDOS Y NOMBRES | CIP | DNI | CELULAR

Uso:
    python manage.py importar_personal_excel
    python manage.py importar_personal_excel --source "C:/ruta/excel.xlsx"

Idempotente: si el CIP (o DNI) ya existe, la fila se omite y se reporta.
"""

from __future__ import annotations

import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from openpyxl import load_workbook

from apps.personal.models import Categoria, Grado, Personal

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent.parent
DEFAULT_SOURCE = BASE_DIR / "data" / "usuarios" / "usuarios.xlsx"

# Alias de grados PNP -> nombre canónico en SIGARM
GRADO_ALIASES: dict[str, str] = {
    "SO3": "S3",
    "SO2": "S2",
    "SO1": "S1",
    "SO 3": "S3",
    "SO 2": "S2",
    "SO 1": "S1",
    "S3": "S3",
    "S2": "S2",
    "S1": "S1",
    "ST3": "ST3",
    "ST2": "ST2",
    "ST1": "ST1",
    "ST 3": "ST3",
    "ST 2": "ST2",
    "ST 1": "ST1",
    "SB": "SB",
    "SB - SUB OFICIAL BRIGADIER": "SB",
    "SS": "SS",
    "SS - SUB OFICIAL SUPERIOR": "SS",
    "ALF3": "ALFEREZ",
    "ALF2": "ALFEREZ",
    "ALF1": "ALFEREZ",
    "ALF": "ALFEREZ",
    "ALFEREZ": "ALFEREZ",
    "TEN": "TENIENTE",
    "TNTE": "TENIENTE",
    "TENIENTE": "TENIENTE",
    "CAP": "CAPITAN",
    "CAPITAN": "CAPITAN",
    "MY": "MAYOR",
    "MAY": "MAYOR",
    "MAYOR": "MAYOR",
    "CMDTE": "CMDTE",
    "COMANDANTE": "COMANDANTE",
    "TCRL": "CORONEL",
    "TCNL": "CORONEL",
    "CRL": "CORONEL",
    "CNL": "CORONEL",
    "CORONEL": "CORONEL",
}

GRADOS_SUB_OFICIAL = {"S1", "S2", "S3", "ST1", "ST2", "ST3", "SB", "SS", "SB - SUB OFICIAL BRIGADIER", "SS - SUB OFICIAL SUPERIOR"}


def _normalizar_encabezado(valor) -> str:
    """'APELLIDOS Y NOMBRES' -> 'apellidosynombres'."""
    return re.sub(r"[^a-z0-9]", "", str(valor).lower().replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")).strip()


def _normalizar_digitos(valor) -> str:
    texto = str(valor).strip()
    if texto.endswith(".0") and texto[:-2].isdigit():
        texto = texto[:-2]
    return re.sub(r"\D", "", texto)


def _dividir_nombre(valor) -> tuple[str, str]:
    texto = " ".join(str(valor).split())
    if not texto:
        return "", ""
    if "," in texto:
        apell, nom = (p.strip() for p in texto.split(",", 1))
        return apell, nom
    partes = texto.split()
    if len(partes) <= 2:
        return texto, ""
    return " ".join(partes[:2]), " ".join(partes[2:])


class Command(BaseCommand):
    help = "Importa efectivos desde un Excel al modelo Personal."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default=str(DEFAULT_SOURCE),
            help="Ruta al archivo Excel (xlsx).",
        )
        parser.add_argument(
            "--hoja",
            type=str,
            default="",
            help="Nombre de la hoja; por defecto la primera.",
        )

    def handle(self, *args, **options):
        source = Path(options["source"])
        if not source.exists():
            raise CommandError(
                f"No se encuentra el archivo: {source}\n"
                f"Pega tu Excel aquí exactamente con ese nombre: {DEFAULT_SOURCE}"
            )

        wb = load_workbook(str(source), read_only=True, data_only=True)
        ws = wb[options["hoja"]] if options["hoja"] else wb.active

        filas = ws.iter_rows(values_only=True)
        try:
            encabezado = next(filas)
        except StopIteration:
            raise CommandError("El Excel está vacío (no tiene fila de encabezado).")

        col = {_normalizar_encabezado(h): i for i, h in enumerate(encabezado) if h is not None}

        requisitos = {
            "grado": "GRADO",
            "apellidosynombres": "APELLIDOS Y NOMBRES",
            "cip": "CIP",
            "dni": "DNI",
        }
        for clave, etiqueta in requisitos.items():
            if clave not in col:
                raise CommandError(
                    f"Falta la columna '{etiqueta}' en el Excel. "
                    f"Encabezados detectados: {list(encabezado)}"
                )

        telefono_idx = col.get("celular", col.get("telefono"))
        pnp_idx = col.get("pnp")
        grupo_idx = col.get("grupo")

        categorias: dict[str, Categoria] = {c.nombre: c for c in Categoria.objects.all()}

        creados = 0
        ya_existian = 0
        errores: list[str] = []
        grados_nuevos: list[str] = []

        @transaction.atomic
        def _importar():
            nonlocal creados, ya_existian
            for num, fila in enumerate(filas, start=2):
                if fila is None or all(c in (None, "") for c in fila):
                    continue

                cip = _normalizar_digitos(fila[col["cip"]]) if fila[col["cip"]] is not None else ""
                dni = _normalizar_digitos(fila[col["dni"]]) if fila[col["dni"]] is not None else ""
                apellidos, nombres = _dividir_nombre(fila[col["apellidosynombres"]])
                grado_texto = (str(fila[col["grado"]] or "").strip()).upper()
                telefono = ""
                if telefono_idx is not None and fila[telefono_idx] is not None:
                    telefono = str(fila[telefono_idx]).strip()
                grupo = ""
                if grupo_idx is not None and fila[grupo_idx] is not None:
                    grupo = str(fila[grupo_idx]).strip().upper()

                if not cip or not dni:
                    errores.append(f"  Fila {num}: falta CIP/DNI (CIP='{cip}' DNI='{dni}')")
                    continue
                if not apellidos:
                    errores.append(f"  Fila {num}: APELLIDOS Y NOMBRES incompleto ('{fila[col['apellidosynombres']]}')")
                    continue

                if Personal.objects.filter(cip=cip).exists() or Personal.objects.filter(dni=dni).exists():
                    ya_existian += 1
                    continue

                grado_nombre = GRADO_ALIASES.get(grado_texto, grado_texto)
                grado = Grado.objects.filter(nombre=grado_nombre).first()
                if grado is None:
                    cat_nombre = "SUB OFICIAL" if grado_texto in GRADOS_SUB_OFICIAL else "OFICIAL"
                    categoria = categorias.get(cat_nombre) or Categoria.objects.create(nombre=cat_nombre)
                    grado = Grado.objects.create(nombre=grado_nombre, categoria=categoria)
                    grados_nuevos.append(grado_nombre)

                Personal.objects.create(
                    cip=cip,
                    dni=dni,
                    apellidos=apellidos,
                    nombres=nombres,
                    categoria=grado.categoria,
                    grado=grado,
                    telefono=telefono,
                    estado=Personal.EstadoOperativo.ACTIVO,
                    grupo_servicio=grupo if grupo in ("ALFA", "BRAVO") else "ALFA",
                )
                creados += 1

        _importar()

        self.stdout.write(f"Archivo: {source}")
        self.stdout.write(f"  Efectivos creados: {creados}")
        self.stdout.write(f"  Ya existentes (omitidos): {ya_existian}")
        if grados_nuevos:
            self.stdout.write(f"  Grados nuevos creados: {', '.join(sorted(set(grados_nuevos)))}")
        if errores:
            self.stdout.write(self.style.WARNING("  Filas con errores (no importadas):"))
            for e in errores:
                self.stdout.write(self.style.WARNING(e))
        self.stdout.write(self.style.SUCCESS("Importación finalizada."))