"""Vistas de la aplicación `operaciones`.

Delegan toda la lógica de negocio a `apps.operaciones.services` y exponen
los endpoints REST del módulo: servicios diarios, comisiones, movimientos,
internamientos y reportes.
"""

from __future__ import annotations

import os
import tempfile

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action, api_view, permission_classes
from apps.core.permissions import PuedeOperar
from rest_framework.request import Request
from rest_framework.response import Response

from apps.operaciones.models import (
    ComisionServicio,
    InternamientoEquipo,
    MovimientoEquipo,
    NovedadInternamiento,
    ServicioDiario,
)
from apps.operaciones.parsers import ParserError, parse_comision, parse_servicio
from apps.operaciones.plantillas import (
    generar_plantilla_comision,
    generar_plantilla_servicio,
)
from apps.operaciones.serializers import (
    AbrirServicioInputSerializer,
    AgregarEquipoInputSerializer,
    BajaDefinitivaInputSerializer,
    CancelarComisionInputSerializer,
    CerrarServicioInputSerializer,
    ComisionInputSerializer,
    ComisionServicioSerializer,
    FinalizarComisionInputSerializer,
    IniciarComisionInputSerializer,
    InternamientoEquipoSerializer,
    InternamientoInputSerializer,
    MovimientoEquipoSerializer,
    NovedadInternamientoInputSerializer,
    NovedadInternamientoSerializer,
    NovedadRegularizarInputSerializer,
    ReingresarInputSerializer,
    RelevarPersonalInputSerializer,
    RetornoMovimientoInputSerializer,
    ServicioDiarioSerializer,
    TipoServicioSerializer,
)
from apps.operaciones.reportes import (
    generar_excel_servicio_diario,
    generar_pdf_comision_cierre,
    generar_pdf_comision_inicio,
    generar_pdf_comision_seguimiento,
    generar_pdf_servicio_diario,
)
from apps.operaciones.services import (
    AbrirServicioDTO,
    ComisionService,
    InternamientoDTO,
    InternamientoService,
    MovimientoInputDTO,
    NovedadInternamientoDTO,
    NovedadInternamientoService,
    RetornoEquipoDTO,
    ServicioDiarioService,
)
from apps.personal.models import Personal


def _archivo(buffer, nombre: str, content_type: str) -> HttpResponse:
    respuesta = HttpResponse(buffer.getvalue(), content_type=content_type)
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return respuesta


def _errores(exc: ValidationError) -> Response:
    return Response({"error": exc.messages}, status=400)


