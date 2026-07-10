"""Serializers de la aplicación `auditoria`."""

from __future__ import annotations

from rest_framework import serializers

from apps.auditoria.models import EventoSeguridad, RegistroAuditoria


class RegistroAuditoriaSerializer(serializers.ModelSerializer):
    personal_cip = serializers.CharField(source="personal.cip", read_only=True, default=None)

    class Meta:
        model = RegistroAuditoria
        fields = [
            "id", "personal", "personal_cip", "metodo", "ruta", "codigo_respuesta",
            "ip_origen", "user_agent", "duracion_ms", "es_operacion_critica", "fecha",
        ]
        read_only_fields = fields


class EventoSeguridadSerializer(serializers.ModelSerializer):
    personal_cip = serializers.CharField(source="personal.cip", read_only=True, default=None)
    atendido_por_cip = serializers.CharField(
        source="atendido_por.cip", read_only=True, default=None
    )

    class Meta:
        model = EventoSeguridad
        fields = [
            "id", "tipo", "severidad", "personal", "personal_cip", "descripcion",
            "atendido", "atendido_por", "atendido_por_cip",
            "fecha_creacion", "fecha_atencion",
        ]
        read_only_fields = [
            "id", "fecha_creacion", "fecha_atencion", "atendido_por", "atendido_por_cip",
        ]


class AtenderEventoInputSerializer(serializers.Serializer):
    """Entrada para marcar un evento de seguridad como atendido."""

    atendido_por_id = serializers.IntegerField()
