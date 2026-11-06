"""
Modelos de dominio para la aplicación `auditoria`.

Registra de forma inmutable toda operación relevante realizada sobre el
sistema SIGARM (peticiones HTTP autenticadas y eventos de seguridad críticos),
cumpliendo el requisito de trazabilidad de un sistema de misión crítica.
"""

from __future__ import annotations

from django.db import models

from apps.armamento.models import Equipamiento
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
    
class Alerta(models.Model):
    """
    Notificación operativa dirigida a los responsables del SAM DIROPESP.
    """

    class TipoAlerta(models.TextChoices):
        STOCK_BAJO = "STOCK_BAJO", "Stock bajo de ítem sin serie"
        AFECTACION_VENCIDA = "AFECTACION_VENCIDA", "Afectación excede plazo máximo"
        MANTENIMIENTO_PENDIENTE = "MANTENIMIENTO_PENDIENTE", "Equipamiento en mantenimiento prolongado"
        CUENTA_BLOQUEADA = "CUENTA_BLOQUEADA", "Efectivo con cuenta bloqueada por seguridad"
        NO_RETORNO = "NO_RETORNO", "Equipo no retornado del servicio"
        SERVICIO_VENCIDO = "SERVICIO_VENCIDO", "Servicio excede la duración máxima"
        COMISION_VENCIDA = "COMISION_VENCIDA", "Comisión excede plazo previsto"
        COMISION_NO_INICIADA = "COMISION_NO_INICIADA", "Comisión no iniciada en su fecha"
        INTERNAMIENTO_PROLONGADO = "INTERNAMIENTO_PROLONGADO", "Equipo internado en exceso del plazo"

    class Nivel(models.TextChoices):
        INFORMATIVO = "INFORMATIVO", "Informativo"
        MEDIA = "MEDIA", "Media"
        ADVERTENCIA = "ADVERTENCIA", "Advertencia"
        ALTA = "ALTA", "Alta"
        URGENTE = "URGENTE", "Urgente"
        CRITICA = "CRITICA", "Crítica"

    tipo: str = models.CharField(max_length=30, choices=TipoAlerta.choices)
    nivel: str = models.CharField(max_length=15, choices=Nivel.choices)
    mensaje: str = models.TextField()

    equipamiento = models.ForeignKey(
        Equipamiento,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="alertas",
    )
    personal = models.ForeignKey(
        Personal,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="alertas",
    )

    resuelta: bool = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_resolucion = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Alerta"
        verbose_name_plural = "Alertas"
        ordering = ["-fecha_creacion"]
        indexes = [
            models.Index(fields=["tipo"]),
            models.Index(fields=["resuelta"]),
            models.Index(fields=["nivel"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["tipo", "equipamiento", "personal"],
                condition=models.Q(resuelta=False),
                name="uq_alerta_activa_por_tipo_y_objeto",
            ),
        ]

    def __str__(self) -> str:
        estado = "RESUELTA" if self.resuelta else "PENDIENTE"
        return f"[{self.nivel}] {self.tipo} - {estado}"
