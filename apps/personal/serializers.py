"""Serializers de la aplicación `personal`. Solo forma de entrada/salida JSON."""

from __future__ import annotations

from rest_framework import serializers

from apps.personal.models import (
    Categoria, Grado, Personal, RetiroPersonal, RetiroPersonalItem,
)


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nombre", "descripcion", "creado_en"]
        read_only_fields = ["id", "creado_en"]


class GradoSerializer(serializers.ModelSerializer):
    categoria_nombre = serializers.CharField(source="categoria.nombre", read_only=True)

    class Meta:
        model = Grado
        fields = ["id", "categoria", "categoria_nombre", "nombre", "orden_jerarquico"]
        read_only_fields = ["id", "categoria_nombre"]


class PersonalSerializer(serializers.ModelSerializer):
    """Serializer de lectura, expone datos legibles sin exponer el hash biométrico."""

    categoria_nombre = serializers.CharField(source="categoria.nombre", read_only=True)
    grado_nombre = serializers.CharField(source="grado.nombre", read_only=True)
    tiene_huella_enrolada = serializers.SerializerMethodField()
    afectaciones_activas = serializers.SerializerMethodField()
    equipo_en_servicio = serializers.SerializerMethodField()
    puede_retirarse = serializers.SerializerMethodField()

    class Meta:
        model = Personal
        fields = [
            "id", "cip", "dni", "nombres", "apellidos",
            "categoria", "categoria_nombre", "grado", "grado_nombre",
            "estado", "tiene_huella_enrolada", "creado_en", "actualizado_en",
            "tiene_novedad_pendiente", "fecha_inicio_novedad",
            "afectaciones_activas", "equipo_en_servicio", "puede_retirarse",
        ]
        read_only_fields = ["id", "creado_en", "actualizado_en"]

    def get_tiene_huella_enrolada(self, obj: Personal) -> bool:
        return bool(obj.huella_digital_id)

    def get_afectaciones_activas(self, obj: Personal) -> int:
        return getattr(obj, "_afectaciones_activas", None) or (
            obj.afectaciones.filter(estado="ACTIVA").count()
            if hasattr(obj, "afectaciones")
            else 0
        )

    def get_equipo_en_servicio(self, obj: Personal) -> bool:
        valor = getattr(obj, "_equipo_en_servicio", None)
        if valor is None:
            try:
                from apps.operaciones.models import MovimientoEquipo

                valor = MovimientoEquipo.objects.filter(
                    personal=obj, estado_salida="EN_SERVICIO"
                ).exists()
            except Exception:
                valor = False
        return bool(valor)

    def get_puede_retirarse(self, obj: Personal) -> bool:
        return (
            obj.estado != Personal.EstadoOperativo.RETIRADO
            and self.get_afectaciones_activas(obj) == 0
            and not self.get_equipo_en_servicio(obj)
        )


class RegistrarPersonalInputSerializer(serializers.Serializer):
    """Serializer de ENTRADA para el endpoint de registro (mapea a RegistroPersonalDTO)."""

    cip = serializers.CharField(max_length=9)
    dni = serializers.CharField(max_length=8)
    nombres = serializers.CharField(max_length=150)
    apellidos = serializers.CharField(max_length=150)
    categoria_id = serializers.IntegerField()
    grado_id = serializers.IntegerField()
    huella_digital_id = serializers.CharField(required=False, allow_null=True)
    estado = serializers.ChoiceField(
        choices=Personal.EstadoOperativo.choices,
        default=Personal.EstadoOperativo.ACTIVO,
    )


class ActualizarPersonalInputSerializer(serializers.Serializer):
    """Serializer de ENTRADA para el endpoint de edición de un efectivo."""

    cip = serializers.CharField(max_length=9, required=False, allow_blank=True)
    dni = serializers.CharField(max_length=8, required=False, allow_blank=True)
    nombres = serializers.CharField(max_length=150, required=False, allow_blank=True)
    apellidos = serializers.CharField(max_length=150, required=False, allow_blank=True)
    categoria_id = serializers.IntegerField(required=False, allow_null=True)
    grado_id = serializers.IntegerField(required=False, allow_null=True)
    huella_digital_id = serializers.CharField(required=False, allow_null=True)
    estado = serializers.ChoiceField(
        choices=Personal.EstadoOperativo.choices,
        required=False,
    )


