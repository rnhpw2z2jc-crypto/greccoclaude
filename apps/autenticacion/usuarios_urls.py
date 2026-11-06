"""Rutas de gestión de usuarios técnicos (`/api/usuarios/`)."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.autenticacion.usuarios import UsuarioViewSet

router = DefaultRouter()
router.register("", UsuarioViewSet, basename="usuario")

urlpatterns = router.urls
