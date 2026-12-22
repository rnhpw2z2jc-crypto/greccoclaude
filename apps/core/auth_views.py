"""
Autenticación JSON para la SPA (SIGARM frontend).

Reutiliza la sesión de Django del panel administrativo: la SPA hace login
con el mismo usuario técnico del admin (User+password) y consume la API
REST con la cookie de sesión del navegador (`SessionAuthentication` es
fallback ya configurado en DRF). El flujo CSRF es automático vía axios
(csrfCookieName=csrftoken + xsrfHeaderName=X-CSRFToken).
"""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import DatabaseError, connection
from django.views.decorators.csrf import ensure_csrf_cookie, csrf_protect
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


def _autenticar(request, username: str, password: str):
    """Ejecuta `authenticate` y, si la conexión a la BD estaba rota (p. ej.
    una conexión inactiva cerrada por el pooler de Supabase), la descarta y
    reintenta una sola vez con una conexión nueva.
    """
    try:
        return authenticate(request, username=username, password=password)
    except DatabaseError:
        connection.close()
        return authenticate(request, username=username, password=password)


def _datos_usuario(user: User) -> dict:
    from apps.core.permissions import puede_operar, rol_de

    return {
        "id": user.id,
        "username": user.username,
        "nombre": user.get_full_name() or user.username,
        "email": user.email,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
        "rol": rol_de(user),
        "puede_operar": puede_operar(user),
    }


@method_decorator(ensure_csrf_cookie, name="dispatch")
class MeView(APIView):
    """GET /api/auth/me/ — usuario autenticado (o 401). Setea la cookie CSRF."""

    permission_classes = [AllowAny]

    def get(self, request):
        if request.user.is_authenticated:
            return Response({"user": _datos_usuario(request.user)})
        return Response({"error": "No autenticado."}, status=status.HTTP_401_UNAUTHORIZED)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    """POST /api/auth/login/ — inicia sesión del usuario técnico del admin."""

    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get("username", "").strip()
        password = request.data.get("password", "")
        if not username or not password:
            return Response(
                {"error": "Usuario y contraseña son obligatorios."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = _autenticar(request, username, password)
        if user is None:
            return Response(
                {"error": "Usuario o contraseña incorrectos."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {"error": "Cuenta desactivada."},
                status=status.HTTP_403_FORBIDDEN,
            )
        login(request, user)
        return Response({"user": _datos_usuario(user)})


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    """POST /api/auth/logout/ — cierra la sesión del navegador."""

    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)
        return Response({"ok": True})