"""Rutas de la aplicación `alertas`."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.alertas.views import AlertaViewSet

router = DefaultRouter()
router.register(r"alertas", AlertaViewSet, basename="alerta")

urlpatterns = router.urls
