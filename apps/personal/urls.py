"""Rutas de la aplicación `personal`."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.personal.views import CategoriaViewSet, GradoViewSet, PersonalViewSet

router = DefaultRouter()
router.register(r"categorias", CategoriaViewSet, basename="categoria")
router.register(r"grados", GradoViewSet, basename="grado")
router.register(r"personal", PersonalViewSet, basename="personal")

urlpatterns = router.urls
