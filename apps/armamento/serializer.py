"""Serializers de la aplicación `armamento`."""

from __future__ import annotations

from rest_framework import serializers

from apps.armamento.models import Equipamiento, TipoEquipamiento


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
