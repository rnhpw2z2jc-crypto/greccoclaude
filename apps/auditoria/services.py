"""
Capa de servicios para la aplicación `auditoria`.

Centraliza la creación de registros de auditoría y eventos de seguridad,
consumidos tanto por el middleware como por otras apps (autenticacion,
afectaciones) que necesiten reportar un evento crítico.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from django.utils import timezone

from apps.auditoria.models import EventoSeguridad, RegistroAuditoria
from apps.personal.models import Personal

RUTAS_CRITICAS: tuple[str, ...] = (
    "/api/autenticacion/",
    "/api/afectaciones/",
    "/api/armamento/ingreso/",
)

# Solo una petición que MODIFICA datos sobre una ruta sensible se considera
# crítica. Las simples lecturas (GET/HEAD/OPTIONS) nunca lo son.
METODOS_MODIFICAN: tuple[str, ...] = ("POST", "PUT", "PATCH", "DELETE")


@dataclass(frozen=True)
class RegistroAuditoriaDTO:
    """Datos de entrada para crear un registro de auditoría de petición HTTP."""

    metodo: str
    ruta: str
    codigo_respuesta: int
    personal_id: int | None = None
    ip_origen: str | None = None
    user_agent: str = ""
    duracion_ms: int = 0


class AuditoriaService:
    """Servicio encargado de la persistencia de bitácoras de auditoría."""

    @staticmethod
    def _ip_valida(valor: str | None) -> str | None:
        """Normaliza una IP y devuelve ``None`` si no es válida para ``inet``."""
        if not valor:
            return None
        try:
            return str(ipaddress.ip_address(valor.strip()))
        except ValueError:
            return None

    @staticmethod
    def registrar_peticion(data: RegistroAuditoriaDTO) -> RegistroAuditoria:
        return RegistroAuditoria.objects.create(
            personal_id=data.personal_id,
            metodo=data.metodo,
            ruta=data.ruta,
            codigo_respuesta=data.codigo_respuesta,
            ip_origen=AuditoriaService._ip_valida(data.ip_origen),
            user_agent=data.user_agent[:255],
            duracion_ms=data.duracion_ms,
            es_operacion_critica=AuditoriaService.es_operacion_critica(
                data.metodo, data.ruta
            ),
        )

    @staticmethod
    def es_operacion_critica(metodo: str, ruta: str) -> bool:
        """Un registro es crítico solo si la petición MODIFICA datos
        (POST/PUT/PATCH/DELETE) sobre una ruta sensible: autenticación,
        afectaciones o ingreso de armamento. Las lecturas (GET) no lo son.
        """
        if (metodo or "").upper() not in METODOS_MODIFICAN:
            return False
        return any(ruta.startswith(prefijo) for prefijo in RUTAS_CRITICAS)


class EventoSeguridadService:
    """Servicio encargado de la creación y atención de eventos de seguridad."""

    @staticmethod
    def registrar_evento(
        tipo: str,
        severidad: str,
        descripcion: str,
        personal: Personal | None = None,
    ) -> EventoSeguridad:
        return EventoSeguridad.objects.create(
            tipo=tipo,
            severidad=severidad,
            descripcion=descripcion,
            personal=personal,
        )

    @staticmethod
    def atender_evento(evento_id: int, atendido_por: Personal) -> EventoSeguridad:
        evento = EventoSeguridad.objects.get(pk=evento_id)
        evento.atendido = True
        evento.atendido_por = atendido_por
        evento.fecha_atencion = timezone.now()
        evento.save(update_fields=["atendido", "atendido_por", "fecha_atencion"])
        return evento
