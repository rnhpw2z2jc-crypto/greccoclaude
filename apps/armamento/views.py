"""Vistas de la aplicación `armamento`. Delegan a `EquipamientoService` (FASE 1)."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.decorators import action
from apps.core.permissions import EsAdministrador, PuedeOperar
from rest_framework.request import Request
from rest_framework.response import Response

from apps.armamento.models import Equipamiento, MovimientoInventario, TipoEquipamiento
from apps.armamento.serializer import (
    ActualizarEquipamientoInputSerializer,
    AltaMovimientoInputSerializer,
    BajaMovimientoInputSerializer,
    EquipamientoSerializer,
    IngresoEquipamientoInputSerializer,
    MovimientoInventarioSerializer,
    TipoEquipamientoSerializer,
)
from apps.armamento.services import (
    ActualizarEquipamientoDTO,
    AltaInventarioItemDTO,
    BajaInventarioItemDTO,
    EquipamientoService,
    IngresoEquipamientoDTO,
    MovimientoInventarioService,
    RegistrarMovimientoDTO,
)


class TipoEquipamientoViewSet(viewsets.ModelViewSet):
    """CRUD del catálogo de tipos de equipamiento (Fusil, Mira, Casco, Placa, Linterna)."""

    queryset = TipoEquipamiento.objects.all()
    serializer_class = TipoEquipamientoSerializer
    permission_classes = [PuedeOperar]


class EquipamientoViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Expone el inventario en modo LECTURA. El ingreso de nuevo equipamiento
    pasa obligatoriamente por la acción `ingreso`, que aplica la regla de
    validación diferenciada serie/lote de `EquipamientoService`.
    """

    queryset = Equipamiento.objects.select_related("tipo").order_by("-id")
    serializer_class = EquipamientoSerializer
    permission_classes = [PuedeOperar]
    filterset_fields = ["tipo", "estado"]
    search_fields = [
        "modelo",
        "marca",
        "numero_serie",
        "lote_codigo",
        "tipo__nombre",
    ]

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
        """GET /api/armamento/equipamiento/disponibles/ — filtra ítems DISPONIBLES.

        Se excluyen los lotes sin número de serie (p.ej. linternas) cuyo
        `stock_disponible` está agotado (0 o nulo), de modo que el desplegable
        de afectaciones solo ofrezca opciones realmente afectables.
        """
        disponibles = self.get_queryset().filter(
            estado=Equipamiento.EstadoEquipamiento.DISPONIBLE
        ).exclude(
            Q(numero_serie__isnull=True)
            & (Q(stock_disponible__isnull=True) | Q(stock_disponible__lt=1))
        )
        return Response(EquipamientoSerializer(disponibles, many=True).data)

    @action(detail=False, methods=["get"], url_path="resumen")
    def resumen(self, request: Request) -> Response:
        """GET /api/armamento/equipamiento/resumen/ — agregados por tipo.

        Alimenta las cartillas del Área Técnica. Se agregata en la base de datos
        en lugar de traer el inventario completo, porque el endpoint `list` es
        paginado: descargar filas y contarlas en el navegador truncaba los
        totales en cuanto el inventario superaba la primera página.
        """
        base = Equipamiento.objects.all()

        # Conteo total por tipo.
        totales = dict(base.values_list("tipo_id").annotate(n=Count("id")).values_list("tipo_id", "n"))

        # Conteo por tipo y estado.
        por_estado: dict[int, dict[str, int]] = {}
        for tipo_id, estado, n in (
            base.values_list("tipo_id", "estado")
            .annotate(n=Count("id"))
            .values_list("tipo_id", "estado", "n")
        ):
            por_estado.setdefault(tipo_id, {})[estado] = n

        # Modelos y marcas distintos por tipo (en el modelo, no en memoria).
        modelos: dict[int, list[str]] = {}
        for tipo_id, modelo in base.exclude(modelo__isnull=True).exclude(modelo="").values_list("tipo_id", "modelo").distinct():
            modelos.setdefault(tipo_id, []).append(modelo)

        marcas: dict[int, list[str]] = {}
        for tipo_id, marca in base.exclude(marca__isnull=True).exclude(marca="").values_list("tipo_id", "marca").distinct():
            marcas.setdefault(tipo_id, []).append(marca)

        resumen = []
        for tipo in TipoEquipamiento.objects.all():
            tipo_id = tipo.id
            resumen.append(
                {
                    "tipo": tipo_id,
                    "nombre": tipo.nombre,
                    "descripcion": tipo.descripcion or "",
                    "total": totales.get(tipo_id, 0),
                    "estados": por_estado.get(tipo_id, {}),
                    "modelos": sorted(modelos.get(tipo_id, [])),
                    "marcas": sorted(marcas.get(tipo_id, [])),
                }
            )

        return Response(resumen)

    @action(detail=True, methods=["put", "patch"], url_path="actualizar")
    def actualizar(self, request: Request, pk: str | None = None) -> Response:
        """PUT/PATCH /api/armamento/equipamiento/{id}/actualizar/ — edita un ítem."""
        input_serializer = ActualizarEquipamientoInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        dto = ActualizarEquipamientoDTO(
            equipamiento_id=int(pk), **input_serializer.validated_data
        )

        try:
            item = EquipamientoService.actualizar_equipamiento(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(EquipamientoSerializer(item).data, status=200)


class MovimientoInventarioViewSet(viewsets.ReadOnlyModelViewSet):
    """Historial y registro de ALTAS/BAJAS del inventario.

    - ``GET /api/armamento/movimientos/`` lista los movimientos.
    - ``POST /api/armamento/movimientos/altas/`` registra un alta (individual o en bloque).
    - ``POST /api/armamento/movimientos/bajas/`` registra una baja (individual o en bloque).
    """

    queryset = (
        MovimientoInventario.objects.select_related("registrado_por")
        .prefetch_related("items")
        .order_by("-creado_en", "-id")
    )
    serializer_class = MovimientoInventarioSerializer
    permission_classes = [EsAdministrador]
    filterset_fields = ["tipo", "documento_tipo"]
    search_fields = [
        "motivo",
        "documento_numero",
        "documento_referencia",
        "items__numero_serie",
        "items__modelo",
        "items__tipo_nombre",
    ]

    def filter_queryset(self, queryset):
        # La búsqueda por ítems produce joins que pueden duplicar filas.
        return super().filter_queryset(queryset).distinct()

    @action(detail=False, methods=["post"], url_path="altas")
    def altas(self, request: Request) -> Response:
        """POST /api/armamento/movimientos/altas/ — ingresa material al inventario."""
        input_serializer = AltaMovimientoInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        datos = dict(input_serializer.validated_data)
        items = [AltaInventarioItemDTO(**item) for item in datos.pop("items")]
        dto = RegistrarMovimientoDTO(items=items, **datos)
        try:
            movimiento = MovimientoInventarioService.registrar_alta(dto, request.user)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        movimiento = self.get_queryset().get(pk=movimiento.pk)
        return Response(
            MovimientoInventarioSerializer(movimiento).data, status=201
        )

    @action(detail=False, methods=["post"], url_path="bajas")
    def bajas(self, request: Request) -> Response:
        """POST /api/armamento/movimientos/bajas/ — egresa material del inventario."""
        input_serializer = BajaMovimientoInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        datos = dict(input_serializer.validated_data)
        items = [BajaInventarioItemDTO(**item) for item in datos.pop("items")]
        dto = RegistrarMovimientoDTO(items=items, **datos)
        try:
            movimiento = MovimientoInventarioService.registrar_baja(dto, request.user)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        movimiento = self.get_queryset().get(pk=movimiento.pk)
        return Response(
            MovimientoInventarioSerializer(movimiento).data, status=201
        )
