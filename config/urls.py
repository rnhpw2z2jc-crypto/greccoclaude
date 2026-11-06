"""Rutas raíz de SIGARM.

Cada aplicación expone sus propias rutas bajo `apps/<app>/urls.py`
(agrupadas bajo el prefijo `/api/`). El frontend moderno (SPA) consume
estos endpoints; el panel administrativo de Django sigue disponible en
/admin/ para usuarios técnicos.
"""

from __future__ import annotations

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from apps.core.views import index_spa, BuscarView, DashboardKpisView
from apps.core import auth_views

urlpatterns = [
    # Pantalla de credenciales: única ruta pública de la SPA.
    re_path(r"^login/?$", index_spa, name="spa-login"),
    path("", index_spa, name="inicio"),
    path("admin/", admin.site.urls),
    path(
        "api/auth/me/",
        auth_views.MeView.as_view(),
        name="auth-me",
    ),
    path(
        "api/auth/login/",
        auth_views.LoginView.as_view(),
        name="auth-login",
    ),
    path(
        "api/auth/logout/",
        auth_views.LogoutView.as_view(),
        name="auth-logout",
    ),
    path("api/dashboard/kpis/", DashboardKpisView.as_view(), name="dashboard-kpis"),
    path("api/dashboard/buscar/", BuscarView.as_view(), name="dashboard-buscar"),
    # Gestión de usuarios técnicos y roles (solo administradores).
    path("api/usuarios/", include("apps.autenticacion.usuarios_urls")),
    path("api/personal/", include("apps.personal.urls")),
    path("api/armamento/", include("apps.armamento.urls")),
    path("api/afectaciones/", include("apps.afectaciones.urls")),
    path("api/auditoria/", include("apps.auditoria.urls")),
    path("api/alertas/", include("apps.alertas.urls")),
    path("api/operaciones/", include("apps.operaciones.urls")),
]

# Catch-all para la SPA: cualquier ruta que no sea /api/, /admin/ o /static/
# devuelve el index.html para que el router cliente del frontend Vue gestione
# la navegación (p. ej. /equipamiento, /afectaciones, etc.).
urlpatterns.append(
    re_path(
        r"^(?!api/|admin/|static/).*",
        index_spa,
        name="spa-catchall",
    )
)

# El módulo de autenticación de efectivos (CIP/contraseña/biometría) se
# monta únicamente si está habilitado; por ahora solo opera el Admin.
if getattr(settings, "AUTENTICACION_PERSONAL_HABILITADA", False):
    urlpatterns.append(path("api/autenticacion/", include("apps.autenticacion.urls")))
