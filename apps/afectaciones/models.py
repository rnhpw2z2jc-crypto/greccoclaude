"""
Modelos de dominio para la aplicación `afectaciones`.

Una `Afectacion` representa el vínculo operativo entre un efectivo
(`Personal`) y una unidad o lote de `Equipamiento`. Es el registro
central de "quién tiene qué" dentro de la Sección OPERADORES ESPECIALES.

Reglas de negocio (aplicadas en `services.py`, NO aquí):
- Ítems CON número de serie: 1 Afectacion ACTIVA = 1 Equipamiento bloqueado
  en estado ASIGNADO. No puede haber dos afectaciones activas simultáneas
  sobre el mismo Equipamiento serializado. Esta regla se refuerza en la
  capa de servicios Y también aquí, mediante un UniqueConstraint condicional
  a nivel de base de datos (ver Meta.constraints) — así queda garantizado
  incluso ante accesos concurrentes o directos a la BD.
- Ítems SIN número de serie (Linternas): la Afectacion descuenta `cantidad`
  del `stock_disponible` del lote; varias personas pueden tener afectaciones
  activas concurrentes contra el mismo registro de lote.
"""

from __future__ import annotations

from django.db import models

from apps.armamento.models import Equipamiento
from apps.personal.models import Personal


class Afectacion(models.Model):
    """
    Registro de asignación (afectación) de un equipamiento a un efectivo.
    """

    class EstadoAfectacion(models.TextChoices):
        ACTIVA = "ACTIVA", "Activa"
        DEVUELTA = "DEVUELTA", "Devuelta"
        EXTRAVIADA = "EXTRAVIADA", "Extraviada / Pérdida"

    class EstadoDevolucion(models.TextChoices):
        BUEN_ESTADO = "BUEN_ESTADO", "Buen estado"
        DANADO = "DANADO", "Dañado / Requiere mantenimiento"
        EXTRAVIADO = "EXTRAVIADO", "Extraviado"

    personal = models.ForeignKey(
        Personal,
        on_delete=models.PROTECT,
        related_name="afectaciones",
        help_text="Efectivo al que se le asigna el equipamiento.",
    )
    equipamiento = models.ForeignKey(
        Equipamiento,
        on_delete=models.PROTECT,
        related_name="afectaciones",
        help_text="Unidad (serializada) o lote (sin serie) de equipamiento afectado.",
    )
    autorizado_por = models.ForeignKey(
        Personal,
        on_delete=models.PROTECT,
        related_name="afectaciones_autorizadas",
        help_text="Responsable del SAM DIROPESP que autoriza la afectación.",
        null=True,
        blank=True,
    )
    encargado = models.ForeignKey(
        Personal,
        on_delete=models.PROTECT,
        related_name="afectaciones_entregadas",
        help_text="Efectivo del SAM DIROPESP encargado de entregar el equipamiento.",
        null=True,
        blank=True,
    )

    cantidad: int = models.PositiveIntegerField(
        default=1,
        help_text=(
            "Para ítems con serie siempre es 1. Para ítems sin serie "
            "(Linternas), representa la cantidad tomada del lote."
        ),
    )

    estado: str = models.CharField(
        max_length=20,
        choices=EstadoAfectacion.choices,
        default=EstadoAfectacion.ACTIVA,
    )

    fecha_afectacion = models.DateTimeField(auto_now_add=True)
    fecha_devolucion = models.DateTimeField(null=True, blank=True)
    estado_devolucion: str | None = models.CharField(
        max_length=20,
        choices=EstadoDevolucion.choices,
        null=True,
        blank=True,
        help_text="Se completa únicamente al momento de procesar la devolución.",
    )

    observaciones: str = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Afectación"
        verbose_name_plural = "Afectaciones"
        ordering = ["-fecha_afectacion"]
        indexes = [
            models.Index(fields=["estado"]),
            models.Index(fields=["personal", "estado"]),
            models.Index(fields=["equipamiento", "estado"]),
        ]
        constraints = [
            # GARANTÍA A NIVEL DE BASE DE DATOS: un mismo equipamiento
            # (fusil, mira, casco, placas o incluso un lote de linternas)
            # NUNCA puede tener más de una Afectacion en estado ACTIVA
            # simultáneamente. Es un índice único parcial en PostgreSQL
            # (solo aplica cuando estado='ACTIVA'), por lo que sí permite
            # múltiples afectaciones DEVUELTAS/EXTRAVIADAS históricas sobre
            # el mismo equipamiento — solo bloquea que haya dos ACTIVAS.
            models.UniqueConstraint(
                fields=["equipamiento"],
                condition=models.Q(estado="ACTIVA"),
                name="uq_afectacion_activa_unica_por_equipamiento",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Afectación #{self.pk} - {self.equipamiento} -> "
            f"{self.personal.cip} ({self.estado})"
        )