"""Serializers de la aplicación `armamento`."""

from __future__ import annotations

from rest_framework import serializers

from apps.armamento.models import (
    Equipamiento,
    MovimientoInventario,
    MovimientoInventarioItem,
    TipoEquipamiento,
)


class TipoEquipamientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoEquipamiento
        fields = ["id", "nombre", "requiere_numero_serie", "descripcion"]
        read_only_fields = ["id"]


class EquipamientoSerializer(serializers.ModelSerializer):
    tipo_nombre = serializers.CharField(source="tipo.nombre", read_only=True)

    class Meta:
        model = Equipamiento
        fields = [
            "id", "tipo", "tipo_nombre", "modelo", "marca", "numero_serie",
            "estado", "stock_disponible", "lote_codigo",
            "creado_en", "actualizado_en",
        ]
        read_only_fields = ["id", "estado", "creado_en", "actualizado_en"]


class IngresoEquipamientoInputSerializer(serializers.Serializer):
    """Entrada para el endpoint de ingreso de equipamiento al almacén."""

    tipo_equipamiento_id = serializers.IntegerField()
    modelo = serializers.CharField(max_length=100)
    numero_serie = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    cantidad = serializers.IntegerField(default=1, min_value=1)
    lote_codigo = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    marca = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")


class ActualizarEquipamientoInputSerializer(serializers.Serializer):
    """Entrada para el endpoint de edición de un ítem de equipamiento.

    Solo se permite modificar metadatos del registro (modelo, marca, número
    de serie y estado). El cambio de `número de serie` revalida la unicidad
    por tipo; el `estado` está restringido a los estados válidos.
    """

    modelo = serializers.CharField(max_length=100, required=False, allow_blank=True)
    marca = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    numero_serie = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    estado = serializers.ChoiceField(
        choices=Equipamiento.EstadoEquipamiento.choices, required=False
    )


# ----------------------------------------------------------------------
# ALTAS / BAJAS
# ----------------------------------------------------------------------


class MovimientoInventarioItemSerializer(serializers.ModelSerializer):
    """Ítem histórico de un movimiento (solo lectura)."""

    class Meta:
        model = MovimientoInventarioItem
        fields = [
            "id", "equipamiento", "tipo_nombre", "modelo", "marca",
            "numero_serie", "lote_codigo", "cantidad",
            "estado_anterior", "estado_nuevo",
        ]
        read_only_fields = fields


class MovimientoInventarioSerializer(serializers.ModelSerializer):
    """Cabecera de un movimiento con su detalle y el usuario que lo registró."""

    items = MovimientoInventarioItemSerializer(many=True, read_only=True)
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)
    documento_tipo_display = serializers.CharField(
        source="get_documento_tipo_display", read_only=True
    )
    registrado_por_nombre = serializers.SerializerMethodField()
    total_unidades = serializers.IntegerField(read_only=True)

    class Meta:
        model = MovimientoInventario
        fields = [
            "id", "tipo", "tipo_display", "motivo",
            "documento_tipo", "documento_tipo_display", "documento_numero",
            "documento_fecha", "documento_referencia", "observaciones",
            "registrado_por", "registrado_por_nombre",
            "total_unidades", "items", "creado_en",
        ]
        read_only_fields = fields

    def get_registrado_por_nombre(self, obj) -> str:
        usuario = obj.registrado_por
        if usuario is None:
            return "Sistema"
        return usuario.get_full_name() or usuario.get_username()


class AltaInventarioItemInputSerializer(serializers.Serializer):
    """Ítem de entrada para un alta de inventario."""

    tipo_equipamiento_id = serializers.IntegerField()
    modelo = serializers.CharField(max_length=100)
    marca = serializers.CharField(required=False, allow_blank=True, default="")
    numero_serie = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, default=None
    )
    cantidad = serializers.IntegerField(default=1, min_value=1)
    lote_codigo = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, default=None
    )


class BajaInventarioItemInputSerializer(serializers.Serializer):
    """Ítem de entrada para una baja de inventario."""

    equipamiento_id = serializers.IntegerField()
    cantidad = serializers.IntegerField(default=1, min_value=1)


class _MovimientoInputBaseSerializer(serializers.Serializer):
    """Campos comunes a toda alta o baja."""

    motivo = serializers.CharField()
    documento_tipo = serializers.ChoiceField(
        choices=MovimientoInventario.TipoDocumento.choices,
        default=MovimientoInventario.TipoDocumento.ACTA,
    )
    documento_numero = serializers.CharField(max_length=100)
    documento_fecha = serializers.DateField()
    documento_referencia = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=255
    )
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class AltaMovimientoInputSerializer(_MovimientoInputBaseSerializer):
    items = AltaInventarioItemInputSerializer(many=True, allow_empty=False)


class BajaMovimientoInputSerializer(_MovimientoInputBaseSerializer):
    items = BajaInventarioItemInputSerializer(many=True, allow_empty=False)
