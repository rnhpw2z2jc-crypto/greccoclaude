"""Genera las plantillas Excel de Servicio Diario y Comisión (SIGARM)."""

from __future__ import annotations

import os

from django.core.management.base import BaseCommand

from apps.operaciones.plantillas import generar_plantilla_comision, generar_plantilla_servicio


class Command(BaseCommand):
    help = "Genera las plantillas Excel de Servicio Diario y Comisión"

    def add_arguments(self, parser) -> None:
        parser.add_argument("--out", default="./plantillas", help="Directorio de salida")

    def handle(self, *args, **options) -> None:
        out = options["out"]
        os.makedirs(out, exist_ok=True)

        with open(os.path.join(out, "plantilla_servicio_diario.xlsx"), "wb") as f:
            f.write(generar_plantilla_servicio().getvalue())
        with open(os.path.join(out, "plantilla_comision.xlsx"), "wb") as f:
            f.write(generar_plantilla_comision().getvalue())

        self.stdout.write(self.style.SUCCESS(f"Plantillas generadas en {out}"))