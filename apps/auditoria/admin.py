"""
Configuración del Django Admin para `auditoria`.

Panel de SOLO LECTURA: la bitácora de peticiones (`RegistroAuditoria`) la
genera exclusivamente el middleware, y los `EventoSeguridad` se marcan
como atendidos desde aquí, pero nunca se crean ni editan manualmente.
"""

from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest

from apps.auditoria.models import Alerta, EventoSeguridad, RegistroAuditoria


@admin.register(RegistroAuditoria)
class RegistroAuditoriaAdmin(admin.ModelAdmin):
    list_display = (
        "fecha", "personal", "metodo", "ruta", "codigo_respuesta",
        "es_operacion_critica", "duracion_ms", "ip_origen",
    )
    list_filter = ("metodo", "codigo_respuesta", "es_operacion_critica")
    search_fields = ("ruta", "personal__cip", "ip_origen")
    ordering = ("-fecha",)
    date_hierarchy = "fecha"

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False  # Solo lo crea el middleware.

    def has_change_permission(self, request: HttpRequest, obj=None) -> bool:
        return False  # Evidencia de auditoría: inmutable.

    def has_delete_permission(self, request: HttpRequest, obj=None) -> bool:
        return False  # Nunca se elimina evidencia de auditoría.


@admin.register(EventoSeguridad)
class EventoSeguridadAdmin(admin.ModelAdmin):
    list_display = (
        "fecha_creacion", "tipo", "severidad", "personal",
        "atendido", "atendido_por", "fecha_atencion",
    )
    list_filter = ("severidad", "tipo", "atendido")
    search_fields = ("personal__cip", "descripcion")
    ordering = ("-fecha_creacion",)
    readonly_fields = ("tipo", "severidad", "personal", "descripcion", "fecha_creacion")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False  # Solo lo generan las tareas Celery / services.

    actions = ["marcar_como_atendido"]

    @admin.action(description="Marcar eventos seleccionados como atendidos")
    def marcar_como_atendido(self, request: HttpRequest, queryset) -> None:
        from django.utils import timezone
        queryset.filter(atendido=False).update(
            atendido=True, fecha_atencion=timezone.now()
        )
