"""Serializers de la aplicación `operaciones` (SIGARM)."""

from __future__ import annotations

from rest_framework import serializers

from apps.operaciones.models import (
    ComisionServicio,
    GrupoOperativo,
    InternamientoEquipo,
    MovimientoEquipo,
    NovedadInternamiento,
    ServicioDiario,
    TipoServicio,
)


# ======================================================================
# Catálogos
# ======================================================================
class TipoServicioSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoServicio
        fields = ["id", "nombre", "descripcion"]


class GrupoOperativoSerializer(serializers.ModelSerializer):
    class Meta:
        model = GrupoOperativo
        fields = ["id", "nombre", "activo"]


# ======================================================================
# Movimientos
# ======================================================================
class MovimientoEquipoSerializer(serializers.ModelSerializer):
    personal_cip = serializers.CharField(source="personal.cip", read_only=True)
    personal_nombre = serializers.SerializerMethodField()
    equipamiento_descripcion = serializers.SerializerMethodField()
    equipamiento_tipo = serializers.CharField(source="equipamiento.tipo.nombre", read_only=True)
    afectacion_id_ct = serializers.IntegerField(source="afectacion_id", read_only=True)

    estado_salida_label = serializers.CharField(source="get_estado_salida_display", read_only=True)
    estado_bien_label = serializers.CharField(source="get_estado_bien_display", read_only=True, default=None)

    class Meta:
        model = MovimientoEquipo
        fields = [
            "id", "servicio_diario", "comision", "personal", "personal_cip", "personal_nombre",
            "equipamiento", "equipamiento_descripcion", "equipamiento_tipo", "afectacion",
            "afectacion_id_ct", "origen", "motivo_excepcion", "autorizado_por",
            "hora_salida", "hora_retorno_prevista", "hora_retorno_real",
            "estado_salida", "estado_salida_label", "estado_bien", "estado_bien_label",
            "verificado_por", "observaciones_retorno", "fecha_creacion",
        ]
        read_only_fields = ["id", "fecha_creacion", "fecha_modificacion"]

    def get_personal_nombre(self, obj: MovimientoEquipo) -> str:
        return f"{obj.personal.apellidos}, {obj.personal.nombres}"

    def get_equipamiento_descripcion(self, obj: MovimientoEquipo) -> str:
        return str(obj.equipamiento)


# ======================================================================
# Servicio Diario
# ======================================================================
class ServicioDiarioSerializer(serializers.ModelSerializer):
    grupo_nombre = serializers.CharField(source="grupo.nombre", read_only=True)
    tipo_servicio_nombre = serializers.CharField(source="tipo_servicio.nombre", read_only=True)
    abierto_por_cip = serializers.CharField(source="abierto_por.cip", read_only=True, default=None)
    abierto_por_nombre = serializers.SerializerMethodField()
    autorizado_por_cip = serializers.CharField(
        source="autorizado_por.cip", read_only=True, default=None
    )
    movimientos = MovimientoEquipoSerializer(many=True, read_only=True)

    class Meta:
        model = ServicioDiario
        fields = [
            "id", "fecha", "grupo", "grupo_nombre", "turno", "tipo_servicio",
            "tipo_servicio_nombre", "estado", "abierto_por", "abierto_por_cip",
            "abierto_por_nombre", "cerrado_por", "autorizado_por", "autorizado_por_cip",
            "fecha_apertura", "fecha_cierre", "observaciones", "movimientos",
        ]
        read_only_fields = ["id", "estado", "fecha_apertura", "fecha_cierre", "movimientos"]

    def get_abierto_por_nombre(self, obj: ServicioDiario) -> str:
        return f"{obj.abierto_por.apellidos}, {obj.abierto_por.nombres}"


class MovimientoInputDTOSerializer(serializers.Serializer):
    """Entrada de un movimiento dentro de una carga (servicio/comisión)."""

    personal_id = serializers.IntegerField()
    equipamiento_id = serializers.IntegerField()
    afectacion_id = serializers.IntegerField(required=False, allow_null=True)
    origen = serializers.ChoiceField(
        choices=MovimientoEquipo.Origen.choices,
        default=MovimientoEquipo.Origen.AFECTADO,
    )
    motivo_excepcion = serializers.CharField(required=False, allow_blank=True, default="")
    hora_salida = serializers.DateTimeField(required=False, allow_null=True)
    hora_retorno_prevista = serializers.DateTimeField(required=False, allow_null=True)


class AbrirServicioInputSerializer(serializers.Serializer):
    """Entrada para abrir un servicio diario con sus movimientos."""

    fecha = serializers.DateField(required=False, allow_null=True)
    grupo = serializers.CharField(default="ALFA")
    turno = serializers.ChoiceField(choices=ServicioDiario.Turno.choices, default=ServicioDiario.Turno.DIA)
    tipo_servicio_id = serializers.IntegerField(required=False, allow_null=True)
    abierto_por_id = serializers.IntegerField()
    autorizado_por_id = serializers.IntegerField()
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")
    movimientos = MovimientoInputDTOSerializer(many=True, required=False, default=[])


