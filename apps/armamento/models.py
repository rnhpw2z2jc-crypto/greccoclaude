"""
Modelos de dominio para el control de armamento y equipamiento táctico
del almacén SAM DIROPESP.

Regla clave del dominio:
- Ítems como Fusiles, Miras Holográficas, Cascos y Placas Balísticas
  requieren número de serie único e individual.
- Las Linternas Tácticas son la excepción: se controlan por stock/lote,
  sin número de serie individual.
"""

from __future__ import annotations

from django.db import models
from django.db.models import Q, UniqueConstraint


class TipoEquipamiento(models.Model):
    """
    Catálogo maestro de tipos de equipamiento táctico
    (Ej: Fusil, Mira Holográfica, Casco Balístico, Placa Balística, Linterna Táctica).
    """

    nombre: str = models.CharField(
        max_length=100,
        unique=True,
        help_text="Nombre del tipo de equipamiento (Ej: Fusil, Mira Holográfica).",
    )
    requiere_numero_serie: bool = models.BooleanField(
        default=True,
        help_text=(
            "Indica si este tipo de equipamiento exige número de serie único "
            "por unidad. False únicamente para ítems controlados por stock/lote "
            "(Ej: Linternas Tácticas)."
        ),
    )
    descripcion: str = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "Tipo de Equipamiento"
        verbose_name_plural = "Tipos de Equipamiento"
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class Equipamiento(models.Model):
    """
    Representa una unidad (o lote, para ítems sin serie) de equipamiento
    físico almacenado en el SAM DIROPESP.

    - Para ítems CON número de serie (Fusiles ARAD5/SIG SAUER, Miras,
      Cascos, Placas): cada registro representa UNA unidad física única.
    - Para ítems SIN número de serie (Linternas Tácticas): cada registro
      representa un LOTE/modelo, controlado mediante `stock_disponible`.
    """

    class EstadoEquipamiento(models.TextChoices):
        DISPONIBLE = "DISPONIBLE", "Disponible"
        ASIGNADO = "ASIGNADO", "Asignado"
        MANTENIMIENTO = "MANTENIMIENTO", "Mantenimiento"
        INTERNADO = "INTERNADO", "Internado"
        BAJA = "BAJA", "Baja"

    tipo = models.ForeignKey(
        TipoEquipamiento,
        on_delete=models.PROTECT,
        related_name="equipamientos",
    )
    modelo: str = models.CharField(
        max_length=100,
        help_text="Modelo específico del equipamiento (Ej: ARAD 5, SIG SAUER).",
    )
    marca: str = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Marca/fabricante del equipamiento (Ej: SIG SAUER, IWI, ENVOSTAR).",
    )
    numero_serie: str | None = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text="Número de serie único. Obligatorio salvo para ítems sin serie (Linternas).",
    )
    estado: str = models.CharField(
        max_length=20,
        choices=EstadoEquipamiento.choices,
        default=EstadoEquipamiento.DISPONIBLE,
    )
    stock_disponible: int | None = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=(
            "Cantidad disponible en almacén. Aplica únicamente a ítems sin "
            "número de serie (Ej: Linternas Tácticas por lote)."
        ),
    )
    lote_codigo: str | None = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text="Código de lote de ingreso, aplicable a ítems sin número de serie.",
    )

    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Equipamiento"
        verbose_name_plural = "Equipamiento"
        ordering = ["tipo", "modelo"]
        indexes = [
            models.Index(fields=["estado"]),
            models.Index(fields=["numero_serie"]),
        ]
        constraints = [
            # El número de serie debe ser único DENTRO de cada tipo de equipamiento,
            # no globalmente: una Placa Balística y un Casco pueden compartir
            # numeración (Ej: placa 377 y casco 377 son ítems distintos).
            UniqueConstraint(
                fields=["tipo", "numero_serie"],
                condition=Q(numero_serie__isnull=False),
                name="uq_equipamiento_serie_por_tipo",
            ),
        ]

    def __str__(self) -> str:
        if self.numero_serie:
            return f"{self.tipo.nombre} {self.modelo} - S/N: {self.numero_serie}"
        return f"{self.tipo.nombre} {self.modelo} - Lote: {self.lote_codigo or 's/n'}"
