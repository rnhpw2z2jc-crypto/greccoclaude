"""
Marca como novedades pendientes los efectivos que ya tienen observaciones
registradas en afectaciones ACTIVAS, de modo que los faltantes reportados antes
de existir la pantalla de Novedades queden bajo control de regularización.

Uso:
    python manage.py marcar_novedades_desde_observaciones --dry-run
    python manage.py marcar_novedades_desde_observaciones --aplicar
    python manage.py marcar_novedades_desde_observaciones --revertir
"""

from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.afectaciones.models import Afectacion
from apps.personal.models import Personal
from apps.personal.services import PersonalService


class Command(BaseCommand):
    help = (
        "Sincroniza tiene_novedad_pendiente con las afectaciones activas que "
        "tienen observación escrita (faltantes/accesorios reportados)."
    )

    def add_arguments(self, parser) -> None:
        grupo = parser.add_mutually_exclusive_group(required=True)
        grupo.add_argument(
            "--dry-run",
            action="store_true",
            help="Solo muestra qué se haría, sin escribir en la base de datos.",
        )
        grupo.add_argument(
            "--aplicar",
            action="store_true",
            help="Marca las novedades pendientes.",
        )
        grupo.add_argument(
            "--revertir",
            action="store_true",
            help="Limpia la marca de novedad de todos los efectivos.",
        )

    def handle(self, *args, **options) -> None:
        if options["revertir"]:
            self._revertir()
            return

        efectivos = self._con_observacion_pendiente()
        aplicar = options["aplicar"]

        self.stdout.write(self.style.MIGRATE_HEADING("Novedades pendientes por observar:"))
        if not efectivos:
            self.stdout.write("  (ninguno)")
            return

        ahora = timezone.now()
        for personal, afectaciones in efectivos:
            primera = min(a.fecha_afectacion for a in afectaciones)
            transcurridas = (ahora - primera).total_seconds() / 3600
            restante = PersonalService.PLAZO_REGULARIZACION_HORAS - transcurridas
            marca = (
                "VENCIDO"
                if restante < 0
                else f"faltan {PersonalService.tiempo_legible(restante)}"
            )

            self.stdout.write(f"  CIP {personal.cip} | {personal.apellidos}, {personal.nombres}")
            self.stdout.write(f"    afectaciones con observación: {len(afectaciones)}")
            self.stdout.write(f"    primera: {primera:%Y-%m-%d %H:%M}  ->  {marca}")
            for a in afectaciones:
                texto = (a.observaciones or "").strip().replace("\n", " ")
                self.stdout.write(f"      - {a.equipamiento}: {texto[:70]}")

            if aplicar:
                with transaction.atomic():
                    personal.tiene_novedad_pendiente = True
                    if not personal.fecha_inicio_novedad:
                        personal.fecha_inicio_novedad = primera
                    personal.save(
                        update_fields=["tiene_novedad_pendiente", "fecha_inicio_novedad"]
                    )

        verb = "marcadas" if aplicar else "a marcar"
        self.stdout.write(
            self.style.SUCCESS(f"\n{len(efectivos)} novedad(es) {verb}.")
        )
        if not aplicar:
            self.stdout.write("Ejecuta con --aplicar para escribir los cambios.")

    @staticmethod
    def _es_observacion_real(texto: str) -> bool:
        t = (texto or "").lower()
        if "caso de prueba" in t or "seed_casos_prueba" in t:
            return False
        return True

    def _con_observacion_pendente(self) -> list[tuple[Personal, list[Afectacion]]]:
        resultado = []
        for personal in Personal.objects.filter(tiene_novedad_pendiente=False):
            afectaciones = list(
                Afectacion.objects.filter(
                    personal=personal,
                    estado=Afectacion.EstadoAfectacion.ACTIVA,
                )
                .exclude(observaciones="")
                .select_related("equipamiento")
                .order_by("fecha_afectacion")
            )
            if not afectaciones:
                continue
            reales = [a for a in afectaciones if self._es_observacion_real(a.observaciones)]
            if reales:
                resultado.append((personal, reales))
        return resultado

    def _revertir(self) -> None:
        total = Personal.objects.filter(tiene_novedad_pendiente=True).update(
            tiene_novedad_pendiente=False, fecha_inicio_novedad=None
        )
        self.stdout.write(self.style.WARNING(f"{total} novedad(es) revertida(s)."))
        self.stdout.write(
            self.style.NOTICE("Las observaciones de las afectaciones NO se tocaron.")
        )
