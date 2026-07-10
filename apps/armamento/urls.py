"""Rutas de la aplicación `armamento`."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.armamento.views import EquipamientoViewSet, TipoEquipamientoViewSet

router = DefaultRouter()
router.register(r"tipos", TipoEquipamientoViewSet, basename="tipo-equipamiento")
router.register(r"equipamiento", EquipamientoViewSet, basename="equipamiento")

urlpatterns = router.urls
