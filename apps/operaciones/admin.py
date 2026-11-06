"""Configuración del Django Admin para `operaciones`.

Registra los modelos del módulo de Operaciones (Servicio Diario, Comisión,
Movimiento de Equipo e Internamiento) con sus respectivos listados.
"""

from __future__ import annotations

from django.contrib import admin

from apps.operaciones.models import (
    ComisionServicio,
    GrupoOperativo,
    InternamientoEquipo,
    MovimientoEquipo,
    ServicioDiario,
    TipoServicio,
)


@admin.register(TipoServicio)
class TipoServicioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion")
    search_fields = ("nombre", "descripcion")


@admin.register(GrupoOperativo)
class GrupoOperativoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activo")
    list_filter = ("activo",)
    search_fields = ("nombre",)


@admin.register(ServicioDiario)
class ServicioDiarioAdmin(admin.ModelAdmin):
    list_display = ("fecha", "grupo", "turno", "tipo_servicio", "estado", "abierto_por")
    list_filter = ("estado", "turno", "grupo", "fecha")
    search_fields = ("abierto_por__apellidos", "abierto_por__cip")
    date_hierarchy = "fecha"
    autocomplete_fields = ["grupo", "tipo_servicio", "abierto_por", "cerrado_por", "autorizado_por"]
    readonly_fields = ["fecha_apertura", "fecha_cierre"]


@admin.register(ComisionServicio)
class ComisionServicioAdmin(admin.ModelAdmin):
    list_display = ("codigo", "destino", "fecha_inicio", "fecha_fin_prevista", "responsable", "estado")
    list_filter = ("estado", "departamento")
    search_fields = ("codigo", "destino", "responsable__apellidos", "responsable__cip")
    autocomplete_fields = ["responsable", "autorizado_por"]


@admin.register(MovimientoEquipo)
class MovimientoEquipoAdmin(admin.ModelAdmin):
    list_display = (
        "equipamiento", "personal", "servicio_diario", "comision",
        "estado_salida", "hora_salida", "hora_retorno_real",
    )
    list_filter = ("estado_salida", "origen", "estado_bien")
    search_fields = ("equipamiento__numero_serie", "personal__apellidos", "personal__cip")
    autocomplete_fields = [
        "servicio_diario", "comision", "personal", "equipamiento",
        "afectacion", "autorizado_por", "verificado_por",
    ]
    readonly_fields = ["fecha_creacion", "fecha_modificacion"]


@admin.register(InternamientoEquipo)
class InternamientoEquipoAdmin(admin.ModelAdmin):
    list_display = ("equipamiento", "tipo", "origen_internamiento", "fecha_ingreso", "estado")
    list_filter = ("tipo", "estado", "origen_internamiento")
    search_fields = ("equipamiento__numero_serie", "equipamiento__modelo")
    autocomplete_fields = [
        "equipamiento", "servicio_diario_ref", "comision_ref", "responsable_recepcion"
    ]
    readonly_fields = ["fecha_creacion"]