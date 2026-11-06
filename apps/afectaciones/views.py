"""Vistas de la aplicación `afectaciones`. Delegan a `AfectacionService` (FASE 3)."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from apps.core.permissions import PuedeOperar
from rest_framework.request import Request
from rest_framework.response import Response

from apps.afectaciones.filters import AfectacionFilter
from apps.afectaciones.models import Afectacion
from apps.afectaciones.reportes import (
    generar_excel_ficha_cargo,
    generar_excel_reporte_general,
    generar_pdf_ficha_cargo,
    generar_pdf_reporte_multiple,
)
from apps.personal.models import Personal
from apps.afectaciones.serializers import (
    AfectacionSerializer,
    ActualizarAfectacionInputSerializer,
    DevolucionInputSerializer,
    FichaCargoPersonalSerializer,
    SolicitudAfectacionInputSerializer,
    SolicitudKitInputSerializer,
)
from apps.afectaciones.services import (
    AfectacionService,
    ActualizarAfectacionDTO,
    DevolucionDTO,
    ItemKitDTO,
    ReporteAfectacionService,
    SolicitudAfectacionDTO,
    SolicitudKitDTO,
)


def _obtener_firmante(request: Request) -> Personal | None:
    """Resuelve el Personal del usuario logueado para las firmas del acta."""
    return Personal.objects.filter(cip=str(request.user.username)).first()


def _nombre_archivo_por_efectivo(ficha, extension: str) -> str:
    """Nombre de archivo del acta con el grado y apellidos del efectivo,
    p. ej. ``S2_ESCALANTE_IBARRA.pdf`` (en vez de ``ficha_cargo_...``)."""
    apellidos = " ".join((ficha.apellidos or "").upper().split())
    base = re.sub(r"\s+", " ", f"{ficha.grado or ''} {apellidos}".strip()).replace(" ", "_")
    base = re.sub(r"[^A-Z0-9_\-ÁÉÍÓÚÜÑ.()]+", "", base)
    return f"{base}.{extension}"


class AfectacionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Expone las afectaciones en modo LECTURA. La creación y devolución
    pasan por acciones custom que delegan a `AfectacionService`, garantizando
    que las reglas de negocio (disponibilidad, stock, aptitud del efectivo)
    se apliquen siempre.
    """

    queryset = Afectacion.objects.select_related(
        "personal", "equipamiento", "equipamiento__tipo",
        "autorizado_por", "encargado",
    ).order_by("-fecha_afectacion", "-id")
    serializer_class = AfectacionSerializer
    permission_classes = [PuedeOperar]
    filterset_class = AfectacionFilter
    search_fields = [
        "personal__cip",
        "personal__nombres",
        "personal__apellidos",
        "equipamiento__numero_serie",
        "equipamiento__modelo",
        "equipamiento__marca",
        "equipamiento__lote_codigo",
        "equipamiento__tipo__nombre",
        "estado",
        "observaciones",
    ]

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
            encargado_id=datos.get("encargado_id"),
            observaciones=datos.get("observaciones", ""),
            registrar_novedad=datos.get("registrar_novedad", False),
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

    @action(detail=True, methods=["put", "patch"], url_path="actualizar")
    def actualizar(self, request: Request, pk: str | None = None) -> Response:
        """
        PUT/PATCH /api/afectaciones/afectaciones/{id}/actualizar/

        Edita una afectación (personal, cantidad y/o observaciones).
        """
        input_serializer = ActualizarAfectacionInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        datos = input_serializer.validated_data
        dto = ActualizarAfectacionDTO(
            afectacion_id=int(pk),
            personal_id=datos.get("personal_id"),
            cantidad=datos.get("cantidad"),
            observaciones=datos.get("observaciones"),
        )

        try:
            afectacion = AfectacionService.actualizar_afectacion(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(AfectacionSerializer(afectacion).data, status=200)

    @action(detail=True, methods=["delete"], url_path="eliminar")
    def eliminar(self, request: Request, pk: str | None = None) -> Response:
        """
        DELETE /api/afectaciones/afectaciones/{id}/eliminar/

        Elimina la afectación. Si estaba ACTIVA, libera el equipamiento.
        """
        try:
            AfectacionService.eliminar_afectacion(int(pk))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(status=204)

    @action(detail=False, methods=["get"], url_path="por-personal/(?P<personal_id>[^/.]+)")
    def por_personal(self, request: Request, personal_id: str | None = None) -> Response:
        """
        GET .../por-personal/{personal_id}/ - equipos afectados a un efectivo.

        Por defecto devuelve solo las ACTIVAS (ficha de cargo). Con
        `?estado=TODOS` incluye también las históricas; `?estado=DEVUELTA` o
        `?estado=EXTRAVIADA` filtra por ese estado.
        """
        estado = request.query_params.get("estado")
        if estado:
            validos = {"TODOS", *(v for v, _ in Afectacion.EstadoAfectacion.choices)}
            if estado.upper() not in validos:
                return Response(
                    {"error": f"Estado inválido. Use uno de: {', '.join(sorted(validos))}."},
                    status=400,
                )
        afectaciones = AfectacionService.listar_afectaciones_de_personal(
            int(personal_id), estado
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
        con membrete institucional PNP / DIROES / SAM DIROPESP / OPERADORES ESPECIALES.
        """
        try:
            ficha = ReporteAfectacionService.obtener_ficha_cargo(int(personal_id))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=404)

        buffer = generar_excel_ficha_cargo(ficha, firmante=_obtener_firmante(request))
        nombre_archivo = _nombre_archivo_por_efectivo(ficha, "xlsx")

        response = HttpResponse(
            buffer.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Cache-Control"] = "no-store"
        response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
        return response

    @action(detail=False, methods=["get"], url_path="ficha-cargo/(?P<personal_id>[^/.]+)/pdf")
    def ficha_cargo_pdf(self, request: Request, personal_id: str | None = None) -> HttpResponse:
        """
        GET /api/afectaciones/afectaciones/ficha-cargo/{personal_id}/pdf/

        Genera la ficha de cargo del efectivo en PDF (listo para imprimir),
        con membrete institucional.
        """
        try:
            ficha = ReporteAfectacionService.obtener_ficha_cargo(int(personal_id))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=404)

        buffer = generar_pdf_ficha_cargo(ficha, firmante=_obtener_firmante(request))
        nombre_archivo = _nombre_archivo_por_efectivo(ficha, "pdf")

        response = HttpResponse(
            buffer.read(), content_type="application/pdf"
        )
        response["Cache-Control"] = "no-store"
        response["Content-Disposition"] = (
            f'inline; filename="{nombre_archivo}"'
        )
        return response

    @action(detail=False, methods=["get"], url_path="reporte-general/pdf")
    def reporte_general_pdf(self, request: Request) -> HttpResponse:
        """
        GET /api/afectaciones/afectaciones/reporte-general/pdf/

        Reporte GENERAL de dotación de todo el personal ACTIVO en PDF
        (una página por efectivo, listo para imprimir).
        """
        fichas = ReporteAfectacionService.obtener_fichas_cargo_todo_el_personal()
        buffer = generar_pdf_reporte_multiple(
            fichas,
            titulo="REPORTE GENERAL DE DOTACIÓN",
            firmante=_obtener_firmante(request),
        )

        fecha = timezone.now().strftime("%Y%m%d")
        nombre_archivo = f"reporte_general_operadores_especiales_{fecha}.pdf"

        response = HttpResponse(
            buffer.read(), content_type="application/pdf"
        )
        response["Cache-Control"] = "no-store"
        response["Content-Disposition"] = (
            f'inline; filename="{nombre_archivo}"'
        )
        return response

    @action(detail=False, methods=["get"], url_path="reporte-general/excel")
    def reporte_general_excel(self, request: Request) -> HttpResponse:
        """
        GET /api/afectaciones/afectaciones/reporte-general/excel/

        Descarga el reporte GENERAL de dotación de todo el personal
        ACTIVO de la Sección OPERADORES ESPECIALES, en un solo Excel con membrete
        institucional.
        """
        fichas = ReporteAfectacionService.obtener_fichas_cargo_todo_el_personal()
        buffer = generar_excel_reporte_general(fichas)

        fecha = timezone.now().strftime("%Y%m%d")
        nombre_archivo = f"reporte_general_operadores_especiales_{fecha}.xlsx"

        response = HttpResponse(
            buffer.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Cache-Control"] = "no-store"
        response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
        return response