class ServicioDiarioViewSet(viewsets.ReadOnlyModelViewSet):
    """Servicios Diarios: lectura; la apertura/cierre van por acciones custom."""

    queryset = ServicioDiario.objects.select_related(
        "grupo", "tipo_servicio", "abierto_por", "cerrado_por", "autorizado_por"
    ).prefetch_related("movimientos", "movimientos__equipamiento", "movimientos__personal")
    serializer_class = ServicioDiarioSerializer
    permission_classes = [PuedeOperar]
    filterset_fields = ["fecha", "grupo", "turno", "estado"]
    search_fields = ["abierto_por__cip", "abierto_por__apellidos"]

    @action(detail=False, methods=["post"], url_path="abrir")
    def abrir(self, request: Request) -> Response:
        """POST /api/operaciones/servicios/abrir/ — abre un servicio diario."""
        s = AbrirServicioInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        dto = AbrirServicioDTO(
            fecha=datos.get("fecha"),
            grupo=datos.get("grupo", "ALFA"),
            turno=datos.get("turno"),
            tipo_servicio_id=datos.get("tipo_servicio_id"),
            abierto_por_id=datos["abierto_por_id"],
            autorizado_por_id=datos["autorizado_por_id"],
            observaciones=datos.get("observaciones", ""),
            movimientos=tuple(
                MovimientoInputDTO(**m)
                for m in datos.get("movimientos", [])
            ),
        )
        try:
            servicio = ServicioDiarioService.abrir(dto)
        except ValidationError as exc:
            return _errores(exc)
        return Response(ServicioDiarioSerializer(servicio).data, status=201)

    @action(detail=True, methods=["post"], url_path="cerrar")
    def cerrar(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/servicios/{id}/cerrar/ — cierra el servicio."""
        s = CerrarServicioInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        estados = {
            int(mov_id): RetornoEquipoDTO(**datos_ret)
            for mov_id, datos_ret in datos.get("estados_retorno", {}).items()
        }
        try:
            servicio = ServicioDiarioService.cerrar(
                int(pk),
                cerrado_por_id=datos["cerrado_por_id"],
                estados_retorno=estados,
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(ServicioDiarioSerializer(servicio).data, status=200)

    @action(detail=True, methods=["post"], url_path="agregar-equipo")
    def agregar_equipo(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/servicios/{id}/agregar-equipo/ — refuerzo."""
        s = AgregarEquipoInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        movimientos = [MovimientoInputDTO(**m) for m in datos["movimientos"]]
        try:
            creados = ServicioDiarioService.agregar_equipo(
                int(pk), movimientos, autorizado_por_id=datos["autorizado_por_id"]
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(MovimientoEquipoSerializer(creados, many=True).data, status=201)

    @action(detail=False, methods=["get"], url_path="precargar")
    def precargar(self, request: Request) -> Response:
        """GET /api/operaciones/servicios/precargar/?grupo=ALFA — precarga sugerida."""
        grupo = request.query_params.get("grupo", "ALFA")
        turno = request.query_params.get("turno", "DIA")
        return Response(ServicioDiarioService.precargar_afectaciones(grupo, turno))

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request: Request, pk: str | None = None) -> HttpResponse:
        """GET /api/operaciones/servicios/{id}/pdf/ — Relación de Servicio Diario."""
        servicio = get_object_or_404(ServicioDiario.objects.select_related("abierto_por"), pk=pk)
        buffer = generar_pdf_servicio_diario(servicio)
        nombre = f"servicio_diario_{servicio.fecha.isoformat()}_{servicio.grupo.nombre}.pdf"
        return _archivo(buffer, nombre, "application/pdf")

    @action(detail=True, methods=["get"], url_path="excel")
    def excel(self, request: Request, pk: str | None = None) -> HttpResponse:
        """GET /api/operaciones/servicios/{id}/excel/ — Relación en Excel."""
        servicio = get_object_or_404(ServicioDiario, pk=pk)
        buffer = generar_excel_servicio_diario(servicio)
        nombre = f"servicio_diario_{servicio.fecha.isoformat()}_{servicio.grupo.nombre}.xlsx"
        content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        return _archivo(buffer, nombre, content_type)


class ComisionViewSet(viewsets.ModelViewSet):
    queryset = ComisionServicio.objects.select_related(
        "responsable", "autorizado_por"
    ).prefetch_related("movimientos", "movimientos__equipamiento", "movimientos__personal")
    serializer_class = ComisionServicioSerializer
    permission_classes = [PuedeOperar]
    filterset_fields = ["estado", "departamento", "fecha_inicio"]
    search_fields = ["codigo", "destino", "responsable__cip"]

    def create(self, request: Request, *args, **kwargs):
        s = ComisionInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        comision = ComisionServicio.objects.create(**s.validated_data)
        headers = self.get_success_headers(s.data)
        return Response(
            ComisionServicioSerializer(comision).data, status=201, headers=headers
        )

    @action(detail=True, methods=["post"], url_path="iniciar")
    def iniciar(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/comisiones/{id}/iniciar/ — estado EN_CURSO."""
        s = IniciarComisionInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        movimientos = [MovimientoInputDTO(**m) for m in datos.get("movimientos", [])]
        try:
            comision = ComisionService.iniciar(
                int(pk), movimientos, autorizado_por_id=datos["autorizado_por_id"]
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(ComisionServicioSerializer(comision).data, status=200)

    @action(detail=True, methods=["post"], url_path="finalizar")
    def finalizar(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/comisiones/{id}/finalizar/ — cierre."""
        s = FinalizarComisionInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        estados = {
            int(mov_id): RetornoEquipoDTO(**datos_ret)
            for mov_id, datos_ret in datos.get("estados_retorno", {}).items()
        }
        try:
            comision = ComisionService.finalizar(
                int(pk),
                usuario_id=datos["usuario_id"],
                estados_retorno=estados,
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(ComisionServicioSerializer(comision).data, status=200)

    @action(detail=True, methods=["post"], url_path="cancelar")
    def cancelar(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/comisiones/{id}/cancelar/ — cancela la comisión."""
        s = CancelarComisionInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data
        try:
            comision = ComisionService.cancelar(
                int(pk), usuario_id=datos["usuario_id"], motivo=datos.get("motivo", "")
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(ComisionServicioSerializer(comision).data, status=200)

    @action(detail=True, methods=["post"], url_path="agregar-equipo")
    def agregar_equipo(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/comisiones/{id}/agregar-equipo/ — refuerzo."""
        s = AgregarEquipoInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        movimientos = [MovimientoInputDTO(**m) for m in datos["movimientos"]]
        try:
            creados = ComisionService.agregar_equipo(
                int(pk), movimientos, autorizado_por_id=datos["autorizado_por_id"]
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(MovimientoEquipoSerializer(creados, many=True).data, status=201)

    @action(detail=True, methods=["post"], url_path="relevar-personal")
    def relevar_personal(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/comisiones/{id}/relevar-personal/ — cambia portador."""
        s = RelevarPersonalInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        mov_id = request.data.get("movimiento_id")
        if not mov_id:
            return Response({"error": ["movimiento_id es obligatorio"]}, status=400)
        try:
            nuevo_mov = ComisionService.relevar_personal(
                int(pk),
                movimiento_id=int(mov_id),
                nuevo_personal_id=datos["nuevo_personal_id"],
                usuario_id=datos["usuario_id"],
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(MovimientoEquipoSerializer(nuevo_mov).data, status=200)

    @action(detail=True, methods=["get"], url_path="pdf/inicio")
    def pdf_inicio(self, request: Request, pk: str | None = None) -> HttpResponse:
        """GET /api/operaciones/comisiones/{id}/pdf/inicio/ — Acta de inicio."""
        comision = get_object_or_404(ComisionServicio, pk=pk)
        buffer = generar_pdf_comision_inicio(comision)
        nombre = f"{comision.codigo}_acta_inicio.pdf"
        return _archivo(buffer, nombre, "application/pdf")

    @action(detail=True, methods=["get"], url_path="pdf/seguimiento")
    def pdf_seguimiento(self, request: Request, pk: str | None = None) -> HttpResponse:
        """GET /api/operaciones/comisiones/{id}/pdf/seguimiento/ — Reporte semanal."""
        comision = get_object_or_404(ComisionServicio, pk=pk)
        buffer = generar_pdf_comision_seguimiento(comision)
        nombre = f"{comision.codigo}_seguimiento.pdf"
        return _archivo(buffer, nombre, "application/pdf")

    @action(detail=True, methods=["get"], url_path="pdf/cierre")
    def pdf_cierre(self, request: Request, pk: str | None = None) -> HttpResponse:
        """GET /api/operaciones/comisiones/{id}/pdf/cierre/ — Acta de cierre."""
        comision = get_object_or_404(ComisionServicio, pk=pk)
        buffer = generar_pdf_comision_cierre(comision)
        nombre = f"{comision.codigo}_acta_cierre.pdf"
        return _archivo(buffer, nombre, "application/pdf")


class MovimientoEquipoViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = MovimientoEquipo.objects.select_related(
        "personal", "equipamiento", "equipamiento__tipo", "servicio_diario", "comision"
    ).all()
    serializer_class = MovimientoEquipoSerializer
    permission_classes = [PuedeOperar]
    filterset_fields = ["estado_salida", "personal", "equipamiento", "servicio_diario", "comision"]
    search_fields = [
        "equipamiento__numero_serie", "personal__cip", "personal__apellidos",
    ]

    @action(detail=True, methods=["post"], url_path="retorno")
    def retorno(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/movimientos/{id}/retorno/ — retorno individual."""
        s = RetornoMovimientoInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data

        try:
            mov = MovimientoEquipo.objects.get(pk=pk)
        except MovimientoEquipo.DoesNotExist:
            return Response({"error": ["No existe el movimiento."]}, status=404)

        try:
            usuario = datos.get("verificado_por_id") or request.user.id
            from apps.operaciones.services import _aplicar_retorno
            from apps.personal.models import Personal

            _aplicar_retorno(
                mov,
                RetornoEquipoDTO(
                    estado=datos["estado"],
                    estado_bien=datos.get("estado_bien"),
                    obs=datos.get("obs", ""),
                    hora_retorno_real=datos.get("hora_retorno_real"),
                ),
                Personal.objects.get(pk=usuario),
            )
        except (ValidationError, MovimientoEquipo.DoesNotExist) as exc:
            if isinstance(exc, MovimientoEquipo.DoesNotExist):
                return Response({"error": ["Personal no válido."]}, status=400)
            return _errores(exc)
        return Response(MovimientoEquipoSerializer(mov).data, status=200)


class InternamientoViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = InternamientoEquipo.objects.select_related(
        "equipamiento", "equipamiento__tipo", "responsable_recepcion", "servicio_diario_ref", "comision_ref"
    ).prefetch_related(
        # Un solo query para los faltantes: la tabla los muestra y cuenta pendientes.
        "novedades__personal", "novedades__equipamiento", "novedades__detectado_por"
    ).order_by("-fecha_creacion", "-id")
    serializer_class = InternamientoEquipoSerializer
    permission_classes = [PuedeOperar]
    filterset_fields = ["estado", "tipo", "origen_internamiento", "equipamiento"]
    search_fields = [
        "equipamiento__numero_serie",
        "equipamiento__modelo",
        "equipamiento__marca",
        "equipamiento__lote_codigo",
        "equipamiento__tipo__nombre",
        "motivo",
        "documento_sustento",
        "observaciones",
        "estado",
        "tipo",
        "responsable_recepcion__cip",
    ]

    @action(detail=False, methods=["post"], url_path="registrar")
    def registrar(self, request: Request) -> Response:
        """POST /api/operaciones/internamientos/registrar/ — internar equipo.

        Acepta `novedades`: lista de faltantes detectados en la revisión
        (munición, accesorio faltante o accesorio distinto al establecido).
        Cada uno se atribuye al efectivo que tenía el equipo y le arranca su
        plazo de regularización, con lo que aparece en Novedades y en el acta.
        """
        s = InternamientoInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = dict(s.validated_data)
        novedades = [
            NovedadInternamientoDTO(
                tipo=n["tipo"],
                descripcion=n["descripcion"],
                cantidad=n.get("cantidad", 1),
                observaciones=n.get("observaciones", ""),
            )
            for n in datos.pop("novedades", []) or []
        ]
        dto = InternamientoDTO(**datos, novedades=tuple(novedades))
        try:
            intern = InternamientoService.internar(dto)
        except ValidationError as exc:
            return _errores(exc)
        intern = self.get_queryset().get(pk=intern.pk)
        return Response(InternamientoEquipoSerializer(intern).data, status=201)

    @action(detail=True, methods=["post"], url_path="novedades")
    def agregar_novedad(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/internamientos/{id}/novedades/ — añade un faltante.

        Permite registrar la novedad después de haber internado, para el caso en
        que el faltante se detecta en una revisión posterior del equipo ya
        ingresado.
        """
        s = NovedadInternamientoInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data
        try:
            intern = InternamientoEquipo.objects.select_related(
                "equipamiento", "responsable_recepcion"
            ).get(pk=pk)
        except InternamientoEquipo.DoesNotExist as exc:
            return Response({"error": [f"No existe internamiento con id={pk}."]}, status=404)
        try:
            NovedadInternamientoService.registrar_para_internamiento(
                internamiento=intern,
                novedades=[NovedadInternamientoDTO(**datos)],
                detectado_por=intern.responsable_recepcion,
            )
        except ValidationError as exc:
            return _errores(exc)
        intern.refresh_from_db()
        return Response(InternamientoEquipoSerializer(intern).data, status=201)

    @action(detail=False, methods=["get"], url_path="novedades-pendientes")
    def novedades_pendientes(self, request: Request) -> Response:
        """GET /api/operaciones/internamientos/novedades-pendientes/ — faltantes abiertos."""
        qs = (
            NovedadInternamiento.objects.filter(
                estado=NovedadInternamiento.Estado.PENDIENTE
            )
            .select_related(
                "personal", "equipamiento", "equipamiento__tipo",
                "detectado_por", "internamiento",
            )
            .order_by("-fecha_deteccion", "-id")
        )
        if personal_id := request.query_params.get("personal_id"):
            qs = qs.filter(personal_id=personal_id)
        return Response(NovedadInternamientoSerializer(qs, many=True).data)

    @action(detail=False, methods=["post"], url_path="novedades-regularizar")
    def regularizar_novedad(self, request: Request) -> Response:
        """POST /api/operaciones/internamientos/novedades-regularizar/.

        El id del faltante va en el cuerpo (no en la ruta) porque el router de
        DRF deja los parámetros con llaves literales en las acciones de lista.
        """
        s = NovedadRegularizarInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            usuario = Personal.objects.get(pk=s.validated_data["usuario_id"])
        except Personal.DoesNotExist:
            return Response({"error": ["El usuario indicado no existe."]}, status=400)
        try:
            novedad = NovedadInternamientoService.regularizar(
                int(s.validated_data["novedad_id"]), usuario
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(NovedadInternamientoSerializer(novedad).data, status=200)

    @action(detail=True, methods=["post"], url_path="reingresar")
    def reingresar(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/internamientos/{id}/reingresar/ — vuelve a DISPONIBLE."""
        s = ReingresarInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data
        try:
            intern = InternamientoService.reingresar(
                int(pk), usuario_id=datos["usuario_id"], observaciones=datos.get("observaciones", "")
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(InternamientoEquipoSerializer(intern).data, status=200)

    @action(detail=True, methods=["post"], url_path="baja-definitiva")
    def baja_definitiva(self, request: Request, pk: str | None = None) -> Response:
        """POST /api/operaciones/internamientos/{id}/baja-definitiva/."""
        s = BajaDefinitivaInputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = s.validated_data
        try:
            intern = InternamientoService.baja_definitiva(
                int(pk), usuario_id=datos["usuario_id"], motivo=datos["motivo"]
            )
        except ValidationError as exc:
            return _errores(exc)
        return Response(InternamientoEquipoSerializer(intern).data, status=200)


# ======================================================================
# Catálogos
# ======================================================================
@api_view(["GET"])
@permission_classes([PuedeOperar])
def tipos_servicio(request: Request) -> Response:
    """GET /api/operaciones/tipos/ — catálogo de tipos de servicio."""
    from apps.operaciones.models import TipoServicio

    qs = TipoServicio.objects.all()
    return Response(TipoServicioSerializer(qs, many=True).data)


# ======================================================================
# Reportes (versión JSON por ahora; PDF/Excel se añaden en Fase 2.5.5)
# ======================================================================
@api_view(["GET"])
@permission_classes([PuedeOperar])
def reporte_diario(request: Request) -> Response:
    """GET /api/operaciones/reportes/diario/?fecha=&grupo=&turno="""
    qs = ServicioDiario.objects.select_related(
        "grupo", "tipo_servicio", "abierto_por", "cerrado_por"
    )
    fecha = request.query_params.get("fecha")
    grupo = request.query_params.get("grupo")
    turno = request.query_params.get("turno")
    if fecha:
        qs = qs.filter(fecha=fecha)
    if grupo:
        qs = qs.filter(grupo__nombre=grupo)
    if turno:
        qs = qs.filter(turno=turno)
    return Response(ServicioDiarioSerializer(qs, many=True).data)


@api_view(["GET"])
@permission_classes([PuedeOperar])
def reporte_pendientes(request: Request) -> Response:
    """GET /api/operaciones/reportes/pendientes/ — equipos sin retorno."""
    movs = MovimientoEquipo.objects.filter(
        estado_salida=MovimientoEquipo.EstadoSalida.EN_SERVICIO,
        hora_retorno_prevista__lt=timezone.now(),
    ).select_related("personal", "equipamiento", "servicio_diario", "comision")
    payload = []
    for m in movs:
        payload.append(
            {
                "movimiento_id": m.pk,
                "equipamiento": str(m.equipamiento),
                "numero_serie": m.equipamiento.numero_serie,
                "personal": f"{m.personal.cip} - {m.personal.apellidos}, {m.personal.nombres}",
                "contexto": str(m.servicio_diario or m.comision or "—"),
                "hora_salida": m.hora_salida,
                "hora_retorno_prevista": m.hora_retorno_prevista,
            }
        )
    return Response({"pendientes": payload, "total": len(payload)})


@api_view(["GET"])
@permission_classes([PuedeOperar])
def historial_equipo(request: Request, equipo_id: int) -> Response:
    """GET /api/operaciones/reportes/historial-equipo/{id}/ — timeline."""
    from apps.afectaciones.models import Afectacion

    eventos = []
    for mov in (
        MovimientoEquipo.objects.filter(equipamiento_id=equipo_id)
        .select_related("personal", "servicio_diario", "comision")
        .order_by("hora_salida")
    ):
        eventos.append(
            {
                "fecha": mov.hora_salida,
                "tipo": "SERVICIO" if mov.servicio_diario else "COMISION",
                "contexto": str(mov.servicio_diario or mov.comision or "—"),
                "personal": f"{mov.personal.apellidos}, {mov.personal.nombres}",
                "estado_salida": mov.get_estado_salida_display(),
                "obs": mov.observaciones_retorno,
            }
        )
    for af in Afectacion.objects.filter(equipamiento_id=equipo_id).order_by("fecha_afectacion"):
        eventos.append(
            {
                "fecha": af.fecha_afectacion,
                "tipo": "AFECTACION",
                "contexto": f"Acto #{af.pk} {af.get_estado_display()}",
                "personal": f"{af.personal.apellidos}, {af.personal.nombres}",
                "estado_salida": af.get_estado_display(),
                "obs": af.observaciones,
            }
        )
    eventos.sort(key=lambda e: e["fecha"])
    return Response({"equipamiento_id": equipo_id, "eventos": eventos})


# ======================================================================
# Importación desde documento y plantillas (Fase 2.5.7)
# ======================================================================
def _guardar_y_parsear(request: Request, parser) -> Response:
    archivo = request.FILES.get("archivo")
    if archivo is None:
        return Response(
            {"error": ["Debe enviar el campo 'archivo' con el documento."]}, status=400
        )

    ext = os.path.splitext(archivo.name)[1].lower()
    fd, ruta = tempfile.mkstemp(suffix=ext)
    try:
        with os.fdopen(fd, "wb") as f:
            for chunk in archivo.chunks():
                f.write(chunk)
        try:
            resultado = parser(ruta)
        except ParserError as exc:
            return Response({"error": [str(exc)]}, status=400)
    finally:
        os.remove(ruta)

    return Response(resultado, status=200)


@api_view(["POST"])
@permission_classes([PuedeOperar])
def importar_servicio(request: Request) -> Response:
    """POST /api/operaciones/importar/servicio/ — sube .xlsx de Servicio Diario."""
    return _guardar_y_parsear(request, parse_servicio)


@api_view(["POST"])
@permission_classes([PuedeOperar])
def importar_comision(request: Request) -> Response:
    """POST /api/operaciones/importar/comision/ — sube .xlsx/.docx/.pdf de Comisión."""
    return _guardar_y_parsear(request, parse_comision)


@api_view(["GET"])
@permission_classes([PuedeOperar])
def descargar_plantilla_servicio(request: Request) -> HttpResponse:
    """GET /api/operaciones/plantillas/servicio/ — plantilla Excel descargable."""
    buffer = generar_plantilla_servicio()
    nombre = "plantilla_servicio_diario.xlsx"
    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return _archivo(buffer, nombre, content_type)


@api_view(["GET"])
@permission_classes([PuedeOperar])
def descargar_plantilla_comision(request: Request) -> HttpResponse:
    """GET /api/operaciones/plantillas/comision/ — plantilla Excel descargable."""
    buffer = generar_plantilla_comision()
    nombre = "plantilla_comision.xlsx"
    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return _archivo(buffer, nombre, content_type)