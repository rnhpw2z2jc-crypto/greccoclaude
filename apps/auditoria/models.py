"""
Modelos de dominio para la aplicación `auditoria`.

Registra de forma inmutable toda operación relevante realizada sobre el
sistema SIGARM (peticiones HTTP autenticadas y eventos de seguridad críticos),
cumpliendo el requisito de trazabilidad de un sistema de misión crítica.
"""

from __future__ import annotations

from django.db import models

from apps.personal.models import Personal


class RegistroAuditoria(models.Model):
    """
    Bitácora inmutable de peticiones HTTP realizadas sobre la API de SIGARM.

    Se captura a nivel de middleware (`AuditoriaMiddleware`), por lo que
    NO debe ser editada ni eliminada manualmente: es evidencia de auditoría.
    """

    class Metodo(models.TextChoices):
        GET = "GET", "GET"
        POST = "POST", "POST"
        PUT = "PUT", "PUT"
        PATCH = "PATCH", "PATCH"
        DELETE = "DELETE", "DELETE"

    personal = models.ForeignKey(
        Personal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registros_auditoria",
        help_text="Efectivo autenticado que ejecutó la acción. Nulo si es anónimo.",
    )
    metodo: str = models.CharField(max_length=10, choices=Metodo.choices)
    ruta: str = models.CharField(max_length=255, help_text="Path del endpoint invocado.")
    codigo_respuesta: int = models.PositiveSmallIntegerField()
    ip_origen: str | None = models.GenericIPAddressField(null=True, blank=True)
    user_agent: str = models.CharField(max_length=255, blank=True, default="")
    duracion_ms: int = models.PositiveIntegerField(
        default=0, help_text="Tiempo de procesamiento de la petición en milisegundos."
    )
    es_operacion_critica: bool = models.BooleanField(
        default=False,
        help_text=(
            "True si la ruta corresponde a una operación sensible "
            "(afectación, devolución, autenticación, ingreso de armamento)."
        ),
    )
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Registro de Auditoría"
        verbose_name_plural = "Registros de Auditoría"
        ordering = ["-fecha"]
        indexes = [
            models.Index(fields=["fecha"]),
            models.Index(fields=["personal"]),
            models.Index(fields=["es_operacion_critica"]),
            models.Index(fields=["codigo_respuesta"]),
        ]

    def __str__(self) -> str:
        quien = self.personal.cip if self.personal else "ANÓNIMO"
        return f"[{self.fecha:%Y-%m-%d %H:%M:%S}] {quien} {self.metodo} {self.ruta} -> {self.codigo_respuesta}"


class EventoSeguridad(models.Model):
    """
    Registro de eventos de seguridad críticos que ameritan revisión por el
    Oficial de Seguridad del SAM DIROPESP (no toda auditoría es un evento
    de seguridad; solo lo que representa un riesgo potencial).
    """

    class Severidad(models.TextChoices):
        BAJA = "BAJA", "Baja"
        MEDIA = "MEDIA", "Media"
        ALTA = "ALTA", "Alta"
        CRITICA = "CRITICA", "Crítica"

    class TipoEvento(models.TextChoices):
        BLOQUEO_CUENTA = "BLOQUEO_CUENTA", "Bloqueo de cuenta por intentos fallidos"
        ACCESO_NO_AUTORIZADO = "ACCESO_NO_AUTORIZADO", "Intento de acceso no autorizado"
        EQUIPAMIENTO_EXTRAVIADO = "EQUIPAMIENTO_EXTRAVIADO", "Equipamiento reportado como extraviado"
        AFECTACION_VENCIDA = "AFECTACION_VENCIDA", "Afectación excede plazo máximo sin devolución"

    tipo: str = models.CharField(max_length=40, choices=TipoEvento.choices)
    severidad: str = models.CharField(max_length=10, choices=Severidad.choices)
    personal = models.ForeignKey(
        Personal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_seguridad",
    )
    descripcion: str = models.TextField()
    atendido: bool = models.BooleanField(default=False)
    atendido_por = models.ForeignKey(
        Personal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_atendidos",
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_atencion = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Evento de Seguridad"
        verbose_name_plural = "Eventos de Seguridad"
        ordering = ["-fecha_creacion"]
        indexes = [
            models.Index(fields=["severidad"]),
            models.Index(fields=["atendido"]),
            models.Index(fields=["tipo"]),
        ]

    def __str__(self) -> str:
        estado = "ATENDIDO" if self.atendido else "PENDIENTE"
        return f"[{self.severidad}] {self.tipo} - {estado}"
    
"""
Capa de servicios para la aplicación `auditoria`.

Centraliza la creación de registros de auditoría y eventos de seguridad,
consumidos tanto por el middleware como por otras apps (autenticacion,
afectaciones) que necesiten reportar un evento crítico.
"""


from dataclasses import dataclass

from django.utils import timezone

from apps.auditoria.models import EventoSeguridad, RegistroAuditoria
from apps.personal.models import Personal

# Rutas consideradas operaciones críticas para efectos de auditoría reforzada.
RUTAS_CRITICAS: tuple[str, ...] = (
    "/api/autenticacion/",
    "/api/afectaciones/",
    "/api/armamento/ingreso/",
)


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
    def registrar_peticion(data: RegistroAuditoriaDTO) -> RegistroAuditoria:
        """
        Persiste un registro de auditoría correspondiente a una petición HTTP.

        Args:
            data: DTO con los metadatos de la petición procesada.

        Returns:
            La instancia de `RegistroAuditoria` creada.
        """
        return RegistroAuditoria.objects.create(
            personal_id=data.personal_id,
            metodo=data.metodo,
            ruta=data.ruta,
            codigo_respuesta=data.codigo_respuesta,
            ip_origen=data.ip_origen,
            user_agent=data.user_agent[:255],
            duracion_ms=data.duracion_ms,
            es_operacion_critica=AuditoriaService.es_ruta_critica(data.ruta),
        )

    @staticmethod
    def es_ruta_critica(ruta: str) -> bool:
        """Determina si una ruta corresponde a una operación sensible del sistema."""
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
        """
        Crea un nuevo evento de seguridad para revisión del Oficial de Seguridad.

        Args:
            tipo: Uno de `EventoSeguridad.TipoEvento`.
            severidad: Uno de `EventoSeguridad.Severidad`.
            descripcion: Detalle legible del evento.
            personal: Efectivo relacionado al evento, si aplica.

        Returns:
            La instancia de `EventoSeguridad` creada.
        """
        return EventoSeguridad.objects.create(
            tipo=tipo,
            severidad=severidad,
            descripcion=descripcion,
            personal=personal,
        )

    @staticmethod
    def atender_evento(evento_id: int, atendido_por: Personal) -> EventoSeguridad:
        """
        Marca un evento de seguridad como atendido.

        Args:
            evento_id: PK del `EventoSeguridad` a atender.
            atendido_por: Efectivo responsable que atiende el evento.

        Returns:
            La instancia de `EventoSeguridad` actualizada.

        Raises:
            EventoSeguridad.DoesNotExist: Si el evento no existe.
        """
        evento = EventoSeguridad.objects.get(pk=evento_id)
        evento.atendido = True
        evento.atendido_por = atendido_por
        evento.fecha_atencion = timezone.now()
        evento.save(update_fields=["atendido", "atendido_por", "fecha_atencion"])
        return evento
