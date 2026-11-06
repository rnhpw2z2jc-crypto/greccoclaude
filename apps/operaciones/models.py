"""Modelos de dominio para el módulo de OPERACIONES (SIGARM).

Módulo Nuevo: Servicio Diario, Comisión, Movimiento de Equipo e
Internamiento. La ``Afectacion`` existente NO se modifica; se convierte
en el "título" bajo el cual ocurren múltiples ``MovimientoEquipo``.
"""

from __future__ import annotations

from django.db import models
from django.db.models import Q, CheckConstraint, UniqueConstraint


# ─────────────────────────────────────────────────────────────
# Catálogos
# ─────────────────────────────────────────────────────────────

class TipoServicio(models.Model):
    """PATRULLAJE, OPERATIVO, SEGURIDAD, OTROS"""

    nombre = models.CharField(max_length=50, unique=True)
    descripcion = models.TextField(blank=True)

    class Meta:
        verbose_name = "Tipo de Servicio"
        verbose_name_plural = "Tipos de Servicio"
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class GrupoOperativo(models.Model):
    """ALFA, BRAVO"""

    nombre = models.CharField(max_length=20, unique=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Grupo Operativo"
        verbose_name_plural = "Grupos Operativos"
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


# ─────────────────────────────────────────────────────────────
# Servicio Diario
# ─────────────────────────────────────────────────────────────

class ServicioDiario(models.Model):
    class Estado(models.TextChoices):
        ABIERTO = "ABIERTO", "Abierto"
        EN_CURSO = "EN_CURSO", "En curso"
        CERRADO = "CERRADO", "Cerrado"
        CERRADO_OBSERVADO = "CERRADO_OBSERVADO", "Cerrado con observaciones"

    class Turno(models.TextChoices):
        DIA = "DIA", "Día"
        NOCHE = "NOCHE", "Noche"

    fecha = models.DateField(db_index=True)
    grupo = models.ForeignKey(GrupoOperativo, on_delete=models.PROTECT)
    turno = models.CharField(max_length=10, choices=Turno.choices, db_index=True)
    tipo_servicio = models.ForeignKey(TipoServicio, on_delete=models.PROTECT)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.ABIERTO, db_index=True)

    abierto_por = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT, related_name="servicios_abiertos"
    )
    cerrado_por = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT,
        related_name="servicios_cerrados", null=True, blank=True
    )
    autorizado_por = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT, related_name="servicios_autorizados"
    )

    fecha_apertura = models.DateTimeField(auto_now_add=True)
    fecha_cierre = models.DateTimeField(null=True, blank=True)

    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = "Servicio Diario"
        verbose_name_plural = "Servicios Diarios"
        ordering = ["-fecha", "-fecha_apertura"]
        indexes = [
            models.Index(fields=["fecha", "grupo", "turno"]),
            models.Index(fields=["estado"]),
        ]
        constraints = [
            UniqueConstraint(
                fields=["fecha", "grupo", "turno"],
                name="un_servicio_por_fecha_grupo_turno",
            ),
        ]

    def __str__(self) -> str:
        return f"Servicio {self.fecha} - {self.grupo} - {self.turno}"


# ─────────────────────────────────────────────────────────────
# Comisión
# ─────────────────────────────────────────────────────────────

class ComisionServicio(models.Model):
    class Estado(models.TextChoices):
        PLANIFICADA = "PLANIFICADA", "Planificada"
        EN_CURSO = "EN_CURSO", "En curso"
        FINALIZADA = "FINALIZADA", "Finalizada"
        CANCELADA = "CANCELADA", "Cancelada"

    codigo = models.CharField(max_length=30, unique=True)
    destino = models.CharField(max_length=200)
    departamento = models.CharField(max_length=50)
    provincia = models.CharField(max_length=100, blank=True)

    fecha_inicio = models.DateField(db_index=True)
    fecha_fin_prevista = models.DateField(null=True, blank=True)
    fecha_fin_real = models.DateField(null=True, blank=True)

    motivo = models.TextField()
    responsable = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT, related_name="comisiones_responsable"
    )
    autorizado_por = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT, related_name="comisiones_autorizadas"
    )
    documento_autorizacion = models.CharField(max_length=100, blank=True)

    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PLANIFICADA, db_index=True)

    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_inicio_real = models.DateTimeField(null=True, blank=True)
    fecha_cierre = models.DateTimeField(null=True, blank=True)

    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = "Comisión de Servicio"
        verbose_name_plural = "Comisiones de Servicio"
        ordering = ["-fecha_inicio"]

    def __str__(self) -> str:
        return f"{self.codigo} - {self.destino}"


# ─────────────────────────────────────────────────────────────
# Movimiento de Equipo (compartido entre Servicio y Comisión)
# ─────────────────────────────────────────────────────────────

