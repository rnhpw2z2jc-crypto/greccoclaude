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
            "id", "tipo", "tipo_nombre", "modelo", "numero_serie",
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
"""Vistas de la aplicación `armamento`. Delegan a `EquipamientoService` (FASE 1)."""

from django.core.exceptions import ValidationError
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.armamento.models import Equipamiento, TipoEquipamiento
from apps.armamento.serializer import (
    EquipamientoSerializer,
    IngresoEquipamientoInputSerializer,
    TipoEquipamientoSerializer,
)
from apps.armamento.services import EquipamientoService, IngresoEquipamientoDTO


class TipoEquipamientoViewSet(viewsets.ModelViewSet):
    """CRUD del catálogo de tipos de equipamiento (Fusil, Mira, Casco, Placa, Linterna)."""

    queryset = TipoEquipamiento.objects.all()
    serializer_class = TipoEquipamientoSerializer
    permission_classes = [IsAuthenticated]


class EquipamientoViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Expone el inventario en modo LECTURA. El ingreso de nuevo equipamiento
    pasa obligatoriamente por la acción `ingreso`, que aplica la regla de
    validación diferenciada serie/lote de `EquipamientoService`.
    """

    queryset = Equipamiento.objects.select_related("tipo").all()
    serializer_class = EquipamientoSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["tipo", "estado"]
    search_fields = ["modelo", "numero_serie", "lote_codigo"]

    @action(detail=False, methods=["post"], url_path="ingreso")
    def ingreso(self, request: Request) -> Response:
        """POST /api/armamento/equipamiento/ingreso/ — ingresa equipamiento al almacén SAM."""
        input_serializer = IngresoEquipamientoInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        dto = IngresoEquipamientoDTO(**input_serializer.validated_data)

        try:
            equipamiento = EquipamientoService.ingresar_equipamiento(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(EquipamientoSerializer(equipamiento).data, status=201)

    @action(detail=False, methods=["get"], url_path="disponibles")
    def disponibles(self, request: Request) -> Response:
        """GET /api/armamento/equipamiento/disponibles/ — filtra ítems DISPONIBLES."""
        disponibles = self.get_queryset().filter(
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE
        )
        return Response(EquipamientoSerializer(disponibles, many=True).data)
