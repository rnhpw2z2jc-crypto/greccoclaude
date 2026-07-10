"""Vistas de la aplicación `auditoria`. Solo lectura + atención de eventos."""

from __future__ import annotations

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.auditoria.models import EventoSeguridad, RegistroAuditoria
from apps.auditoria.serializers import (
    AtenderEventoInputSerializer,
    EventoSeguridadSerializer,
    RegistroAuditoriaSerializer,
)
from apps.auditoria.services import AuditoriaService
from apps.personal.models import Personal


class RegistroAuditoriaViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Bitácora de peticiones HTTP (FASE 4). Solo lectura: los registros los
    genera exclusivamente `AuditoriaMiddleware`, nunca la API.
    """

    queryset = RegistroAuditoria.objects.select_related("personal").all()
    serializer_class = RegistroAuditoriaSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["metodo", "codigo_respuesta", "es_operacion_critica", "personal"]


class EventoSeguridadViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Eventos de seguridad (FASE 4). Solo lectura salvo la acción `atender`,
    que delega a `EventoSeguridadService.atender_evento`.
    """

    queryset = EventoSeguridad.objects.select_related("personal", "atendido_por").all()
    serializer_class = EventoSeguridadSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["tipo", "severidad", "atendido"]

    @action(detail=True, methods=["post"], url_path="atender")
    def atender(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/auditoria/eventos/{id}/atender/ — marca el evento como atendido."""
        input_serializer = AtenderEventoInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        atendido_por = Personal.objects.get(
            pk=input_serializer.validated_data["atendido_por_id"]
        )
        evento = EventoSeguridadService.atender_evento(int(pk), atendido_por)
        return Response(EventoSeguridadSerializer(evento).data, status=200)
