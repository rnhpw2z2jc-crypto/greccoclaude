"""
Configuración del Django Admin para `armamento`.

Vista de monitoreo del inventario del almacén SAM DIROPESP, diferenciando
claramente ítems con número de serie de lotes controlados por stock.
"""

from __future__ import annotations

from django.contrib import admin

from apps.armamento.models import Equipamiento, TipoEquipamiento


@admin.register(TipoEquipamiento)
class TipoEquipamientoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "requiere_numero_serie", "descripcion")
    list_filter = ("requiere_numero_serie",)
    search_fields = ("nombre",)


@admin.register(Equipamiento)
class EquipamientoAdmin(admin.ModelAdmin):
    list_display = (
        "id", "tipo", "modelo", "numero_serie", "estado",
        "stock_disponible", "lote_codigo", "actualizado_en",
    )
    list_filter = ("tipo", "estado")
    
    # 🚀 Agregamos soporte para buscar también si escriben el tipo de equipo (ej: Fusil)
    search_fields = ("modelo", "numero_serie", "lote_codigo", "tipo__nombre") 
    
    ordering = ("tipo", "modelo")
    readonly_fields = ("creado_en", "actualizado_en")

    @admin.display(description="Tipo")
    def tipo_nombre(self, obj: Equipamiento) -> str:
        return obj.tipo.nombre
