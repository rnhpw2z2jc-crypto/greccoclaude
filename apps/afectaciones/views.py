"""Vistas de la aplicación `afectaciones`. Delegan a `AfectacionService` (FASE 3)."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.afectaciones.models import Afectacion
from apps.afectaciones.reportes import (
    generar_excel_ficha_cargo,
    generar_excel_reporte_general,
)
from apps.afectaciones.serializers import (
    AfectacionSerializer,
    DevolucionInputSerializer,
    FichaCargoPersonalSerializer,
    SolicitudAfectacionInputSerializer,
    SolicitudKitInputSerializer,
)
from apps.afectaciones.services import (
    AfectacionService,
    DevolucionDTO,
    ItemKitDTO,
    ReporteAfectacionService,
    SolicitudAfectacionDTO,
    SolicitudKitDTO,
)


class AfectacionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Expone las afectaciones en modo LECTURA. La creación y devolución
    pasan por acciones custom que delegan a `AfectacionService`, garantizando
    que las reglas de negocio (disponibilidad, stock, aptitud del efectivo)
    se apliquen siempre.
    """

    queryset = Afectacion.objects.select_related(
        "personal", "equipamiento", "equipamiento__tipo", "autorizado_por"
    ).all()
    serializer_class = AfectacionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["estado", "personal", "equipamiento"]

    @action(detail=False, methods=["post"], url_path="afectar")
    def afectar(self, request: Request) -> Response:
        """POST /api/afectaciones/afectaciones/afectar/ — asigna equipamiento a un efectivo."""
        input_serializer = SolicitudAfectacionInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        dto = SolicitudAfectacionDTO(**input_serializer.validated_data)

        try:
            afectacion = AfectacionService.afectar_equipamiento(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(AfectacionSerializer(afectacion).data, status=201)

    @action(detail=False, methods=["post"], url_path="afectar-kit")
    def afectar_kit(self, request: Request) -> Response:
        """
        POST /api/afectaciones/afectaciones/afectar-kit/

        Afecta una dotación completa (varios ítems) a un mismo efectivo en
        una sola operación atómica. Ej: Casco + Fusil + Placas + Mira.
        """
        input_serializer = SolicitudKitInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        datos = input_serializer.validated_data

        dto = SolicitudKitDTO(
            personal_id=datos["personal_id"],
            autorizado_por_id=datos.get("autorizado_por_id"),
            observaciones=datos.get("observaciones", ""),
            items=[
                ItemKitDTO(equipamiento_id=i["equipamiento_id"], cantidad=i["cantidad"])
                for i in datos["items"]
            ],
        )

        try:
            afectaciones = AfectacionService.afectar_kit_completo(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(AfectacionSerializer(afectaciones, many=True).data, status=201)

    @action(detail=True, methods=["post"], url_path="devolver")
    def devolver(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/afectaciones/afectaciones/{id}/devolver/ — procesa devolución."""
        input_serializer = DevolucionInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        dto = DevolucionDTO(afectacion_id=int(pk), **input_serializer.validated_data)

        try:
            afectacion = AfectacionService.procesar_devolucion(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(AfectacionSerializer(afectacion).data, status=200)

    @action(detail=False, methods=["get"], url_path="por-personal/(?P<personal_id>[^/.]+)")
    def por_personal(self, request: Request, personal_id: str | None = None) -> Response:
        """GET .../por-personal/{personal_id}/ — ficha de cargo de un efectivo (JSON simple)."""
        afectaciones = AfectacionService.listar_afectaciones_activas_de_personal(
            int(personal_id)
        )
        return Response(AfectacionSerializer(afectaciones, many=True).data)

    @action(detail=False, methods=["get"], url_path="ficha-cargo/(?P<personal_id>[^/.]+)")
    def ficha_cargo(self, request: Request, personal_id: str | None = None) -> Response:
        """
        GET /api/afectaciones/afectaciones/ficha-cargo/{personal_id}/

        Retorna, en un solo JSON, TODO el equipamiento actualmente
        afectado a un efectivo: fusil, mira, casco, placas y linternas
        en una lista unificada (sin importar el tipo de ítem).
        """
        try:
            ficha = ReporteAfectacionService.obtener_ficha_cargo(int(personal_id))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=404)

        data = {
            "personal_id": ficha.personal_id,
            "cip": ficha.cip,
            "dni": ficha.dni,
            "nombres": ficha.nombres,
            "apellidos": ficha.apellidos,
            "grado": ficha.grado,
            "categoria": ficha.categoria,
            "estado": ficha.estado,
            "total_items": ficha.total_items,
            "items": ficha.items,
        }
        return Response(FichaCargoPersonalSerializer(data).data)

    @action(
        detail=False,
        methods=["get"],
        url_path="ficha-cargo/(?P<personal_id>[^/.]+)/excel",
    )
    def ficha_cargo_excel(
        self, request: Request, personal_id: str | None = None
    ) -> HttpResponse:
        """
        GET /api/afectaciones/afectaciones/ficha-cargo/{personal_id}/excel/

        Descarga la ficha de cargo del efectivo en formato Excel (.xlsx),
        con membrete institucional PNP / DIROES / SAM DIROPESP / GRECCO.
        """
        try:
            ficha = ReporteAfectacionService.obtener_ficha_cargo(int(personal_id))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=404)

        buffer = generar_excel_ficha_cargo(ficha)
        nombre_archivo = f"ficha_cargo_{ficha.cip}.xlsx"

        response = HttpResponse(
            buffer.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
        return response

    @action(detail=False, methods=["get"], url_path="reporte-general/excel")
    def reporte_general_excel(self, request: Request) -> HttpResponse:
        """
        GET /api/afectaciones/afectaciones/reporte-general/excel/

        Descarga el reporte GENERAL de dotación de todo el personal
        ACTIVO del Batallón GRECCO, en un solo Excel con membrete
        institucional.
        """
        fichas = ReporteAfectacionService.obtener_fichas_cargo_todo_el_personal()
        buffer = generar_excel_reporte_general(fichas)

        fecha = timezone.now().strftime("%Y%m%d")
        nombre_archivo = f"reporte_general_grecco_{fecha}.xlsx"

        response = HttpResponse(
            buffer.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
        return response