"""
Capa de servicios para la aplicación `alertas`.

Contiene la lógica de creación idempotente y resolución de alertas
operativas, consumida por las tareas periódicas de Celery (`tasks.py`).
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from apps.alertas.models import Alerta
from apps.armamento.models import Equipamiento
from apps.personal.models import Personal


class AlertaService:
    """Servicio encargado de la creación y ciclo de vida de las `Alerta`."""

    @staticmethod
    def crear_alerta_si_no_existe(
        tipo: str,
        nivel: str,
        mensaje: str,
        equipamiento: Equipamiento | None = None,
        personal: Personal | None = None,
    ) -> Alerta | None:
        try:
            return Alerta.objects.create(
                tipo=tipo,
                nivel=nivel,
                mensaje=mensaje,
                equipamiento=equipamiento,
                personal=personal,
            )
        except IntegrityError:
            return None

    @staticmethod
    def resolver_alerta(alerta_id: int) -> Alerta:
        try:
            alerta = Alerta.objects.get(pk=alerta_id)
        except Alerta.DoesNotExist as exc:
            raise ValidationError(f"No existe alerta con id={alerta_id}.") from exc

        alerta.resuelta = True
        alerta.fecha_resolucion = timezone.now()
        alerta.save(update_fields=["resuelta", "fecha_resolucion"])
        return alerta

    @staticmethod
    def listar_alertas_pendientes(nivel: str | None = None) -> list[Alerta]:
        qs = Alerta.objects.filter(resuelta=False)
        if nivel:
            qs = qs.filter(nivel=nivel)
        return list(qs.select_related("equipamiento", "personal"))
