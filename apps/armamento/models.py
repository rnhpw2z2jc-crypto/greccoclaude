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

from django.conf import settings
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


class MovimientoInventario(models.Model):
    """
    Cabecera de un movimiento de ALTAS/BAJAS del inventario.

    Cada movimiento respalda uno o varios ítems (``MovimientoInventarioItem``)
    con un único motivo y un único documento sustentatorio, de modo que el
    alta o baja pueda registrarse en bloque cuando el cambio es significativo
    o de forma individual cuando el caso lo amerita.

    Este modelo NO reemplaza a ``MovimientoEquipo`` (operaciones): aquel
    describe la custodia diaria de un equipo afectado; este registra la
    variación del patrimonio del almacén (ingreso/egreso definitivo).
    """

    class Tipo(models.TextChoices):
        ALTA = "ALTA", "Alta"
        BAJA = "BAJA", "Baja"

    class TipoDocumento(models.TextChoices):
        ACTA = "ACTA", "Acta"
        RESOLUCION = "RESOLUCION", "Resolución"
        ORDEN = "ORDEN", "Orden"
        OFICIO = "OFICIO", "Oficio"
        GUIA = "GUIA", "Guía de remisión"
        OTRO = "OTRO", "Otro"

    tipo: str = models.CharField(
        max_length=10,
        choices=Tipo.choices,
        db_index=True,
        help_text="ALTA = ingreso de material; BAJA = egreso definitivo del inventario.",
    )
    motivo: str = models.TextField(
        help_text="Motivo por el cual el material ingresa o sale del inventario.",
    )
    documento_tipo: str = models.CharField(
        max_length=20,
        choices=TipoDocumento.choices,
        default=TipoDocumento.ACTA,
        help_text="Tipo de documento que sustenta el movimiento.",
    )
    documento_numero: str = models.CharField(
        max_length=100,
        help_text="Número o código del documento sustentatorio (Ej: ACTA-2026-0003).",
    )
    documento_fecha = models.DateField(
        help_text="Fecha de emisión del documento sustentatorio.",
    )
    documento_referencia: str = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text=(
            "Ubicación o enlace del documento digitalizado (ej. carpeta compartida, "
            "URL). Opcional: el sistema no almacena archivos."
        ),
    )
    observaciones: str = models.TextField(blank=True, default="")

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movimientos_inventario",
        help_text="Usuario que registró el movimiento (ADMIN o ARMERO).",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Movimiento de Inventario"
        verbose_name_plural = "Movimientos de Inventario (Altas/Bajas)"
        ordering = ["-creado_en", "-id"]
        indexes = [
            models.Index(fields=["tipo", "creado_en"]),
            models.Index(fields=["documento_numero"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} {self.documento_numero} ({self.creado_en:%Y-%m-%d})"

    @property
    def total_unidades(self) -> int:
        """Suma de unidades afectadas por el movimiento."""
        return sum(item.cantidad for item in self.items.all())


class MovimientoInventarioItem(models.Model):
    """
    Detalle de un movimiento de ALTAS/BAJAS.

    Guarda una copia de los datos del equipo (tipo, modelo, marca, serie y
    lote) al momento del movimiento, para que el histórico conserve valor
    probatorio aunque después se editen los metadatos del registro vivo.
    """

    movimiento = models.ForeignKey(
        MovimientoInventario,
        on_delete=models.CASCADE,
        related_name="items",
    )
    equipamiento = models.ForeignKey(
        Equipamiento,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movimientos_inventario",
        help_text="Registro vivo del inventario afectado por el movimiento.",
    )

    # Copia histórica (snapshot) de los datos del equipo.
    tipo_nombre: str = models.CharField(max_length=100)
    modelo: str = models.CharField(max_length=100, blank=True, default="")
    marca: str = models.CharField(max_length=100, blank=True, default="")
    numero_serie: str = models.CharField(max_length=100, blank=True, default="")
    lote_codigo: str = models.CharField(max_length=50, blank=True, default="")

    cantidad: int = models.PositiveIntegerField(
        default=1,
        help_text="Unidades del ítem afectadas (1 para ítems con número de serie).",
    )
    estado_anterior: str = models.CharField(max_length=20, blank=True, default="")
    estado_nuevo: str = models.CharField(max_length=20, blank=True, default="")

    class Meta:
        verbose_name = "Ítem de Movimiento de Inventario"
        verbose_name_plural = "Ítems de Movimiento de Inventario"
        ordering = ["id"]

    def __str__(self) -> str:
        etiqueta = self.numero_serie or self.lote_codigo or self.modelo
        return f"{self.get_movimiento_display()} {self.tipo_nombre} {etiqueta}"

    def get_movimiento_display(self) -> str:
        return self.movimiento.get_tipo_display() if self.movimiento_id else ""
