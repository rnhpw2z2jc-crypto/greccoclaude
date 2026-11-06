"""
Vistas de la aplicación `autenticacion`.

Al ser un flujo de ACCIONES (no CRUD de un modelo), se implementa con
`APIView` en lugar de `ModelViewSet`. Toda la lógica reside en
`AutenticacionService` / `BiometriaService` (FASE 2).
"""

from __future__ import annotations

from django.contrib import auth as django_auth
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import PuedeOperar
from apps.autenticacion.serializers import (
    AutenticarInputSerializer,
    CerrarSesionInputSerializer,
    EnrolarHuellaInputSerializer,
    SesionActivaSerializer,
)
from apps.autenticacion.services import (
    AutenticacionBiometricaError,
    AutenticacionService,
    BiometriaService,
    IntentoAutenticacionDTO,
)


class AutenticarView(APIView):
    """
    POST /api/autenticacion/login/

    Endpoint público (no requiere sesión previa, obviamente): recibe CIP
    y contraseña, y emite un token de `SesionActiva` si todo es válido.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "autenticacion"

    def post(self, request: Request) -> Response:
        input_serializer = AutenticarInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        datos = input_serializer.validated_data

        dto = IntentoAutenticacionDTO(
            cip=datos["cip"],
            password=datos["password"],
            ip_origen=self._obtener_ip(request),
            dispositivo=datos.get("dispositivo"),
        )

        try:
            sesion = AutenticacionService.autenticar(dto)
        except AutenticacionBiometricaError as exc:
            return Response({"error": str(exc)}, status=401)

        # Login unificado: si el efectivo tiene cuenta staff en el panel
        # administrativo (auth.User con username == CIP), se crea también la
        # sesión de Django Admin, de modo que /admin/ abre sin re-login.
        self._crear_sesion_admin(request, datos["cip"], datos["password"])

        return Response(SesionActivaSerializer(sesion).data, status=200)

    @staticmethod
    def _crear_sesion_admin(request: Request, cip: str, password: str) -> None:
        try:
            admin_user = User.objects.get(username=cip, is_staff=True, is_active=True)
        except User.DoesNotExist:
            return
        if admin_user.check_password(password):
            django_auth.login(request, admin_user)

    @staticmethod
    def _obtener_ip(request: Request) -> str | None:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR")


class CerrarSesionView(APIView):
    """POST /api/autenticacion/logout/ — invalida el token de sesión actual."""

    permission_classes = [PuedeOperar]

    def post(self, request: Request) -> Response:
        input_serializer = CerrarSesionInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        cerrada = AutenticacionService.cerrar_sesion(
            input_serializer.validated_data["token"]
        )
        if not cerrada:
            return Response({"error": "Token inválido o ya cerrado."}, status=400)

        return Response({"mensaje": "Sesión cerrada correctamente."}, status=200)


class EnrolarHuellaView(APIView):
    """
    POST /api/autenticacion/enrolar-huella/

    Requiere sesión activa (típicamente de un operador administrativo del
    SAM DIROPESP) para enrolar/actualizar la huella de un efectivo.
    """

    permission_classes = [PuedeOperar]

    def post(self, request: Request) -> Response:
        input_serializer = EnrolarHuellaInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        datos = input_serializer.validated_data

        try:
            personal = BiometriaService.enrolar_huella(
                personal_id=datos["personal_id"],
                huella_hash=datos["huella_hash"],
            )
        except ValidationError as exc:
            return Response({"error": exc.messages}, status=400)

        return Response(
            {"mensaje": f"Huella enrolada correctamente para CIP {personal.cip}."},
            status=200,
        )
