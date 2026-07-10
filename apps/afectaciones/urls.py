"""Rutas de la aplicación `afectaciones`."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.afectaciones.views import AfectacionViewSet

router = DefaultRouter()
router.register(r"afectaciones", AfectacionViewSet, basename="afectacion")

urlpatterns = router.urls