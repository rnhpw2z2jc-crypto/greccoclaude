"""
Enrutamiento raíz de SIGARM.

Cada aplicación expone sus propias rutas bajo `apps/<app>/urls.py`
(a definir en una fase posterior de vistas/API); este archivo solo
las agrupa bajo el prefijo `/api/`.
"""

from __future__ import annotations

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/personal/", include("apps.personal.urls")),
    path("api/armamento/", include("apps.armamento.urls")),
    path("api/autenticacion/", include("apps.autenticacion.urls")),
    path("api/afectaciones/", include("apps.afectaciones.urls")),
    path("api/auditoria/", include("apps.auditoria.urls")),
    path("api/alertas/", include("apps.alertas.urls")),
]