class CerrarServicioInputItem(serializers.Serializer):
    """Retorno individual de equipo al cerrar un servicio."""

    estado = serializers.ChoiceField(choices=MovimientoEquipo.EstadoSalida.choices)
    estado_bien = serializers.ChoiceField(choices=MovimientoEquipo.EstadoBien.choices, required=False, allow_null=True)
    obs = serializers.CharField(required=False, allow_blank=True, default="")
    hora_retorno_real = serializers.DateTimeField(required=False, allow_null=True)


class CerrarServicioInputSerializer(serializers.Serializer):
    """Entrada para cerrar un servicio: {movimiento_id: {estado, estado_bien, obs}}."""

    cerrado_por_id = serializers.IntegerField()
    estados_retorno = serializers.DictField(
        child=CerrarServicioInputItem(),
        required=False,
        default=dict,
    )


class AgregarEquipoInputSerializer(serializers.Serializer):
    """Entrada para agregar equipos/refuerzos durante un servicio o comisión."""

    movimientos = MovimientoInputDTOSerializer(many=True)
    autorizado_por_id = serializers.IntegerField()


class RetornoMovimientoInputSerializer(serializers.Serializer):
    """Entrada del retorno individual de un movimiento."""

    estado = serializers.ChoiceField(choices=MovimientoEquipo.EstadoSalida.choices)
    estado_bien = serializers.ChoiceField(choices=MovimientoEquipo.EstadoBien.choices, required=False, allow_null=True)
    obs = serializers.CharField(required=False, allow_blank=True, default="")
    hora_retorno_real = serializers.DateTimeField(required=False, allow_null=True)


# ======================================================================
# Comisión
# ======================================================================
class ComisionServicioSerializer(serializers.ModelSerializer):
    responsable_cip = serializers.CharField(source="responsable.cip", read_only=True, default=None)
    responsable_nombre = serializers.SerializerMethodField()
    autorizado_por_cip = serializers.CharField(
        source="autorizado_por.cip", read_only=True, default=None
    )
    movimientos = MovimientoEquipoSerializer(many=True, read_only=True)

    class Meta:
        model = ComisionServicio
        fields = [
            "id", "codigo", "destino", "departamento", "provincia",
            "fecha_inicio", "fecha_fin_prevista", "fecha_fin_real", "motivo",
            "responsable", "responsable_cip", "responsable_nombre", "autorizado_por",
            "autorizado_por_cip", "documento_autorizacion", "estado",
            "fecha_creacion", "fecha_inicio_real", "fecha_cierre",
            "observaciones", "movimientos",
        ]
        read_only_fields = [
            "id", "fecha_creacion", "fecha_inicio_real", "fecha_cierre", "fecha_fin_real",
            "estado", "movimientos",
        ]

    def get_responsable_nombre(self, obj: ComisionServicio) -> str:
        return f"{obj.responsable.apellidos}, {obj.responsable.nombres}"


class ComisionInputSerializer(serializers.ModelSerializer):
    """Creación/edición de una comisión (estado PLANIFICADA)."""

    class Meta:
        model = ComisionServicio
        fields = [
            "codigo", "destino", "departamento", "provincia", "fecha_inicio",
            "fecha_fin_prevista", "motivo", "responsable", "autorizado_por",
            "documento_autorizacion", "observaciones",
        ]


class IniciarComisionInputSerializer(serializers.Serializer):
    """Entrada para iniciar una comisión planificada."""

    autorizado_por_id = serializers.IntegerField()
    movimientos = MovimientoInputDTOSerializer(many=True, required=False, default=[])


class FinalizarComisionInputSerializer(serializers.Serializer):
    """Entrada para finalizar una comisión."""

    usuario_id = serializers.IntegerField()
    estados_retorno = serializers.DictField(
        child=CerrarServicioInputItem(),
        required=False,
        default=dict,
    )


class CancelarComisionInputSerializer(serializers.Serializer):
    usuario_id = serializers.IntegerField()
    motivo = serializers.CharField(required=False, allow_blank=True, default="")


class RelevarPersonalInputSerializer(serializers.Serializer):
    nuevo_personal_id = serializers.IntegerField()
    usuario_id = serializers.IntegerField()


