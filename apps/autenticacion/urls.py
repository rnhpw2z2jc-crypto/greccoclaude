"""Rutas de la aplicación `autenticacion`."""

from __future__ import annotations

from django.urls import path

from apps.autenticacion.views import AutenticarView, CerrarSesionView, EnrolarHuellaView

urlpatterns = [
    path("login/", AutenticarView.as_view(), name="autenticacion-login"),
    path("logout/", CerrarSesionView.as_view(), name="autenticacion-logout"),
    path("enrolar-huella/", EnrolarHuellaView.as_view(), name="autenticacion-enrolar-huella"),
]
