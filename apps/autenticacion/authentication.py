"""
Clase de autenticación DRF basada en el sistema de `SesionActiva` de SIGARM.

Permite que las vistas de DRF usen `request.user`/`request.auth` a partir
del header `X-SIGARM-Token`, reutilizando `AutenticacionService.validar_sesion`
(FASE 2) sin depender del sistema de tokens nativo de Django.
"""

from __future__ import annotations

from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from apps.autenticacion.services import AutenticacionBiometricaError, AutenticacionService
from apps.personal.models import Personal

HEADER_TOKEN_SESION: str = "X-SIGARM-Token"


class SesionActivaAuthentication(BaseAuthentication):
    """Autentica peticiones DRF validando el token de `SesionActiva` de SIGARM."""

    def authenticate(self, request) -> tuple[Personal, str] | None:
        token = request.headers.get(HEADER_TOKEN_SESION)
        if not token:
            return None  # Deja que otras clases de auth (o AllowAny) decidan.

        try:
            personal = AutenticacionService.validar_sesion(token)
        except AutenticacionBiometricaError as exc:
            raise AuthenticationFailed(str(exc)) from exc

        return (personal, token)