# ======================================================================
# Internamiento
# ======================================================================
class NovedadInternamientoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    personal_cip = serializers.CharField(source="personal.cip", read_only=True)
    personal_nombre = serializers.SerializerMethodField()
    detectado_por_cip = serializers.CharField(
        source="detectado_por.cip", read_only=True, default=None
    )
    equipamiento_descripcion = serializers.SerializerMethodField()

    class Meta:
        model = NovedadInternamiento
        fields = [
            "id", "internamiento", "equipamiento", "equipamiento_descripcion",
            "personal", "personal_cip", "personal_nombre", "afectacion",
            "tipo", "tipo_label", "descripcion", "cantidad",
            "detectado_por", "detectado_por_cip", "fecha_deteccion",
            "estado", "estado_label", "fecha_regularizacion", "observaciones",
        ]
        read_only_fields = ["id", "fecha_deteccion", "estado", "fecha_regularizacion"]

    def get_personal_nombre(self, obj: NovedadInternamiento) -> str:
        return f"{obj.personal.apellidos}, {obj.personal.nombres}"

    def get_equipamiento_descripcion(self, obj: NovedadInternamiento) -> str:
        return str(obj.equipamiento) if obj.equipamiento else ""


class InternamientoEquipoSerializer(serializers.ModelSerializer):
    equipamiento_descripcion = serializers.SerializerMethodField()
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    responsable_cip = serializers.CharField(
        source="responsable_recepcion.cip", read_only=True, default=None
    )
    novedades = NovedadInternamientoSerializer(many=True, read_only=True)
    total_novedades_pendientes = serializers.SerializerMethodField()

    class Meta:
        model = InternamientoEquipo
        fields = [
            "id", "equipamiento", "equipamiento_descripcion", "tipo", "tipo_label",
            "origen_internamiento", "servicio_diario_ref", "comision_ref", "motivo",
            "fecha_ingreso", "fecha_egreso_prevista", "fecha_egreso_real",
            "responsable_recepcion", "responsable_cip", "documento_sustento",
            "estado", "estado_label", "observaciones", "fecha_creacion",
            "novedades", "total_novedades_pendientes",
        ]
        read_only_fields = ["id", "estado", "fecha_creacion", "fecha_egreso_real"]

    def get_equipamiento_descripcion(self, obj: InternamientoEquipo) -> str:
        return str(obj.equipamiento)

    def get_total_novedades_pendientes(self, obj: InternamientoEquipo) -> int:
        return sum(1 for n in obj.novedades.all() if n.estado == NovedadInternamiento.Estado.PENDIENTE)


class NovedadInternamientoInputSerializer(serializers.Serializer):
    """Un faltante detectado al internar."""

    tipo = serializers.ChoiceField(choices=NovedadInternamiento.TipoFaltante.choices)
    # allow_blank: el formulario deja una fila vacía de más para agregar otra sin
    # fricción; `validate_novedades` la descarta en vez de devolver un error 400.
    descripcion = serializers.CharField(max_length=200, allow_blank=True)
    cantidad = serializers.IntegerField(required=False, min_value=1, default=1)
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class InternamientoInputSerializer(serializers.Serializer):
    equipamiento_id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=InternamientoEquipo.Tipo.choices)
    origen_internamiento = serializers.ChoiceField(choices=InternamientoEquipo.Origen.choices)
    motivo = serializers.CharField()
    responsable_id = serializers.IntegerField()
    fecha_ingreso = serializers.DateField(required=False, allow_null=True)
    fecha_egreso_prevista = serializers.DateField(required=False, allow_null=True)
    servicio_diario_id = serializers.IntegerField(required=False, allow_null=True)
    comision_id = serializers.IntegerField(required=False, allow_null=True)
    novedades = NovedadInternamientoInputSerializer(many=True, required=False, default=list)

    def validate_novedades(self, value):
        # Descartar filas vacías: el frontend deja una fila en blanco de más
        # para poder agregar otra sin fricción.
        return [
            n for n in value
            if (n.get("descripcion") or "").strip()
            or (n.get("observaciones") or "").strip()
        ]


class NovedadRegularizarInputSerializer(serializers.Serializer):
    """Cierre de un faltante. El id va en el cuerpo, no en la ruta."""

    novedad_id = serializers.IntegerField()
    usuario_id = serializers.IntegerField()


class RegistrarNovedadManualInputSerializer(serializers.Serializer):
    """
    Registro manual de una novedad/faltante desde la plataforma (control diario).

    A diferencia del registro por internamiento, aquí el equipo es opcional:
    hay novedades (documentación, mal estado, etc.) que no se atan a un equipo
    específico.
    """

    personal_id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=NovedadInternamiento.TipoFaltante.choices)
    descripcion = serializers.CharField(max_length=200)
    cantidad = serializers.IntegerField(required=False, min_value=1, default=1)
    equipamiento_id = serializers.IntegerField(required=False, allow_null=True)
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class ReingresarInputSerializer(serializers.Serializer):
    usuario_id = serializers.IntegerField()
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class BajaDefinitivaInputSerializer(serializers.Serializer):
    usuario_id = serializers.IntegerField()
    motivo = serializers.CharField()