"""Serializers de la aplicación `autenticacion`."""

from __future__ import annotations

from rest_framework import serializers

from apps.autenticacion.models import SesionActiva


class AutenticarInputSerializer(serializers.Serializer):
    """Entrada del endpoint de login biométrico."""

    cip = serializers.CharField(max_length=9)
    huella_capturada = serializers.CharField()
    dispositivo = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class SesionActivaSerializer(serializers.ModelSerializer):
    cip = serializers.CharField(source="personal.cip", read_only=True)
    nombre_completo = serializers.SerializerMethodField()

    class Meta:
        model = SesionActiva
        fields = [
            "token", "cip", "nombre_completo",
            "fecha_creacion", "fecha_expiracion", "activa",
        ]
        read_only_fields = fields

    def get_nombre_completo(self, obj: SesionActiva) -> str:
        return f"{obj.personal.apellidos}, {obj.personal.nombres}"


class EnrolarHuellaInputSerializer(serializers.Serializer):
    """Entrada del endpoint de enrolamiento biométrico."""

    personal_id = serializers.IntegerField()
    huella_hash = serializers.CharField()


class CerrarSesionInputSerializer(serializers.Serializer):
    """Entrada del endpoint de logout."""

    token = serializers.CharField()
