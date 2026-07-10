"""
Vistas de la aplicación `personal`.

Las vistas NO contienen lógica de negocio: delegan a `PersonalService`
(FASE 1) y usan los serializers solo para (de)serializar JSON.
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.personal.models import Categoria, Grado, Personal
from apps.personal.serializers import (
    CategoriaSerializer,
    GradoSerializer,
    PersonalSerializer,
    RegistrarPersonalInputSerializer,
)
from apps.personal.services import PersonalService, RegistroPersonalDTO


class CategoriaViewSet(viewsets.ModelViewSet):
    """CRUD simple de catálogo. Sin reglas de negocio complejas."""

    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer
    permission_classes = [IsAuthenticated]


class GradoViewSet(viewsets.ModelViewSet):
    """CRUD simple de catálogo. Sin reglas de negocio complejas."""

    queryset = Grado.objects.select_related("categoria").all()
    serializer_class = GradoSerializer
    permission_classes = [IsAuthenticated]


class PersonalViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Expone el personal en modo LECTURA vía ModelViewSet estándar (list/retrieve).
    La escritura (creación) pasa obligatoriamente por `PersonalService`
    mediante la acción custom `registrar`, para aplicar las validaciones
    de negocio (unicidad CIP/DNI, coherencia grado-categoría).
    """

    queryset = Personal.objects.select_related("categoria", "grado").all()
    serializer_class = PersonalSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["estado", "categoria", "grado"]
    search_fields = ["cip", "dni", "nombres", "apellidos"]

    @action(detail=False, methods=["post"], url_path="registrar")
    def registrar(self, request: Request) -> Response:
        """POST /api/personal/personal/registrar/ — registra un nuevo efectivo."""
        input_serializer = RegistrarPersonalInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        dto = RegistroPersonalDTO(**input_serializer.validated_data)

        try:
            personal = PersonalService.registrar_personal(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(PersonalSerializer(personal).data, status=201)

    @action(detail=False, methods=["get"], url_path="activos")
    def activos(self, request: Request) -> Response:
        """GET /api/personal/personal/activos/ — lista personal ACTIVO."""
        activos = PersonalService.obtener_personal_activo()
        return Response(PersonalSerializer(activos, many=True).data)
