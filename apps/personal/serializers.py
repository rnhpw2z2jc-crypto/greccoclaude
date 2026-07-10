"""Serializers de la aplicación `personal`. Solo forma de entrada/salida JSON."""

from __future__ import annotations

from rest_framework import serializers

from apps.personal.models import Categoria, Grado, Personal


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

    class Meta:
        model = Personal
        fields = [
            "id", "cip", "dni", "nombres", "apellidos",
            "categoria", "categoria_nombre", "grado", "grado_nombre",
            "estado", "tiene_huella_enrolada", "creado_en", "actualizado_en",
        ]
        read_only_fields = ["id", "creado_en", "actualizado_en"]

    def get_tiene_huella_enrolada(self, obj: Personal) -> bool:
        return bool(obj.huella_digital_id)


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
