"""
Middleware de auditoría y seguridad para SIGARM.

Registra de forma transparente cada petición HTTP procesada por la API,
identificando al efectivo autenticado (vía token de `SesionActiva`,
FASE 2) y persistiendo la traza mediante `AuditoriaService`.

Se instala en `MIDDLEWARE` durante la FASE 5 (config/settings).
"""

from __future__ import annotations

import time
from typing import Callable

from django.http import HttpRequest, HttpResponse

from apps.auditoria.services import AuditoriaService, RegistroAuditoriaDTO
from apps.autenticacion.services import AutenticacionBiometricaError, AutenticacionService

HEADER_TOKEN_SESION: str = "X-SIGARM-Token"


class AuditoriaMiddleware:
    """
    Middleware que audita cada petición entrante a la API de SIGARM.

    Responsabilidades:
    - Medir el tiempo de procesamiento de la petición.
    - Resolver al efectivo autenticado a partir del token de sesión
      (header `X-SIGARM-Token`), sin bloquear la petición si es inválido
      (la autorización específica de cada endpoint es responsabilidad
      de las vistas/permissions de DRF).
    - Persistir un `RegistroAuditoria` por cada petición procesada.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        inicio = time.monotonic()

        personal_id = self._resolver_personal_id(request)

        response = self.get_response(request)

        duracion_ms = int((time.monotonic() - inicio) * 1000)

        # Solo se audita tráfico de la API; se ignoran assets estáticos/admin
        # para no saturar la bitácora con ruido irrelevante.
        if request.path.startswith("/api/"):
            AuditoriaService.registrar_peticion(
                RegistroAuditoriaDTO(
                    metodo=request.method or "GET",
                    ruta=request.path,
                    codigo_respuesta=response.status_code,
                    personal_id=personal_id,
                    ip_origen=self._obtener_ip_origen(request),
                    user_agent=request.META.get("HTTP_USER_AGENT", ""),
                    duracion_ms=duracion_ms,
                )
            )

        return response

    @staticmethod
    def _resolver_personal_id(request: HttpRequest) -> int | None:
        """
        Intenta resolver el efectivo autenticado a partir del token de
        sesión enviado en el header `X-SIGARM-Token`. No lanza excepciones:
        si el token es inválido/expirado, simplemente se audita como anónimo.
        """
        token = request.headers.get(HEADER_TOKEN_SESION)
        if not token:
            return None
        try:
            personal = AutenticacionService.validar_sesion(token)
            return personal.pk
        except AutenticacionBiometricaError:
            return None

    @staticmethod
    def _obtener_ip_origen(request: HttpRequest) -> str | None:
        """Obtiene la IP real del cliente, considerando proxies/balanceadores."""
        forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR")
