"""
Modelos de dominio para la gestión de Personal Policial de la Sección OPERADORES ESPECIALES.

Se modela una jerarquía simple: Categoria (agrupación funcional/jerárquica)
y Grado (rango específico dentro de una categoría), asociados al efectivo (Personal).
"""

from __future__ import annotations

from django.db import models
from django.core.validators import RegexValidator
from django.utils import timezone


class Categoria(models.Model):
    """
    Representa la categoría funcional del efectivo policial
    (Ej: Oficial, Sub Oficial, Especialista).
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
        # Solo el nombre del grado (la categoría se muestra aparte en `Categoría`).
        return self.nombre


class Personal(models.Model):
    """
    Representa a un efectivo policial perteneciente a la Sección OPERADORES ESPECIALES,
    sujeto de asignación de armamento y equipamiento táctico.
    """

    class EstadoOperativo(models.TextChoices):
        ACTIVO = "ACTIVO", "Activo"
        INACTIVO = "INACTIVO", "Inactivo"
        DISPONIBILIDAD = "DISPONIBILIDAD", "Disponibilidad"
        RETIRADO = "RETIRADO", "Retirado (baja del sistema)"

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

    password: str = models.CharField(
        max_length=128,
        blank=True,
        default="",
        help_text=(
            "Contraseña de acceso al sistema, almacenada hasheada "
            "con el hasher de contraseñas de Django."
        ),
    )

    telefono: str = models.CharField(
        max_length=20,
        blank=True,
        default="",
        help_text="Teléfono/Celular del efectivo.",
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

    # ── Compatibilidad con DRF (SesionActivaAuthentication) ──
    # El modelo `Personal` actúa como `request.user` en las vistas DRF.
    # `IsAuthenticated` requiere estas dos propiedades; sin ellas toda la
    # API autenticada devuelve 500.
    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False
    
    # ⚖️ CAMPOS PARA EL CONTROL DE REGULARIZACIÓN (7 DÍAS)
    tiene_novedad_pendiente = models.BooleanField(
        default=False, 
        verbose_name="¿Tiene Novedad/Faltante?"
    )
    fecha_inicio_novedad = models.DateTimeField(
        null=True, 
        blank=True, 
        verbose_name="Inicio de Notificación (7 días)"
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


# ======================================================================
# ACTA DE COMPROMISO DE REGULARIZACIÓN
# ======================================================================
class ActaCompromiso(models.Model):
    """
    Acta de compromiso de regularización: documento digital, con firma, por el
    que los efectivos se comprometen a regularizar los equipos faltantes o
    pendientes de devolución dentro de un plazo (7 días por defecto).

    El acta existe en dos formatos al mismo tiempo: en el documento físico que
    firman los efectivos y en la base de datos del sistema (esta tabla), de modo
    que el respaldo digital no se pierde aunque el papel se archive o se extravíe.
    """

    class Estado(models.TextChoices):
        EMITIDA = "EMITIDA", "Emitida"
        CERRADA = "CERRADA", "Cerrada (firmada por todos)"

    codigo = models.CharField(
        max_length=40,
        unique=True,
        help_text="Correlativo del acta, Ej: ACTA-2026-0007.",
    )
    fecha_emision = models.DateTimeField(
        default=timezone.now,
        help_text="Momento en que se generó el acta desde el sistema.",
    )
    plazo_dias = models.PositiveSmallIntegerField(
        default=7,
        help_text="Días otorgados para regularizar desde la emisión.",
    )
    fecha_limite = models.DateField(
        help_text="Fecha límite de compromiso (emisión + plazo_dias).",
    )
    lugar = models.CharField(
        max_length=150,
        blank=True,
        default="Lima",
        help_text="Lugar de emisión del acta.",
    )
    motivo = models.TextField(
        blank=True,
        default="",
        help_text="Cabecera / motivo global de la convocatoria.",
    )
    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.EMITIDA,
    )
    generado_por = models.ForeignKey(
        "Personal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="actas_compromiso_generadas",
        help_text="Usuario que emitió el acta desde el sistema (auditoría).",
    )
    encargado = models.ForeignKey(
        "Personal",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="actas_compromiso_encargadas",
        help_text=(
            "Encargado que constata la falta y concede el plazo. Es quien "
            "figura como 'Emitida por' en el acta y quien la suscribe."
        ),
    )
    encargado_texto = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Identificación del encargado congelada al emitir el acta.",
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_cierre = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Se llena cuando todos los participantes firman.",
    )

    class Meta:
        verbose_name = "Acta de Compromiso"
        verbose_name_plural = "Actas de Compromiso"
        ordering = ["-fecha_emision"]
        indexes = [
            models.Index(fields=["-fecha_emision"]),
            models.Index(fields=["estado"]),
        ]

    def __str__(self) -> str:
        return f"{self.codigo} ({self.fecha_emision:%Y-%m-%d})"

    @property
    def total_participantes(self) -> int:
        return self.participantes.count()

    @property
    def total_firmados(self) -> int:
        return self.participantes.filter(firmado=True).count()

    @property
    def todos_firmaron(self) -> bool:
        return self.total_participantes > 0 and self.total_firmados == self.total_participantes


class ActaCompromisoParticipante(models.Model):
    """
    Cada efectivo obligado a firmar el acta, con el detalle de lo que debe
    regularizar al momento de la emisión.

    Se guardan snapshots (copias congeladas) de los datos y de los equipos
    porque el acta es un documento histórico: si el efectivo regulariza
    después, el acta debe seguir mostrando lo que se exigió en su momento.
    """

    acta = models.ForeignKey(
        ActaCompromiso,
        on_delete=models.CASCADE,
        related_name="participantes",
    )
    personal = models.ForeignKey(
        Personal,
        on_delete=models.PROTECT,
        related_name="participaciones_acta",
    )

    # ── Snapshot de identidad (congelado al emitir el acta) ──
    grado = models.CharField(max_length=60, blank=True, default="")
    cip = models.CharField(max_length=20, blank=True, default="")
    dni = models.CharField(max_length=20, blank=True, default="")
    nombres = models.CharField(max_length=120, blank=True, default="")
    apellidos = models.CharField(max_length=120, blank=True, default="")

    # ── Compromiso (lo que debe) ──
    tiene_novedad = models.BooleanField(
        default=False,
        help_text="Tiene faltante/accesorio pendiente de regularizar.",
    )
    motivo_novedad = models.TextField(
        blank=True,
        default="",
        help_text="Observación del faltante, congelada al emitir el acta.",
    )
    equipos = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "Snapshot de equipos: lista de {tipo, modelo, serie, "
            "afectacion_id, dias_pendientes}."
        ),
    )
    dias_pendientes_max = models.PositiveIntegerField(
        default=0,
        help_text="Días que lleva sin devolución el equipo más antiguo.",
    )

    # ── Firma ──
    firmado = models.BooleanField(default=False)
    firmado_en = models.DateTimeField(null=True, blank=True)
    firmado_por = models.ForeignKey(
        "Personal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="firmas_acta_registradas",
        help_text="Oficial que registró la firma en el sistema.",
    )
    observacion_firma = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "Participante de Acta de Compromiso"
        verbose_name_plural = "Participantes de Acta de Compromiso"
        ordering = ["apellidos", "nombres"]
        constraints = [
            models.UniqueConstraint(
                fields=["acta", "personal"],
                name="uq_participante_por_acta_y_personal",
            ),
        ]

    def __str__(self) -> str:
        marca = "✓" if self.firmado else "✗"
        return f"{marca} {self.cip} {self.apellidos}, {self.nombres}"


# ======================================================================
# BAJAS DE PERSONAL
# ======================================================================
class RetiroPersonal(models.Model):
    """
    Cabecera de una baja de personal (retiro del sistema).

    Registra en un único documento el motivo por el que uno o varios
    efectivos dejan de pertenecer al entorno del SAM DIROPESP (cambio de
    unidad, pase, cese, jubilación, etc.), con el documento sustentatorio
    que ordena la baja. El efectivo NO se elimina físicamente: pasa a
    estado ``RETIRADO`` para conservar la trazabilidad de sus afectaciones,
    servicios y actas históricas.
    """

    class MotivoBaja(models.TextChoices):
        CAMBIO_UNIDAD = "CAMBIO_UNIDAD", "Cambio de unidad"
        PASE = "PASE", "Pase a otra unidad"
        CESE = "CESE", "Cese institucional"
        JUBILACION = "JUBILACION", "Jubilación / Retiro"
        FALLECIMIENTO = "FALLECIMIENTO", "Fallecimiento"
        OTRO = "OTRO", "Otro motivo"

    class TipoDocumento(models.TextChoices):
        ACTA = "ACTA", "Acta"
        RESOLUCION = "RESOLUCION", "Resolución"
        ORDEN = "ORDEN", "Orden"
        OFICIO = "OFICIO", "Oficio"
        GUIA = "GUIA", "Guía de remisión"
        OTRO = "OTRO", "Otro"

    motivo_tipo = models.CharField(
        max_length=20,
        choices=MotivoBaja.choices,
        default=MotivoBaja.CAMBIO_UNIDAD,
        help_text="Causal por la que el efectivo deja el entorno.",
    )
    unidad_destino = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Unidad o dependencia a la que pasa el efectivo (si aplica).",
    )
    documento_tipo = models.CharField(
        max_length=20,
        choices=TipoDocumento.choices,
        default=TipoDocumento.ACTA,
    )
    documento_numero = models.CharField(
        max_length=60,
        help_text="Correlativo del documento que sustenta la baja.",
    )
    documento_fecha = models.DateField(
        help_text="Fecha de emisión del documento sustentatorio.",
    )
    documento_referencia = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Carpeta, folio o enlace donde se archiva el documento.",
    )
    motivo = models.TextField(
        help_text="Sustento de la baja: por qué el efectivo sale del sistema.",
    )
    observaciones = models.TextField(
        blank=True,
        default="",
        help_text="Detalle adicional del retiro (opcional).",
    )
    registrado_por = models.ForeignKey(
        "Personal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="retiros_registrados",
        help_text="Usuario que registró la baja en el sistema (auditoría).",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Baja de Personal"
        verbose_name_plural = "Bajas de Personal"
        ordering = ["-creado_en"]
        indexes = [
            models.Index(fields=["-creado_en"]),
            models.Index(fields=["motivo_tipo"]),
            models.Index(fields=["documento_numero"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_motivo_tipo_display()} - {self.documento_numero}"

class RetiroPersonalItem(models.Model):
    """
    Efectivo incluido en una baja de personal, con snapshot de identidad.

    Se guardan copias congeladas de los datos porque la baja es evidencia
    histórica: si después el efectivo se reincorpora o cambia de grado, el
    documento debe seguir mostrando cómo estaba al momento del retiro.
    """

    retiro = models.ForeignKey(
        RetiroPersonal,
        on_delete=models.CASCADE,
        related_name="items",
    )
    personal = models.ForeignKey(
        Personal,
        on_delete=models.PROTECT,
        related_name="retiros",
    )

    # ── Snapshot de identidad (congelado al registrar la baja) ──
    cip = models.CharField(max_length=20, blank=True, default="")
    dni = models.CharField(max_length=20, blank=True, default="")
    nombres = models.CharField(max_length=120, blank=True, default="")
    apellidos = models.CharField(max_length=120, blank=True, default="")
    grado = models.CharField(max_length=80, blank=True, default="")
    categoria = models.CharField(max_length=80, blank=True, default="")

    estado_anterior = models.CharField(max_length=20, blank=True, default="")
    estado_nuevo = models.CharField(max_length=20, blank=True, default="")
    tenia_afectaciones = models.BooleanField(
        default=False,
        help_text="El efectivo tenía equipos afectados al momento de la baja.",
    )
    tenia_novedad = models.BooleanField(
        default=False,
        help_text="El efectivo tenía una novedad/faltante pendiente al retirarse.",
    )
    observacion = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "Efectivo dado de baja"
        verbose_name_plural = "Efectivos dados de baja"
        ordering = ["apellidos", "nombres"]
        constraints = [
            models.UniqueConstraint(
                fields=["retiro", "personal"],
                name="uq_retiro_personal_unico",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cip} {self.apellidos}, {self.nombres}"
