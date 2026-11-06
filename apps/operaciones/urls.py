"""Rutas de la aplicación `operaciones`."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter
from django.urls import path

from apps.operaciones import views

router = DefaultRouter()
router.register(r"servicios", views.ServicioDiarioViewSet, basename="servicio")
router.register(r"comisiones", views.ComisionViewSet, basename="comision")
router.register(r"movimientos", views.MovimientoEquipoViewSet, basename="movimiento")
router.register(r"internamientos", views.InternamientoViewSet, basename="internamiento")

urlpatterns = router.urls + [
    path("tipos/", views.tipos_servicio, name="tipos-servicio"),
    path("reportes/diario/", views.reporte_diario, name="reporte-diario"),
    path("reportes/pendientes/", views.reporte_pendientes, name="reporte-pendientes"),
    path(
        "reportes/historial-equipo/<int:equipo_id>/",
        views.historial_equipo,
        name="historial-equipo",
    ),
    path("importar/servicio/", views.importar_servicio, name="importar-servicio"),
    path("importar/comision/", views.importar_comision, name="importar-comision"),
    path("plantillas/servicio/", views.descargar_plantilla_servicio, name="plantilla-servicio"),
    path("plantillas/comision/", views.descargar_plantilla_comision, name="plantilla-comision"),
]