class ActaCompromisoInputSerializer(serializers.Serializer):
    """
    Serializer de ENTRADA para emitir un acta de compromiso.

    Ejemplo de payload:
    {
        "personal_ids": [12, 45],       // opcional: vacío = todos los que deben firmar
        "plazo_dias": 7,                // opcional: por defecto 7
        "motivo": "Faltantes de accesorios reportados",
        "lugar": "Lima"
    }
    """

    personal_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True,
        help_text="Efectivos a convocar. Vacío = los que tengan novedades o devoluciones.",
    )
    plazo_dias = serializers.IntegerField(required=False, min_value=1, max_value=365)
    motivo = serializers.CharField(required=False, allow_blank=True, default="")
    lugar = serializers.CharField(required=False, allow_blank=True, default="Lima", max_length=150)
    encargado_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        help_text=(
            "Encargado que constata la falta y concede el plazo. Si se omite, "
            "se toma el encargado de la afectación más reciente."
        ),
    )


class FirmaActaInputSerializer(serializers.Serializer):
    """Serializer de ENTRADA para registrar la firma de un participante del acta."""

    personal_id = serializers.IntegerField(
        help_text="Id del efectivo cuya firma se registra.",
    )
    observacion = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=255,
    )


class RetiroPersonalItemInputSerializer(serializers.Serializer):
    """Entrada para un efectivo incluido en una baja de personal."""

    personal_id = serializers.IntegerField()
    observacion = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=255
    )


class RetiroPersonalInputSerializer(serializers.Serializer):
    """Entrada para registrar una baja de personal (en bloque o individual)."""

    motivo_tipo = serializers.ChoiceField(
        choices=RetiroPersonal.MotivoBaja.choices,
        default=RetiroPersonal.MotivoBaja.CAMBIO_UNIDAD,
    )
    unidad_destino = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=150
    )
    documento_tipo = serializers.ChoiceField(
        choices=RetiroPersonal.TipoDocumento.choices,
        default=RetiroPersonal.TipoDocumento.ACTA,
    )
    documento_numero = serializers.CharField(max_length=60)
    documento_fecha = serializers.DateField()
    documento_referencia = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=255
    )
    motivo = serializers.CharField()
    observaciones = serializers.CharField(
        required=False, allow_blank=True, default=""
    )
    items = RetiroPersonalItemInputSerializer(many=True, allow_empty=False)


class RetiroPersonalItemSerializer(serializers.ModelSerializer):
    """Salida de un efectivo incluido en una baja de personal."""

    class Meta:
        model = RetiroPersonalItem
        fields = [
            "id", "personal", "cip", "dni", "nombres", "apellidos", "grado",
            "categoria", "estado_anterior", "estado_nuevo", "tenia_afectaciones",
            "tenia_novedad", "observacion",
        ]
        read_only_fields = fields


class RetiroPersonalSerializer(serializers.ModelSerializer):
    """Salida de una baja de personal, con sus ítems."""

    items = RetiroPersonalItemSerializer(many=True, read_only=True)
    motivo_tipo_display = serializers.CharField(
        source="get_motivo_tipo_display", read_only=True
    )
    documento_tipo_display = serializers.CharField(
        source="get_documento_tipo_display", read_only=True
    )
    registrado_por_nombre = serializers.SerializerMethodField()
    total_personas = serializers.IntegerField(read_only=True)

    class Meta:
        model = RetiroPersonal
        fields = [
            "id", "motivo_tipo", "motivo_tipo_display", "unidad_destino",
            "documento_tipo", "documento_tipo_display", "documento_numero",
            "documento_fecha", "documento_referencia", "motivo", "observaciones",
            "registrado_por", "registrado_por_nombre", "creado_en",
            "total_personas", "items",
        ]
        read_only_fields = fields

    def get_registrado_por_nombre(self, obj: RetiroPersonal) -> str:
        if obj.registrado_por:
            return f"{obj.registrado_por.apellidos}, {obj.registrado_por.nombres}"
        return ""
