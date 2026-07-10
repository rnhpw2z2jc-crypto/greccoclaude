"""Serializers de la aplicación `alertas`."""

from __future__ import annotations

from rest_framework import serializers

from apps.alertas.models import Alerta


class AlertaSerializer(serializers.ModelSerializer):
    equipamiento_descripcion = serializers.CharField(
        source="equipamiento.__str__", read_only=True, default=None
    )
    personal_cip = serializers.CharField(source="personal.cip", read_only=True, default=None)

    class Meta:
        model = Alerta
        fields = [
            "id", "tipo", "nivel", "mensaje",
            "equipamiento", "equipamiento_descripcion", "personal", "personal_cip",
            "resuelta", "fecha_creacion", "fecha_resolucion",
        ]
        read_only_fields = [
            "id", "tipo", "nivel", "mensaje", "equipamiento", "personal",
            "fecha_creacion", "fecha_resolucion",
        ]
