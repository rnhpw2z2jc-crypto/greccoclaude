"""
Modelos de dominio para la gestión de Personal Policial del Batallón GRECCO.

Se modela una jerarquía simple: Categoria (agrupación funcional/jerárquica)
y Grado (rango específico dentro de una categoría), asociados al efectivo (Personal).
"""

from __future__ import annotations

from django.db import models
from django.core.validators import RegexValidator


class Categoria(models.Model):
    """
    Representa la categoría funcional del efectivo policial
    (Ej: Oficial, Sub Oficial, Especialista GRECCO).
    """

    nombre: str = models.CharField(
        max_length=80,
        unique=True,
        help_text="Nombre de la categoría funcional (Ej: Oficial, Sub Oficial).",
    )
    descripcion: str = models.CharField(max_length=255, blank=True, default="")
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class Grado(models.Model):
    """
    Representa el grado jerárquico específico dentro de una Categoria.
    (Ej: General, Coronel, Comandante, SO1, SO2, etc.)
    """

    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="grados",
        help_text="Categoría funcional a la que pertenece el grado.",
    )
    nombre: str = models.CharField(max_length=80)
    orden_jerarquico: int = models.PositiveSmallIntegerField(
        default=0,
        help_text="Permite ordenar los grados de mayor a menor jerarquía.",
    )

    class Meta:
        verbose_name = "Grado"
        verbose_name_plural = "Grados"
        unique_together = ("categoria", "nombre")
        ordering = ["categoria", "orden_jerarquico"]

    def __str__(self) -> str:
        return f"{self.nombre} ({self.categoria.nombre})"


class Personal(models.Model):
    """
    Representa a un efectivo policial perteneciente al Batallón GRECCO,
    sujeto de asignación de armamento y equipamiento táctico.
    """

    class EstadoOperativo(models.TextChoices):
        ACTIVO = "ACTIVO", "Activo"
        INACTIVO = "INACTIVO", "Inactivo"
        DISPONIBILIDAD = "DISPONIBILIDAD", "Disponibilidad"

    cip_validator = RegexValidator(
        regex=r"^\d{6,9}$",
        message="El CIP debe contener entre 6 y 9 dígitos numéricos.",
    )
    dni_validator = RegexValidator(
        regex=r"^\d{8}$",
        message="El DNI debe contener exactamente 8 dígitos numéricos.",
    )

    cip: str = models.CharField(
        max_length=9,
        unique=True,
        validators=[cip_validator],
        help_text="Código de Identificación Policial. Identificador único institucional.",
    )
    dni: str = models.CharField(
        max_length=8,
        unique=True,
        validators=[dni_validator],
        help_text="Documento Nacional de Identidad del efectivo.",
    )
    nombres: str = models.CharField(max_length=150)
    apellidos: str = models.CharField(max_length=150)

    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, related_name="personal"
    )
    grado = models.ForeignKey(
        Grado, on_delete=models.PROTECT, related_name="personal"
    )

    estado: str = models.CharField(
        max_length=20,
        choices=EstadoOperativo.choices,
        default=EstadoOperativo.ACTIVO,
        help_text="Estado operativo actual del efectivo.",
    )

    huella_digital_id: str | None = models.CharField(
        max_length=256,
        null=True,
        blank=True,
        unique=True,
        help_text=(
            "Hash/identificador simulado de la huella digital biométrica, "
            "utilizado en la FASE 2 (Autenticación y Biometría)."
        ),
    )

    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Personal"
        verbose_name_plural = "Personal"
        ordering = ["apellidos", "nombres"]
        indexes = [
            models.Index(fields=["cip"]),
            models.Index(fields=["dni"]),
            models.Index(fields=["estado"]),
        ]

    def __str__(self) -> str:
        return f"{self.grado} {self.apellidos}, {self.nombres} (CIP: {self.cip})"
    
    # ⚖️ CAMPOS NUEVOS PARA EL CONTROL DE LAS 72 HORAS
    tiene_novedad_pendiente = models.BooleanField(
        default=False, 
        verbose_name="¿Tiene Novedad/Faltante?"
    )
    fecha_inicio_novedad = models.DateTimeField(
        null=True, 
        blank=True, 
        verbose_name="Inicio de Notificación (72h)"
    )

    # 👥 CONTROL DE TURNOS Y GRUPOS DE SERVICIO
    OPCIONES_GRUPO = [
        ('ALFA', 'Grupo ALFA'),
        ('BRAVO', 'Grupo BRAVO'),
    ]
    
    grupo_servicio = models.CharField(
        max_length=10,
        choices=OPCIONES_GRUPO,
        default='ALFA',
        verbose_name="Grupo de Servicio"
    )
