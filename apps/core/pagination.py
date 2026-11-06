"""Paginación por defecto de la API de SIGARM.

Permite sobreescribir el tamaño de página por request vía `?page_size=N`
(sin el cual se usa el default de 25). Así el frontend SPA puede pedir
listados completos (`page_size=1000`) sin tocar la configuración global.
"""

from __future__ import annotations

from rest_framework.pagination import PageNumberPagination


class SigarmPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 5000