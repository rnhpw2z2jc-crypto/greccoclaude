"""Rutas de la aplicación `auditoria`."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.auditoria.views import EventoSeguridadViewSet, RegistroAuditoriaViewSet

router = DefaultRouter()
router.register(r"registros", RegistroAuditoriaViewSet, basename="registro-auditoria")
router.register(r"eventos", EventoSeguridadViewSet, basename="evento-seguridad")

urlpatterns = router.urls
