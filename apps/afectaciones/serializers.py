"""Serializers de la aplicación `afectaciones`."""

from __future__ import annotations

from rest_framework import serializers

from apps.afectaciones.models import Afectacion


class AfectacionSerializer(serializers.ModelSerializer):
    personal_cip = serializers.CharField(source="personal.cip", read_only=True)
    equipamiento_descripcion = serializers.CharField(source="equipamiento.__str__", read_only=True)
    equipamiento_numero_serie = serializers.CharField(
        source="equipamiento.numero_serie", read_only=True, default=None
    )
    autorizado_por_cip = serializers.CharField(
        source="autorizado_por.cip", read_only=True, default=None
    )
    encargado_cip = serializers.CharField(
        source="encargado.cip", read_only=True, default=None
    )
    # Lectura para la ficha de un efectivo: el equipo, su tipo y cuánto queda
    # en el lote cuando se afectan unidades sin serie.
    equipamiento_tipo = serializers.CharField(
        source="equipamiento.tipo.nombre", read_only=True, default=None
    )
    stock_disponible = serializers.IntegerField(
        source="equipamiento.stock_disponible", read_only=True, default=None
    )
    lote_codigo = serializers.CharField(
        source="equipamiento.lote_codigo", read_only=True, default=None
    )
    estado_label = serializers.CharField(
        source="get_estado_display", read_only=True, default=None
    )
    estado_devolucion_label = serializers.CharField(
        source="get_estado_devolucion_display", read_only=True, default=None
    )

    class Meta:
        model = Afectacion
        fields = [
            "id", "personal", "personal_cip", "equipamiento", "equipamiento_descripcion",
            "equipamiento_numero_serie", "equipamiento_tipo", "lote_codigo", "stock_disponible",
            "autorizado_por", "autorizado_por_cip", "encargado", "encargado_cip",
            "cantidad", "estado", "estado_label",
            "fecha_afectacion", "fecha_devolucion", "estado_devolucion",
            "estado_devolucion_label", "observaciones",
        ]
        read_only_fields = [
            "id", "estado", "fecha_afectacion", "fecha_devolucion", "estado_devolucion",
        ]


class SolicitudAfectacionInputSerializer(serializers.Serializer):
    """Entrada del endpoint de afectación individual (asignación)."""

    personal_id = serializers.IntegerField()
    equipamiento_id = serializers.IntegerField()
    autorizado_por_id = serializers.IntegerField(required=False, allow_null=True)
    encargado_id = serializers.IntegerField(required=False, allow_null=True)
    cantidad = serializers.IntegerField(default=1, min_value=1)
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")
    registrar_novedad = serializers.BooleanField(
        required=False,
        default=False,
        help_text=(
            "Marca al efectivo con novedad/faltante pendiente e inicia el "
            "control de regularización de 7 días."
        ),
    )


class DevolucionInputSerializer(serializers.Serializer):
    """Entrada del endpoint de devolución."""

    estado_devolucion = serializers.ChoiceField(
        choices=Afectacion.EstadoDevolucion.choices,
        default=Afectacion.EstadoDevolucion.BUEN_ESTADO,
    )
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class ActualizarAfectacionInputSerializer(serializers.Serializer):
    """Entrada del endpoint de edición de una afectación.

    Solo se permite modificar `personal_id`, `cantidad` y `observaciones`.
    El `equipamiento` es inmutable: cambiar de equipo implica eliminar la
    afectación y crear una nueva.
    """

    personal_id = serializers.IntegerField(required=False, allow_null=True)
    cantidad = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    observaciones = serializers.CharField(required=False, allow_blank=True, default=None)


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
    encargado_id = serializers.IntegerField(required=False, allow_null=True)
    items = ItemKitInputSerializer(many=True)
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")
    registrar_novedad = serializers.BooleanField(
        required=False,
        default=False,
        help_text=(
            "Marca al efectivo con novedad/faltante pendiente e inicia el "
            "control de regularización de 7 días."
        ),
    )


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