class MovimientoEquipo(models.Model):
    class Origen(models.TextChoices):
        AFECTADO = "AFECTADO", "Afectado"
        NO_AFECTADO = "NO_AFECTADO", "No afectado"
        EXCEPCION = "EXCEPCION", "Excepción"

    class EstadoSalida(models.TextChoices):
        EN_SERVICIO = "EN_SERVICIO", "En servicio"
        RETORNADO_OK = "RETORNADO_OK", "Retornado OK"
        RETORNADO_OBSERVADO = "RETORNADO_OBSERVADO", "Retornado con observaciones"
        NO_RETORNO = "NO_RETORNO", "No retornó"
        EXTRAVIADO = "EXTRAVIADO", "Extraviado"

    class EstadoBien(models.TextChoices):
        BUENO = "BUENO", "Bueno"
        REGULAR = "REGULAR", "Regular"
        DANADO = "DANADO", "Dañado"
        INCOMPLETO = "INCOMPLETO", "Incompleto"

    # Contexto: exactamente uno de los dos debe estar presente
    servicio_diario = models.ForeignKey(
        ServicioDiario, on_delete=models.CASCADE,
        related_name="movimientos", null=True, blank=True
    )
    comision = models.ForeignKey(
        ComisionServicio, on_delete=models.CASCADE,
        related_name="movimientos", null=True, blank=True
    )

    # Datos del movimiento
    personal = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT, related_name="movimientos_equipo"
    )
    equipamiento = models.ForeignKey(
        "armamento.Equipamiento", on_delete=models.PROTECT, related_name="movimientos"
    )
    afectacion = models.ForeignKey(
        "afectaciones.Afectacion", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="movimientos"
    )

    origen = models.CharField(max_length=20, choices=Origen.choices, default=Origen.AFECTADO)
    motivo_excepcion = models.TextField(blank=True)
    autorizado_por = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT, related_name="movimientos_autorizados"
    )

    hora_salida = models.DateTimeField(db_index=True)
    hora_retorno_prevista = models.DateTimeField()
    hora_retorno_real = models.DateTimeField(null=True, blank=True)

    estado_salida = models.CharField(
        max_length=25, choices=EstadoSalida.choices, default=EstadoSalida.EN_SERVICIO, db_index=True
    )
    estado_bien = models.CharField(
        max_length=15, choices=EstadoBien.choices, null=True, blank=True
    )
    verificado_por = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT,
        related_name="movimientos_verificados", null=True, blank=True
    )
    observaciones_retorno = models.TextField(blank=True)

    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_modificacion = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Movimiento de Equipo"
        verbose_name_plural = "Movimientos de Equipo"
        ordering = ["-hora_salida"]
        indexes = [
            models.Index(fields=["equipamiento", "estado_salida"]),
            models.Index(fields=["personal", "estado_salida"]),
            models.Index(fields=["servicio_diario"]),
            models.Index(fields=["comision"]),
        ]
        constraints = [
            CheckConstraint(
                condition=(
                    Q(servicio_diario__isnull=False, comision__isnull=True) |
                    Q(servicio_diario__isnull=True, comision__isnull=False)
                ),
                name="movimiento_un_solo_contexto",
            ),
            UniqueConstraint(
                fields=["equipamiento"],
                condition=Q(estado_salida="EN_SERVICIO"),
                name="un_equipo_solo_en_un_movimiento_activo",
            ),
        ]

    def __str__(self) -> str:
        ctx = self.servicio_diario or self.comision
        return f"{self.equipamiento} → {self.personal} ({ctx})"


# ─────────────────────────────────────────────────────────────
# Internamiento
# ─────────────────────────────────────────────────────────────

