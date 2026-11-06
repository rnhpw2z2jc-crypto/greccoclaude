"""Vistas de la aplicación `alertas`. Solo lectura + resolución de alertas."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from rest_framework import viewsets
from rest_framework.decorators import action
from apps.core.permissions import PuedeOperar
from rest_framework.request import Request
from rest_framework.response import Response

from apps.alertas.models import Alerta
from apps.alertas.serializers import AlertaSerializer
from apps.alertas.services import AlertaService


class AlertaViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Alertas operativas (FASE 4), generadas exclusivamente por las tareas
    Celery (`apps/alertas/tasks.py`). La API solo permite consultarlas y
    marcarlas como resueltas.
    """

    queryset = Alerta.objects.select_related("equipamiento", "personal").order_by("-id")
    serializer_class = AlertaSerializer
    permission_classes = [PuedeOperar]
    filterset_fields = ["tipo", "nivel", "resuelta"]
    search_fields = ["mensaje", "tipo", "equipamiento__numero_serie", "personal__cip"]

    @action(detail=False, methods=["get"], url_path="pendientes")
    def pendientes(self, request: Request) -> Response:
        """GET /api/alertas/alertas/pendientes/?nivel=URGENTE — lista alertas sin resolver."""
        nivel = request.query_params.get("nivel")
        pendientes = AlertaService.listar_alertas_pendientes(nivel=nivel)
        return Response(AlertaSerializer(pendientes, many=True).data)

    @action(detail=True, methods=["post"], url_path="resolver")
    def resolver(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/alertas/alertas/{id}/resolver/ — marca la alerta como resuelta."""
        try:
            alerta = AlertaService.resolver_alerta(int(pk))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(AlertaSerializer(alerta).data, status=200)
