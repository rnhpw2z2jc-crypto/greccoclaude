"""
Configuración del Django Admin para `autenticacion`.

IMPORTANTE: Este módulo se registra ÚNICAMENTE con fines de MONITOREO
(auditar intentos de login, ver sesiones y estado de bloqueo). El flujo
biométrico activo (login/enrolamiento) queda fuera de operación por ahora,
con proyección a integrarse en el panel operativo en una fase futura.

Todo el admin aquí es de SOLO LECTURA: no se crean, editan ni eliminan
registros manualmente, ya que reflejan eventos generados por el sistema
biométrico real.
"""

from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest

from apps.autenticacion.models import (
    ControlAccesoSeguridad,
    IntentoAutenticacion,
    PerfilUsuario,
    SesionActiva,
)


class SoloLecturaAdminMixin:
    """Mixin que bloquea creación, edición y borrado manual en el admin."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj=None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj=None) -> bool:
        return False


@admin.register(IntentoAutenticacion)
class IntentoAutenticacionAdmin(SoloLecturaAdminMixin, admin.ModelAdmin):
    list_display = ("fecha", "cip_ingresado", "personal", "resultado", "ip_origen", "dispositivo")
    list_filter = ("resultado",)
    search_fields = ("cip_ingresado", "personal__cip")
    ordering = ("-fecha",)
    date_hierarchy = "fecha"


@admin.register(ControlAccesoSeguridad)
class ControlAccesoSeguridadAdmin(SoloLecturaAdminMixin, admin.ModelAdmin):
    list_display = (
        "personal", "intentos_fallidos_consecutivos", "bloqueado_hasta", "actualizado_en",
    )
    search_fields = ("personal__cip", "personal__apellidos")
    ordering = ("-actualizado_en",)


@admin.register(SesionActiva)
class SesionActivaAdmin(SoloLecturaAdminMixin, admin.ModelAdmin):
    list_display = ("personal", "activa", "fecha_creacion", "fecha_expiracion", "ip_origen")
    list_filter = ("activa",)
    search_fields = ("personal__cip", "token")
    ordering = ("-fecha_creacion",)


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    """Perfil y nivel de acceso del usuario técnico (editable desde el admin)."""

    list_display = ("user", "rol", "telefono", "actualizado_en")
    list_filter = ("rol",)
    search_fields = ("user__username", "user__first_name", "user__last_name")
    ordering = ("user__username",)
    autocomplete_fields = ("user",)
