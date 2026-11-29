from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest, HttpResponse
from django.utils.safestring import mark_safe
from django.urls import path
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from datetime import timedelta

from apps.personal.models import Personal, RetiroPersonal, RetiroPersonalItem
from apps.personal.services import PersonalService
from apps.afectaciones.models import Afectacion


class AfectacionInline(admin.TabularInline):
    """Permite agregar/múltiples afectaciones de equipo directamente desde el Personal."""
    model = Afectacion
    fk_name = "personal"
    extra = 1
    autocomplete_fields = ("equipamiento", "autorizado_por")
    fields = ("equipamiento", "cantidad", "estado", "autorizado_por", "observaciones")
    verbose_name = "Afectación de Equipo"
    verbose_name_plural = "Equipamiento Asignado (Afectaciones)"


@admin.register(Personal)
class PersonalAdmin(admin.ModelAdmin):
    # 🔍 REQUERIDO POR AUTOCOMPLETE
    search_fields = ("cip", "dni", "apellidos", "nombres")
    
    # 📋 Columnas principales del Django Admin
    list_display = (
        "cip", 
        "grupo_servicio",  # Columna del grupo
        "grado", 
        "apellidos", 
        "nombres", 
        "estado_semaforo", 
        "alerta_plazo_72h", 
        "acciones_operativas_sam"
    )
    list_filter = ("grupo_servicio", "estado", "grado", "tiene_novedad_pendiente")
    ordering = ("grupo_servicio", "apellidos", "nombres")
    inlines = [AfectacionInline]

    # 🛠️ FORMULARIO DE EDICIÓN CONFIGURADO CORRECTAMENTE
    fieldsets = (
        ("Datos Identatorios del Efectivo", {
            "fields": ("cip", "dni", "categoria", "grado", "apellidos", "nombres", "estado", "grupo_servicio")
        }),
        ("⚖️ Control Operativo SAM (Plazo de 72 Horas)", {
            "fields": ("tiene_novedad_pendiente", "fecha_inicio_novedad"),
            "description": "Active la casilla de novedad para iniciar el cronómetro digital de regularización."
        }),
    )

    # 🟢 🟡 🔴 SEMÁFORO DE DISPONIBILIDAD
    def estado_semaforo(self, obj: Personal):
        estado_str = str(obj.estado).upper().strip()
        if estado_str in ["ACTIVO", "ALTA", "OPERATIVO"]:
            bg_color = "#2ecc71"
            text_color = "#ffffff"
        elif estado_str in ["INACTIVO", "BAJA", "SUSPENDIDO"]:
            bg_color = "#e74c3c"
            text_color = "#ffffff"
        else:
            bg_color = "#f1c40f"
            text_color = "#000000"

        return mark_safe(
            f'<span style="background-color: {bg_color}; color: {text_color}; '
            f'padding: 4px 12px; border-radius: 12px; font-weight: bold; '
            f'font-size: 9pt; display: inline-block; text-align: center; min-width: 90px;">'
            f'{estado_str}</span>'
        )
    estado_semaforo.short_description = "Estado"

    # ⏱️ CRONÓMETRO DIGITAL DE 7 DÍAS
    def alerta_plazo_72h(self, obj: Personal):
        if not obj.tiene_novedad_pendiente or not obj.fecha_inicio_novedad:
            return mark_safe('<span style="color: #7f8c8d; font-size: 8.5pt;">✔️ Sin novedades</span>')
        
        ahora = timezone.now()
        plazo_limite = obj.fecha_inicio_novedad + timedelta(
            hours=PersonalService.PLAZO_REGULARIZACION_HORAS
        )
        
        if ahora > plazo_limite:
            return mark_safe(
                '<span style="background-color: #c0392b; color: white; padding: 3px 8px; '
                'border-radius: 4px; font-weight: bold; font-size: 8.5pt; display: inline-block;">'
                '🚨 PLAZO VENCIDO - INFORME</span>'
            )
        
        tiempo_restante = plazo_limite - ahora
        horas_restantes = int(tiempo_restante.total_seconds() // 3600)
        
        if horas_restantes <= 48:
            return mark_safe(
                f'<span style="background-color: #d35400; color: white; padding: 3px 8px; '
                f'border-radius: 4px; font-weight: bold; font-size: 8.5pt; display: inline-block;">'
                f'⏳ CRÍTICO: {horas_restantes}h</span>'
            )
        else:
            return mark_safe(
                f'<span style="background-color: #2980b9; color: white; padding: 3px 8px; '
                f'border-radius: 4px; font-weight: bold; font-size: 8.5pt; display: inline-block;">'
                f'⏳ En Plazo: {PersonalService.tiempo_legible(horas_restantes)}</span>'
            )
    alerta_plazo_72h.short_description = "Alerta Regularización"

    # 🛠️ PANEL UNIFICADO DE ACCIONES OPERATIVAS
    # 🛠️ PANEL UNIFICADO DE ACCIONES OPERATIVAS (Optimizado para Dedos/Celular)
    def acciones_operativas_sam(self, obj: Personal):
        boton_editar = (
            f'<a class="button" href="{obj.id}/change/" '
            f'style="background-color: #8e44ad; color: white; padding: 6px 10px; border-radius: 4px; '
            f'font-weight: bold; text-decoration: none; font-size: 9pt; margin-right: 5px; margin-bottom: 5px; display: inline-block;">'
            f'✏️ Editar</a>'
        )
        boton_cargo = (
            f'<a class="button" href="ficha-cargo/{obj.id}/" target="_blank" '
            f'style="background-color: #2980b9; color: white; padding: 6px 10px; border-radius: 4px; '
            f'font-weight: bold; text-decoration: none; font-size: 9pt; margin-right: 5px; margin-bottom: 5px; display: inline-block;">'
            f'📋 Cargo</a>'
        )
        boton_devolucion = (
            f'<a class="button" href="acta-devolucion/{obj.id}/" target="_blank" '
            f'style="background-color: #e67e22; color: white; padding: 6px 10px; border-radius: 4px; '
            f'font-weight: bold; text-decoration: none; font-size: 9pt; margin-bottom: 5px; display: inline-block;">'
            f'↩️ Internar</a>'
        )
        return mark_safe(f'<div style="display: flex; flex-wrap: wrap; gap: 4px;">{boton_editar}{boton_cargo}{boton_devolucion}</div>')
    acciones_operativas_sam.short_description = "Acciones SAM"

    # 🔗 CONTROLADOR DE RUTAS (URLs)
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "ficha-cargo/<int:personal_id>/",
                self.admin_site.admin_view(self.vista_imprimir_ficha_cargo),
                name="personal_ficha_cargo",
            ),
            path(
                "acta-devolucion/<int:personal_id>/",
                self.admin_site.admin_view(self.vista_acta_devolucion_internamiento),
                name="personal_acta_devolucion",
            ),
        ]
        return custom_urls + urls

    # 🖨️ VISTAS DE RENDERIZADO
    def _obtener_firmante(self, request) -> Personal:
        """Obtiene el Personal (queryset) del usuario logueado para las firmas."""
        return Personal.objects.filter(cip=str(request.user.username)).first()

    def vista_imprimir_ficha_cargo(self, request: HttpRequest, personal_id: int) -> HttpResponse:
        efectivo = get_object_or_404(Personal, id=personal_id)
        equipos_asignados = Afectacion.objects.filter(personal=efectivo, estado__in=["ACTIVA", "ACTIVO", "activa", "activo"]).select_related('equipamiento', 'equipamiento__tipo')
        url_verificacion = f"http://127.0.0.1:8000/admin/personal/personal/{efectivo.id}/change/"
        firmante = self._obtener_firmante(request)
        contexto = {"personal": efectivo, "afectaciones": equipos_asignados, "firmante": firmante, "qr_url": f"https://api.qrserver.com/v1/create-qr-code/?size=100x100&data={url_verificacion}"}
        return render(request, "admin/personal/ficha_cargo.html", contexto)

    def vista_acta_devolucion_internamiento(self, request: HttpRequest, personal_id: int) -> HttpResponse:
        efectivo = get_object_or_404(Personal, id=personal_id)
        equipos_a_devolver = Afectacion.objects.filter(personal=efectivo, estado__in=["ACTIVA", "ACTIVO", "activa", "activo"]).select_related('equipamiento', 'equipamiento__tipo')
        url_verificacion = f"http://127.0.0.1:8000/admin/personal/personal/{efectivo.id}/change/"
        firmante = self._obtener_firmante(request)
        from apps.afectaciones.admin import _codigo_barras_data_uri, _nro_acta_siguiente
        contexto = {
            "personal": efectivo,
            "afectaciones": equipos_a_devolver,
            "firmante": firmante,
            "id_acta": _nro_acta_siguiente(equipos_a_devolver.first()) if equipos_a_devolver.exists() else efectivo.id,
            "personal_id": efectivo.id,
            "codigo_barras": _codigo_barras_data_uri(efectivo.cip),
            "qr_url": f"https://api.qrserver.com/v1/create-qr-code/?size=100x100&data={url_verificacion}",
        }
        return render(request, "admin/personal/acta_devolucion.html", contexto)
class RetiroPersonalItemInline(admin.TabularInline):
    model = RetiroPersonalItem
    extra = 0
    can_delete = False
    readonly_fields = (
        "personal", "cip", "dni", "nombres", "apellidos", "grado", "categoria",
        "estado_anterior", "estado_nuevo", "tenia_afectaciones", "tenia_novedad",
        "observacion",
    )

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RetiroPersonal)
class RetiroPersonalAdmin(admin.ModelAdmin):
    list_display = (
        "id", "motivo_tipo", "documento_tipo", "documento_numero",
        "documento_fecha", "unidad_destino", "registrado_por", "creado_en",
    )
    list_filter = ("motivo_tipo", "documento_tipo", "documento_fecha")
    search_fields = ("motivo", "documento_numero", "documento_referencia", "items__cip", "items__apellidos")
    date_hierarchy = "creado_en"
    inlines = [RetiroPersonalItemInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
