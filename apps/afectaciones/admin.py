"""
Configuración del Django Admin para `afectaciones`.

Incluye:
- Buscador manual inteligente por Número de Serie/Modelo (Autocomplete nativo).
- Acción para descargar el Reporte General de Dotación (Excel).
- Botón individual para imprimir el Acta de Afectación Compilada en A4.
- Inyección de métricas en tiempo real para el Dashboard Operativo GRECCO.
"""

from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest, HttpResponse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.urls import path
from django.shortcuts import get_object_or_404, render

from apps.afectaciones.models import Afectacion
from apps.afectaciones.reportes import generar_excel_reporte_general
from apps.afectaciones.services import ReporteAfectacionService
from apps.personal.models import Personal
from apps.armamento.models import Equipamiento

@admin.register(Afectacion)
class AfectacionAdmin(admin.ModelAdmin):
    # 🚀 Agregamos el botón a la lista de columnas visibles en la tabla
    list_display = ("id", "personal", "equipamiento", "estado", "fecha_afectacion", "imprimir_acta_boton")
    list_filter = ("estado", "estado_devolucion")
    search_fields = (
        "personal__cip", 
        "personal__apellidos",
        "equipamiento__numero_serie", 
        "equipamiento__modelo",
    )
    ordering = ("-fecha_afectacion",)
    readonly_fields = ("fecha_afectacion",)
    date_hierarchy = "fecha_afectacion"
    
    autocomplete_fields = ["equipamiento", "personal", "autorizado_por"]
    actions = ["descargar_reporte_general_excel"]

    # ------------------------------------------------------------------
    # 🖨️ DISEÑO DEL BOTÓN EN LA TABLA
    # ------------------------------------------------------------------
    def imprimir_acta_boton(self, obj: Afectacion):
        """Genera el botón verde para abrir el reporte en una pestaña nueva."""
        return mark_safe(
            f'<a class="button" href="acta-pdf/{obj.id}/" target="_blank" '
            f'style="background-color: #2ecc71; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; text-decoration: none;">'
            f'🖨️ Imprimir Acta</a>'
        )
    imprimir_acta_boton.short_description = "Acción"

    # ------------------------------------------------------------------
    # 🔗 ENLACE DEL BOTÓN CON EL ACTA COMPILADA
    # ------------------------------------------------------------------
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "acta-pdf/<int:afectacion_id>/",
                self.admin_site.admin_view(self.vista_imprimir_acta),
                name="afectaciones_acta_pdf",
            ),
        ]
        return custom_urls + urls

    def vista_imprimir_acta(self, request: HttpRequest, afectacion_id: int):
        """
        Busca al efectivo de la fila y compila TODO su armamento y equipo 
        activo en un único documento.
        """
        afectacion_origen = get_object_or_404(Afectacion, id=afectacion_id)
        efectivo = afectacion_origen.personal

        # Buscamos todos los equipos activos vinculados a este efectivo
        equipos_asignados = Afectacion.objects.filter(
            personal=efectivo,
            estado__in=["ACTIVA", "ACTIVO", "activa", "activo"]
        ).select_related('equipamiento', 'equipamiento__tipo')

        contexto = {
            "personal": efectivo,
            "autorizado_por": afectacion_origen.autorizado_por,
            "afectaciones": equipos_asignados,
            "id_acta": afectacion_origen.id,
            "observaciones_generales": afectacion_origen.observaciones
        }
        
        # 📂 Usamos la ruta exacta validada según tu árbol de directorios
        return render(request, "admin/personal/ficha_afectacion.html", contexto)

    # ------------------------------------------------------------------
    # Acción existente: reporte general (Excel)
    # ------------------------------------------------------------------
    @admin.action(description="📊 Descargar Reporte General de Dotación (Excel)")
    def descargar_reporte_general_excel(self, request: HttpRequest, queryset) -> HttpResponse:
        fichas = ReporteAfectacionService.obtener_fichas_cargo_todo_el_personal()
        buffer = generar_excel_reporte_general(fichas)

        fecha = timezone.now().strftime("%Y%m%d")
        nombre_archivo = f"reporte_general_grecco_{fecha}.xlsx"

        response = HttpResponse(
            buffer.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
        return response

# ------------------------------------------------------------------
# 📊 DASHBOARD OPERATIVO INTEGRADO (CONTEXT INJECTOR)
# ------------------------------------------------------------------
admin.site.site_header = "SISTEMA GRECCO — DIROESP"
admin.site.index_title = "PANEL DE CONTROL OPERATIVO"
original_index = admin.site.index

def dashboard_index(request: HttpRequest, extra_context=None):
    if extra_context is None:
        extra_context = {}
    
    total = Equipamiento.objects.count()
    disponibles = Equipamiento.objects.filter(estado="DISPONIBLE").count()
    
    asignados = Afectacion.objects.filter(estado__iexact="ACTIVA").count()
    if asignados == 0:
        asignados = Afectacion.objects.filter(estado__iexact="ACTIVO").count()
        
    personal = Personal.objects.filter(estado="ACTIVO").count()
    if personal == 0:
        personal = Personal.objects.filter(estado__iexact="ACTIVA").count()
    
    html_dashboard = f"""
    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 20px; margin-bottom: 25px; margin-top: 15px; width: 100%;">
        <div style="background: #1e1e1e; border-left: 5px solid #3498db; padding: 15px; border-radius: 6px; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
            <div style="color: #888; font-size: 0.75rem; font-weight: bold; text-transform: uppercase;">📦 Total Equipamiento</div>
            <div style="color: #ffffff; font-size: 1.8rem; font-weight: bold; margin-top: 5px; font-family: monospace;">{total}</div>
        </div>
        <div style="background: #1e1e1e; border-left: 5px solid #2ecc71; padding: 15px; border-radius: 6px; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
            <div style="color: #888; font-size: 0.75rem; font-weight: bold; text-transform: uppercase;">✅ Disponibles Almacén</div>
            <div style="color: #2ecc71; font-size: 1.8rem; font-weight: bold; margin-top: 5px; font-family: monospace;">{disponibles}</div>
        </div>
        <div style="background: #1e1e1e; border-left: 5px solid #e74c3c; padding: 15px; border-radius: 6px; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
            <div style="color: #888; font-size: 0.75rem; font-weight: bold; text-transform: uppercase;">🔫 En Afectación (Uso)</div>
            <div style="color: #e74c3c; font-size: 1.8rem; font-weight: bold; margin-top: 5px; font-family: monospace;">{asignados}</div>
        </div>
        <div style="background: #1e1e1e; border-left: 5px solid #f1c40f; padding: 15px; border-radius: 6px; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
            <div style="color: #888; font-size: 0.75rem; font-weight: bold; text-transform: uppercase;">🦅 Efectivos Activos</div>
            <div style="color: #f1c40f; font-size: 1.8rem; font-weight: bold; margin-top: 5px; font-family: monospace;">{personal}</div>
        </div>
    </div>
    <hr style="border: 0; border-top: 1px solid #333; margin-bottom: 20px;">
    """
    
    extra_context['title'] = mark_safe(html_dashboard + "PANEL DE CONTROL OPERATIVO")
    return original_index(request, extra_context)

admin.site.index = dashboard_index