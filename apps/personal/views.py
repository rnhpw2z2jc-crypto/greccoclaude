"""
Vistas de la aplicación `personal`.

Las vistas NO contienen lógica de negocio: delegan a `PersonalService`
(FASE 1) y usan los serializers solo para (de)serializar JSON.
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from apps.core.permissions import EsAdministrador, PuedeOperar
from rest_framework.request import Request
from rest_framework.response import Response

from apps.afectaciones.reportes import generar_pdf_acta_compromiso
from apps.operaciones.serializers import RegistrarNovedadManualInputSerializer
from apps.personal.models import (
    Categoria, Grado, Personal, RetiroPersonal,
)
from apps.personal.serializers import (
    ActualizarPersonalInputSerializer,
    ActaCompromisoInputSerializer,
    CategoriaSerializer,
    FirmaActaInputSerializer,
    GradoSerializer,
    PersonalSerializer,
    RegistrarPersonalInputSerializer,
    RetiroPersonalInputSerializer,
    RetiroPersonalSerializer,
)
from apps.personal.services import (
    ActualizarPersonalDTO,
    ActaCompromisoService,
    PersonalService,
    RegistroPersonalDTO,
    RetiroPersonalDTO,
    RetiroPersonalItemDTO,
    RetiroPersonalService,
)


def _personal_actual(request: Request) -> Personal | None:
    """
    Resuelve el efectivo autenticado al modelo `Personal`.

    `request.user` llega envuelto en un SimpleLazyObject, que Django no acepta
    como valor de una FK; por eso se busca la fila real por su pk (el modelo
    `Personal` es el usuario del sistema, ver models.py).
    """
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return None
    return Personal.objects.filter(pk=usuario.pk).first()


class CategoriaViewSet(viewsets.ModelViewSet):
    """CRUD simple de catálogo. Sin reglas de negocio complejas."""

    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer
    permission_classes = [PuedeOperar]


class GradoViewSet(viewsets.ModelViewSet):
    """CRUD simple de catálogo. Sin reglas de negocio complejas."""

    queryset = Grado.objects.select_related("categoria").all()
    serializer_class = GradoSerializer
    permission_classes = [PuedeOperar]


class PersonalViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Expone el personal en modo LECTURA vía ModelViewSet estándar (list/retrieve).
    La escritura (creación) pasa obligatoriamente por `PersonalService`
    mediante la acción custom `registrar`, para aplicar las validaciones
    de negocio (unicidad CIP/DNI, coherencia grado-categoría).
    """

    from django.db.models import Count, Q

    queryset = (
        Personal.objects.select_related("categoria", "grado")
        .annotate(
            _afectaciones_activas=Count(
                "afectaciones", filter=Q(afectaciones__estado="ACTIVA"), distinct=True
            ),
            _equipo_en_servicio=Count(
                "movimientos_equipo",
                filter=Q(movimientos_equipo__estado_salida="EN_SERVICIO"),
                distinct=True,
            ),
        )
        .order_by("apellidos", "id")
    )
    serializer_class = PersonalSerializer
    permission_classes = [PuedeOperar]
    filterset_fields = ["estado", "categoria", "grado"]
    search_fields = [
        "cip",
        "dni",
        "nombres",
        "apellidos",
        "grado__nombre",
        "categoria__nombre",
        "estado",
    ]

    @action(detail=False, methods=["get"], url_path="novedades")
    def novedades(self, request: Request) -> Response:
        """
        GET /api/personal/personal/novedades/

        Lista los efectivos con novedad/faltante pendiente, la observación
        vigente y el estado del cronómetro de regularización (7 días).
        """
        return Response(PersonalService.listar_novedades())

    @action(detail=False, methods=["post"], url_path="registrar-novedad")
    def registrar_novedad(self, request: Request) -> Response:
        """
        POST /api/personal/personal/registrar-novedad/

        Registra una novedad/faltante manual desde la plataforma (control
        diario), sin necesidad de internar un equipo. Marca al efectivo con
        novedad pendiente y arranca el mismo plazo de regularización de 7 días.
        """
        entrada = RegistrarNovedadManualInputSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        personal = Personal.objects.filter(pk=datos["personal_id"]).first()
        if personal is None:
            return Response(
                {"error": [f"No existe personal con id={datos['personal_id']}."]},
                status=400,
            )

        # Import local: `operaciones.services` usa `personal.services`, y el
        # import de nivel superior cerraría un ciclo.
        from apps.operaciones.services import NovedadInternamientoService

        try:
            creadas = NovedadInternamientoService.registrar_manual(
                personal=personal,
                tipo=datos["tipo"],
                descripcion=datos["descripcion"],
                cantidad=datos.get("cantidad", 1),
                equipamiento_id=datos.get("equipamiento_id"),
                detectado_por=_personal_actual(request) or personal,
                observaciones=datos.get("observaciones", ""),
            )
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(
            {
                "personal_id": personal.id,
                "total": len(creadas),
                "novedades": [n.id for n in creadas],
            },
            status=201,
        )

    @action(detail=False, methods=["get"], url_path="acta-compromiso/convocatoria")
    def acta_convocatoria(self, request: Request) -> Response:
        """
        GET /api/personal/personal/acta-compromiso/convocatoria/

        Lista los efectivos que deben firmar un acta de compromiso: los que
        tienen novedad/faltante abierto o devolución vencida.
        """
        return Response(ActaCompromisoService.elegibles_para_convocar())

    @action(detail=False, methods=["get"], url_path="encargados")
    def encargados(self, request: Request) -> Response:
        """
        GET /api/personal/personal/encargados/

        Encargados que pueden constatar la falta y conceder el plazo del acta.
        """
        return Response(ActaCompromisoService.listar_encargados())

    @action(detail=False, methods=["get"], url_path="actas-compromiso")
    def actas(self, request: Request) -> Response:
        """GET /api/personal/personal/actas-compromiso/ — historial de actas emitidas."""
        actas = ActaCompromisoService.listar()
        return Response([ActaCompromisoService.serializar(a) for a in actas])

    @action(detail=False, methods=["post"], url_path="emitir-acta-compromiso")
    def emitir_acta(self, request: Request) -> Response:
        """
        POST /api/personal/personal/emitir-acta-compromiso/

        Emite un acta de compromiso y guarda el respaldo digital en la BD.
        Sin `personal_ids` se convoca a todos los que tengan novedades o
        devoluciones pendientes.
        """
        entrada = ActaCompromisoInputSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        try:
            encargado = None
            if datos.get("encargado_id"):
                encargado = Personal.objects.filter(pk=datos["encargado_id"]).first()
                if encargado is None:
                    return Response(
                        {"error": [f"No existe personal con id={datos['encargado_id']}."]},
                        status=400,
                    )

            acta = ActaCompromisoService.emitir(
                personal_ids=list(datos.get("personal_ids") or []),
                plazo_dias=datos.get("plazo_dias"),
                motivo=datos.get("motivo", ""),
                lugar=datos.get("lugar") or "Lima",
                generado_por=_personal_actual(request),
                encargado=encargado,
            )
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        acta = ActaCompromisoService.obtener(acta.id)
        return Response(ActaCompromisoService.serializar(acta), status=201)

    @action(detail=True, methods=["get"], url_path="acta-compromiso")
    def acta_detalle(self, request: Request, pk: str | None = None) -> Response:
        """
        GET /api/personal/personal/{id}/acta-compromiso/

        Detalle de un acta con sus participantes y el estado de cada firma.
        """
        try:
            acta = ActaCompromisoService.obtener(int(pk))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)
        return Response(ActaCompromisoService.serializar(acta))

    @action(detail=True, methods=["get"], url_path="acta-compromiso/pdf")
    def acta_pdf(self, request: Request, pk: str | None = None) -> HttpResponse:
        """
        GET /api/personal/personal/{id}/acta-compromiso/pdf/

        Descarga el PDF del acta de compromiso (respaldo digital para imprimir
        y recoger las firmas).
        """
        try:
            acta = ActaCompromisoService.obtener(int(pk))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        buffer = generar_pdf_acta_compromiso(acta)
        nombre = f"{acta.codigo}.pdf"
        respuesta = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta

    @action(detail=True, methods=["post"], url_path="acta-compromiso/firmar")
    def acta_firmar(self, request: Request, pk: str | None = None) -> Response:
        """
        POST /api/personal/personal/{id}/acta-compromiso/firmar/

        Registra la firma de un participante del acta.
        """
        entrada = FirmaActaInputSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)

        try:
            acta = ActaCompromisoService.registrar_firma(
                acta_id=int(pk),
                personal_id=entrada.validated_data["personal_id"],
                firmado_por=_personal_actual(request),
                observacion=entrada.validated_data.get("observacion", ""),
            )
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        acta = ActaCompromisoService.obtener(acta.id)
        return Response(ActaCompromisoService.serializar(acta))

    @action(detail=True, methods=["post"], url_path="regularizar")
    def regularizar(self, request: Request, pk: str | None = None) -> Response:
        """
        POST /api/personal/personal/{id}/regularizar/

        Cierra la novedad del efectivo y detiene el cronómetro de 7 días.
        """
        try:
            personal = PersonalService.regularizar_novedad(int(pk))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(PersonalSerializer(personal).data, status=200)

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

    @action(detail=True, methods=["put", "patch"], url_path="actualizar")
    def actualizar(self, request: Request, pk: str | None = None) -> Response:
        """
        PUT/PATCH /api/personal/personal/{id}/actualizar/

        Edita los datos de un efectivo existente.
        """
        input_serializer = ActualizarPersonalInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        datos = input_serializer.validated_data
        dto = ActualizarPersonalDTO(personal_id=int(pk), **datos)

        try:
            personal = PersonalService.actualizar_personal(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(PersonalSerializer(personal).data, status=200)

    @action(detail=True, methods=["delete"], url_path="eliminar")
    def eliminar(self, request: Request, pk: str | None = None) -> Response:
        """
        DELETE /api/personal/personal/{id}/eliminar/

        Elimina un efectivo (bloqueado si tiene afectaciones registradas).
        """
        try:
            PersonalService.eliminar_personal(int(pk))
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(status=204)


class RetiroPersonalViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Bitácora de bajas de personal (retiro del sistema).

    La creación se realiza por la acción custom ``registrar`` (POST) para
    aplicar las reglas de negocio: bloqueo de equipos en custodia o en
    servicio, sin duplicados y sin personal ya retirado.
    """

    from django.db.models import Count

    queryset = (
        RetiroPersonal.objects.select_related("registrado_por")
        .prefetch_related("items")
        .annotate(total_personas=Count("items"))
        .order_by("-creado_en")
    )
    serializer_class = RetiroPersonalSerializer
    permission_classes = [EsAdministrador]
    filterset_fields = ["motivo_tipo", "documento_tipo"]
    search_fields = [
        "motivo",
        "documento_numero",
        "documento_referencia",
        "items__cip",
        "items__apellidos",
        "items__nombres",
        "unidad_destino",
    ]

    def create(self, request: Request) -> Response:
        """POST /api/personal/retiros/ — registra una baja de personal."""
        entrada = RetiroPersonalInputSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        registrado_por = _personal_actual(request)
        dto = RetiroPersonalDTO(
            motivo_tipo=datos["motivo_tipo"],
            unidad_destino=datos.get("unidad_destino", ""),
            documento_tipo=datos["documento_tipo"],
            documento_numero=datos["documento_numero"],
            documento_fecha=datos["documento_fecha"],
            documento_referencia=datos.get("documento_referencia", ""),
            motivo=datos["motivo"],
            observaciones=datos.get("observaciones", ""),
            registrado_por_id=registrado_por.id if registrado_por else None,
            items=tuple(
                RetiroPersonalItemDTO(
                    personal_id=it["personal_id"],
                    observacion=it.get("observacion", ""),
                )
                for it in datos["items"]
            ),
        )

        try:
            retiro = RetiroPersonalService.registrar(dto)
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        retiro = self.get_queryset().get(pk=retiro.pk)
        return Response(self.get_serializer(retiro).data, status=201)
