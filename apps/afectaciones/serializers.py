"""Serializers de la aplicación `afectaciones`."""

from __future__ import annotations

from rest_framework import serializers

from apps.afectaciones.models import Afectacion


class AfectacionSerializer(serializers.ModelSerializer):
    personal_cip = serializers.CharField(source="personal.cip", read_only=True)
    equipamiento_descripcion = serializers.CharField(source="equipamiento.__str__", read_only=True)
    autorizado_por_cip = serializers.CharField(
        source="autorizado_por.cip", read_only=True, default=None
    )

    class Meta:
        model = Afectacion
        fields = [
            "id", "personal", "personal_cip", "equipamiento", "equipamiento_descripcion",
            "autorizado_por", "autorizado_por_cip", "cantidad", "estado",
            "fecha_afectacion", "fecha_devolucion", "estado_devolucion", "observaciones",
        ]
        read_only_fields = [
            "id", "estado", "fecha_afectacion", "fecha_devolucion", "estado_devolucion",
        ]


class SolicitudAfectacionInputSerializer(serializers.Serializer):
    """Entrada del endpoint de afectación individual (asignación)."""

    personal_id = serializers.IntegerField()
    equipamiento_id = serializers.IntegerField()
    autorizado_por_id = serializers.IntegerField(required=False, allow_null=True)
    cantidad = serializers.IntegerField(default=1, min_value=1)
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class DevolucionInputSerializer(serializers.Serializer):
    """Entrada del endpoint de devolución."""

    estado_devolucion = serializers.ChoiceField(
        choices=Afectacion.EstadoDevolucion.choices,
        default=Afectacion.EstadoDevolucion.BUEN_ESTADO,
    )
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class ItemKitInputSerializer(serializers.Serializer):
    """Un ítem individual dentro de la solicitud de kit (dotación completa)."""

    equipamiento_id = serializers.IntegerField()
    cantidad = serializers.IntegerField(default=1, min_value=1)


class SolicitudKitInputSerializer(serializers.Serializer):
    """
    Entrada del endpoint de dotación completa. Ejemplo de payload:
    {
        "personal_id": 12,
        "autorizado_por_id": 3,
        "items": [
            {"equipamiento_id": 101},
            {"equipamiento_id": 205},
            {"equipamiento_id": 310},
            {"equipamiento_id": 415}
        ],
        "observaciones": "Dotación de operativo especial"
    }
    """

    personal_id = serializers.IntegerField()
    autorizado_por_id = serializers.IntegerField(required=False, allow_null=True)
    items = ItemKitInputSerializer(many=True)
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class ItemFichaCargoSerializer(serializers.Serializer):
    """Serializa una línea unificada de la ficha de cargo (solo lectura)."""

    afectacion_id = serializers.IntegerField()
    tipo_equipamiento = serializers.CharField()
    modelo = serializers.CharField()
    numero_serie = serializers.CharField(allow_null=True)
    cantidad = serializers.IntegerField()
    fecha_afectacion = serializers.DateTimeField()
    autorizado_por = serializers.CharField(allow_null=True)
    observaciones = serializers.CharField()


class FichaCargoPersonalSerializer(serializers.Serializer):
    """Serializa la ficha de cargo completa de un efectivo (solo lectura)."""

    personal_id = serializers.IntegerField()
    cip = serializers.CharField()
    dni = serializers.CharField()
    nombres = serializers.CharField()
    apellidos = serializers.CharField()
    grado = serializers.CharField()
    categoria = serializers.CharField()
    estado = serializers.CharField()
    total_items = serializers.IntegerField()
    items = ItemFichaCargoSerializer(many=True)