class InternamientoEquipo(models.Model):
    class Tipo(models.TextChoices):
        INGRESO_TALLER = "INGRESO_TALLER", "Ingreso a taller"
        MANTENIMIENTO = "MANTENIMIENTO", "Mantenimiento"
        CUSTODIA_JUDICIAL = "CUSTODIA_JUDICIAL", "Custodia judicial"
        INCAUTACION = "INCAUTACION", "Incautación"
        BAJA_TEMPORAL = "BAJA_TEMPORAL", "Baja temporal"
        DEVOLUCION_COMISION = "DEVOLUCION_COMISION", "Devolución de comisión"
        DEVOLUCION_SERVICIO = "DEVOLUCION_SERVICIO", "Devolución de servicio"

    class Origen(models.TextChoices):
        SERVICIO_DIARIO = "SERVICIO_DIARIO", "Servicio Diario"
        COMISION = "COMISION", "Comisión"
        NOVEDAD_ADMIN = "NOVEDAD_ADMIN", "Novedad administrativa"
        MANTENIMIENTO = "MANTENIMIENTO", "Mantenimiento"

    class Estado(models.TextChoices):
        INTERNADO = "INTERNADO", "Internado"
        REINGRESADO = "REINGRESADO", "Reingresado"
        BAJA_DEFINITIVA = "BAJA_DEFINITIVA", "Baja definitiva"

    equipamiento = models.ForeignKey(
        "armamento.Equipamiento", on_delete=models.PROTECT, related_name="internamientos"
    )
    tipo = models.CharField(max_length=30, choices=Tipo.choices)
    origen_internamiento = models.CharField(max_length=20, choices=Origen.choices)

    servicio_diario_ref = models.ForeignKey(
        ServicioDiario, on_delete=models.SET_NULL, null=True, blank=True
    )
    comision_ref = models.ForeignKey(
        ComisionServicio, on_delete=models.SET_NULL, null=True, blank=True
    )

    motivo = models.TextField()
    fecha_ingreso = models.DateField(db_index=True)
    fecha_egreso_prevista = models.DateField(null=True, blank=True)
    fecha_egreso_real = models.DateField(null=True, blank=True)

    responsable_recepcion = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT, related_name="internamientos_recibidos"
    )
    documento_sustento = models.FileField(upload_to="internamientos/", blank=True)

    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.INTERNADO, db_index=True)
    observaciones = models.TextField(blank=True)

    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Internamiento de Equipo"
        verbose_name_plural = "Internamientos de Equipo"
        ordering = ["-fecha_ingreso"]
        indexes = [
            models.Index(fields=["equipamiento", "estado"]),
        ]

    def __str__(self) -> str:
        return f"{self.equipamiento} - {self.get_tipo_display()} ({self.estado})"


# ─────────────────────────────────────────────────────────────
# Novedad / Faltante detectado en el internamiento
# ─────────────────────────────────────────────────────────────

class NovedadInternamiento(models.Model):
    """
    Faltante de equipo, accesorio o munición atribuido a un efectivo.

    Nace en dos escenarios, ambos terminan en el mismo circuito (pantalla de
    Novedades, acta de compromiso y control de 7 días):

    1. Revisión al internar un equipo: el área técnica detecta que falta
       munición, un accesorio, o que el accesorio recibido NO corresponde.
       En ese caso queda enlazado al `internamiento`.
    2. Registro manual desde la plataforma (control diario): un caso aislado
       reportado sin que medie un internamiento; ahí `internamiento` es nulo.
    """

    class TipoFaltante(models.TextChoices):
        MUNICION = "MUNICION", "Munición"
        ACCESORIO = "ACCESORIO", "Accesorio faltante"
        ACCESORIO_DISTINTO = "ACCESORIO_DISTINTO", "Accesorio distinto al establecido"
        EQUIPO = "EQUIPO", "Equipo incompleto"
        DOCUMENTACION = "DOCUMENTACION", "Documentación"
        ESTADO_MAL = "ESTADO_MAL", "Mal estado / defecto"
        OTRO = "OTRO", "Otro"

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de regularizar"
        REGULARIZADO = "REGULARIZADO", "Regularizado"
        ANULADO = "ANULADO", "Anulado"

    internamiento = models.ForeignKey(
        InternamientoEquipo, on_delete=models.CASCADE, related_name="novedades",
        null=True, blank=True,
        help_text="Internamiento que la originó. Nulo si se registró manualmente.",
    )
    equipamiento = models.ForeignKey(
        "armamento.Equipamiento", on_delete=models.PROTECT,
        related_name="novedades_internamiento",
        null=True, blank=True,
        help_text="Equipo específico al que pertenece el faltante. Opcional.",
    )
    personal = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT,
        related_name="novedades_internamiento",
        help_text="Efectivo a quien se le constata el faltante.",
    )
    afectacion = models.ForeignKey(
        "afectaciones.Afectacion", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="novedades_internamiento",
        help_text="Afectación activa desde la que se entregó el equipo al internar.",
    )

    tipo = models.CharField(max_length=25, choices=TipoFaltante.choices, db_index=True)
    descripcion = models.CharField(
        max_length=200,
        help_text="Qué falta o qué no corresponde (texto libre).",
    )
    cantidad = models.PositiveIntegerField(default=1)

    detectado_por = models.ForeignKey(
        "personal.Personal", on_delete=models.PROTECT,
        related_name="novedades_detectadas",
        help_text="Oficial que constata la falta al internar.",
    )
    fecha_deteccion = models.DateTimeField(auto_now_add=True, db_index=True)

    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True
    )
    fecha_regularizacion = models.DateTimeField(null=True, blank=True)
    observaciones = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Novedad de Internamiento"
        verbose_name_plural = "Novedades de Internamiento"
        ordering = ["-fecha_deteccion", "-id"]
        indexes = [
            models.Index(fields=["personal", "estado"]),
            models.Index(fields=["equipamiento", "estado"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()}: {self.descripcion} ({self.personal.cip})"