"""
Manejador de excepciones global de DRF para SIGARM.

Traduce las `ValidationError` de Django (lanzadas desde la capa de
servicios en todas las fases) a un formato JSON de error consistente,
en lugar del error 500 genérico que produciría DRF por defecto.
"""

from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def sigarm_exception_handler(exc: Exception, context: dict) -> Response | None:
    """
    Intercepta `ValidationError` de Django (usadas en todos los `services.py`
    de SIGARM) y las serializa como HTTP 400 con estructura JSON uniforme.
    """
    if isinstance(exc, DjangoValidationError):
        detalle = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        return Response({"error": detalle}, status=status.HTTP_400_BAD_REQUEST)

    return exception_handler(exc, context)
