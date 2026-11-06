"""
Configuración del Django Admin para `afectaciones`.

Incluye:
- Buscador manual inteligente por Número de Serie/Modelo (Autocomplete nativo).
- Acción para descargar el Reporte General de Dotación (Excel).
- Botón individual para imprimir el Acta de Afectación Compilada en A4.
- Inyección de métricas en tiempo real para el Dashboard Operativo de OPERADORES ESPECIALES.
"""

from __future__ import annotations

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.urls import path, reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Q, Sum

from apps.afectaciones.models import Afectacion


_CODE39 = {
    "0": "000110100", "1": "100100001", "2": "001100001",
    "3": "101100000", "4": "000110001", "5": "100110000",
    "6": "001110000", "7": "000100101", "8": "100100100",
    "9": "001100100", "*": "010010100",
}


def _codigo_barras_data_uri(texto) -> str:
    import base64
    from io import BytesIO

    from PIL import Image, ImageDraw

    codigo = f"*{str(texto).strip()}*"
    angosto, ancho = 2, 6
    altura = 55
    ancho_total = 0
    for ch in codigo:
        patron = _CODE39[ch]
        for i, bit in enumerate(patron):
            ancho_total += ancho if bit == "1" else angosto
        ancho_total += angosto
    img = Image.new("L", (ancho_total, altura), 255)
    d = ImageDraw.Draw(img)
    x = 0
    for ch in codigo:
        patron = _CODE39[ch]
        for i, bit in enumerate(patron):
            es_barra = i % 2 == 0
            w = ancho if bit == "1" else angosto
            if es_barra:
                d.rectangle([x, 0, x + w - 1, altura - 1], fill=0)
            x += w
        x += angosto
    buf = BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _nro_acta_siguiente(afectacion: Afectacion) -> int:
    """Número de acta por correlativo de EFECTIVO (no por ítem): ordinal del
    policía según el orden cronológico de su primera afectación."""
    from apps.afectaciones.services import correlativo_acta_por_efectivo

    return correlativo_acta_por_efectivo(afectacion.personal_id)
from apps.afectaciones.reportes import generar_excel_reporte_general
from apps.afectaciones.services import (
    AfectacionService,
    ItemKitDTO,
    ReporteAfectacionService,
    SolicitudKitDTO,
)
from apps.personal.models import Personal
from apps.armamento.models import Equipamiento, TipoEquipamiento
from apps.auditoria.models import Alerta, EventoSeguridad, RegistroAuditoria
from apps.autenticacion.models import IntentoAutenticacion, SesionActiva

@admin.register(Afectacion)
class AfectacionAdmin(admin.ModelAdmin):
    # 🚀 Agregamos el botón a la lista de columnas visibles en la tabla
    list_display = ("id", "personal", "equipamiento", "estado", "fecha_afectacion", "acciones_afectacion")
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
    # 🖨️ DISEÑO DE LOS BOTONES EN LA TABLA (Imprimir / Editar / Eliminar)
    # ------------------------------------------------------------------
    def acciones_afectacion(self, obj: Afectacion):
        """Botones de acción por fila: imprimir acta, descargar PDF, editar y eliminar."""
        boton_imprimir = (
            f'<a class="button" href="acta-pdf/{obj.id}/" target="_blank" '
            f'style="background-color: #2ecc71; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; text-decoration: none; display:inline-block; margin:2px;">'
            f'🖨️ Ver Acta</a>'
        )
        boton_pdf = (
            f'<a class="button" href="acta-pdf-descargar/{obj.id}/" '
            f'style="background-color: #16a34a; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; text-decoration: none; display:inline-block; margin:2px;">'
            f'📥 PDF</a>'
        )
        boton_editar = (
            f'<a class="button" href="{obj.id}/change/" '
            f'style="background-color: #8e44ad; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; text-decoration: none; display:inline-block; margin:2px;">'
            f'✏️ Editar</a>'
        )
        boton_eliminar = (
            f'<a class="button" href="{obj.id}/delete/" '
            f'style="background-color: #e74c3c; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; text-decoration: none; display:inline-block; margin:2px;">'
            f'🗑️ Eliminar</a>'
        )
        return mark_safe(f'{boton_imprimir}{boton_pdf}{boton_editar}{boton_eliminar}')
    acciones_afectacion.short_description = "Acciones"

    # ------------------------------------------------------------------
    # 🗑️ ELIMINACIÓN: delegar al servicio para liberar el equipamiento
    # (django admin borra directo con obj.delete() y dejaría el equipo en
    # ASIGNADO; el servicio elimina y repone el estado a DISPONIBLE).
    # ------------------------------------------------------------------
    def delete_model(self, request, obj):
        AfectacionService.eliminar_afectacion(obj.pk)

    def delete_queryset(self, request, queryset):
        for afec in queryset:
            AfectacionService.eliminar_afectacion(afec.pk)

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
            path(
                "acta-pdf-descargar/<int:afectacion_id>/",
                self.admin_site.admin_view(self.vista_descargar_acta_pdf),
                name="afectaciones_acta_pdf_descargar",
            ),
            path(
                "equipamiento-por-tipo/<int:tipo_id>/",
                self.admin_site.admin_view(self.vista_equipamientos_por_tipo),
                name="afectaciones_equipamiento_por_tipo",
            ),
        ]
        return custom_urls + urls

    def vista_equipamientos_por_tipo(self, request: HttpRequest, tipo_id: int):
        """
        Endpoint AJAX: lista el equipamiento DISPONIBLE de un TipoEquipamiento,
        para poblar el desplegable de N° de Serie / Lote según el tipo elegido.
        """
        try:
            tipo = TipoEquipamiento.objects.get(pk=tipo_id)
        except TipoEquipamiento.DoesNotExist:
            return JsonResponse({"resultados": []})

        if tipo.requiere_numero_serie:
            # Excluye equipos que ya tienen una afectación ACTIVA, aunque su
            # estado esté desincronizado (evita revenderlo al cargar el listado).
            equipos_con_activa = Afectacion.objects.filter(
                Q(estado__iexact="ACTIVA") | Q(estado__iexact="ACTIVO"),
                equipamiento__tipo=tipo,
            ).values_list("equipamiento_id", flat=True)
            equipos = Equipamiento.objects.filter(
                tipo=tipo, numero_serie__isnull=False, estado__iexact="DISPONIBLE",
            ).exclude(id__in=equipos_con_activa).order_by("modelo", "numero_serie")
        else:
            equipos = Equipamiento.objects.filter(
                tipo=tipo, stock_disponible__gt=0
            ).order_by("modelo")

        return JsonResponse({
            "resultados": [
                {
                    "id": e.pk,
                    "texto": str(e),
                    "tipo": tipo.nombre,
                    "modelo": e.modelo,
                    "marca": e.marca,
                    "numero_serie": e.numero_serie,
                    "lote_codigo": e.lote_codigo,
                    "requiere_serie": tipo.requiere_numero_serie,
                    "stock_etiqueta": (
                        "Stock " + str(e.stock_disponible)
                        if e.stock_disponible is not None
                        else ""
                    ),
                }
                for e in equipos
            ]
        })

    def add_view(self, request: HttpRequest, form_url="", extra_context=None):
        """
        VENTANA DE AFECTACIONES: formulario multi-equipo en una sola operación.

        Flujo:
          1. Tipo de Equipo (Fusil, Casco, Placa Balística, ...)
          2. N° de Serie / Lote del equipo a afectar (filtrado por AJAX).
          3. Botón "+ Agregar otro equipo" para más ítems.
          4. En Placas Balísticas: dos unidades con número de serie INDEPENDIENTE
             (delantera y posterior) — el JS agrega automáticamente la segunda.
          5. POST -> AfectacionService.afectar_kit_completo (operación atómica).
        """
        if request.method == "POST":
            return self._guardar_ventana_afectaciones(request)

        valores = {
            "personal_id": request.GET.get("personal_id", ""),
            "autorizado_por_id": "",
            "observaciones": "",
            "filas": [{"tipo": "", "equipo": "", "cantidad": 1}],
        }
        contexto = {
            "valores": valores,
            "errores": [],
            "tipos": TipoEquipamiento.objects.all().order_by("nombre"),
            "personal_apto": Personal.objects.filter(estado__iexact="ACTIVO").order_by(
                "apellidos", "nombres"
            ),
            "autorizadores": Personal.objects.all().order_by("apellidos", "nombres"),
        }
        # Autocompletado: catálogos planos (JSON) sin repetidos.
        plano = _efectivos_json(contexto["personal_apto"]) + _efectivos_json(
            contexto["autorizadores"]
        )
        unicos = {str(p["id"]): p for p in plano}
        contexto["personal_apto_norm"] = _efectivos_json(contexto["personal_apto"])
        contexto["autorizadores_norm"] = list(unicos.values())
        if extra_context:
            contexto.update(extra_context)
        return render(
            request, "admin/afectaciones/nueva_afectacion.html", contexto
        )

    def _guardar_ventana_afectaciones(self, request: HttpRequest):
        personal_id = request.POST.get("personal_id", "").strip()
        autorizado_por_id = request.POST.get("autorizado_por_id", "").strip() or None
        observaciones = request.POST.get("observaciones", "").strip()
        tipos = request.POST.getlist("tipo")
        equipos = request.POST.getlist("equipo")
        cantidades = request.POST.getlist("cantidad")

        items = []
        filas = []
        for i, equipo_id in enumerate(equipos):
            if not equipo_id:
                continue
            try:
                cantidad = int(cantidades[i]) if i < len(cantidades) and cantidades[i] else 1
            except (TypeError, ValueError):
                cantidad = 1
            items.append(ItemKitDTO(equipamiento_id=int(equipo_id), cantidad=cantidad))
            filas.append({
                "tipo": tipos[i] if i < len(tipos) else "",
                "equipo": equipo_id,
                "cantidad": cantidad,
            })

        errores: list[str] = []
        if not personal_id:
            errores.append("Debe seleccionar el efectivo que recibe el equipamiento.")
        if not items:
            errores.append("Agregue al menos un equipo con su N° de Serie / Lote.")

        if not errores:
            dto = SolicitudKitDTO(
                personal_id=int(personal_id),
                autorizado_por_id=int(autorizado_por_id) if autorizado_por_id else None,
                observaciones=observaciones,
                items=items,
            )
            try:
                creadas = AfectacionService.afectar_kit_completo(dto)
            except (ValidationError, ValueError) as exc:
                errores = list(getattr(exc, "messages", [str(exc)]))

        if errores:
            valores = {
                "personal_id": personal_id,
                "autorizado_por_id": autorizado_por_id or "",
                "observaciones": observaciones,
                "filas": filas or [{"tipo": "", "equipo": "", "cantidad": 1}],
            }
            contexto = {
                "valores": valores,
                "errores": errores,
                "tipos": TipoEquipamiento.objects.all().order_by("nombre"),
                "personal_apto": Personal.objects.filter(estado__iexact="ACTIVO").order_by(
                    "apellidos", "nombres"
                ),
                "autorizadores": Personal.objects.all().order_by("apellidos", "nombres"),
            }
            plano_err = _efectivos_json(contexto["personal_apto"]) + _efectivos_json(
                contexto["autorizadores"]
            )
            unicos_err = {str(p["id"]): p for p in plano_err}
            contexto["personal_apto_norm"] = _efectivos_json(contexto["personal_apto"])
            contexto["autorizadores_norm"] = list(unicos_err.values())
            return render(
                request, "admin/afectaciones/nueva_afectacion.html", contexto
            )

        messages.success(
            request,
            f"Se registraron {len(creadas)} afectación(es) correctamente.",
        )
        return redirect(reverse("admin:afectaciones_afectacion_changelist"))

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
            "firmante": afectacion_origen.autorizado_por,
            "jefe_autorizador": Personal.objects.filter(cip="30890285").first(),
            "afectaciones": equipos_asignados,
            "id_acta": _nro_acta_siguiente(afectacion_origen),
            "codigo_barras": _codigo_barras_data_uri(efectivo.cip),
            "observaciones_generales": afectacion_origen.observaciones,
            "afectacion_id": afectacion_origen.id,
        }
        
        # 📂 Usamos la ruta exacta validada según tu árbol de directorios
        response = render(request, "admin/personal/ficha_afectacion.html", contexto)
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    def vista_descargar_acta_pdf(self, request: HttpRequest, afectacion_id: int):
        """
        Genera y descarga el Acta de Afectación Temporal en formato PDF
        (A4, listo para imprimir y firmar).
        """
        from io import BytesIO
        from xhtml2pdf import pisa
        from django.template.loader import render_to_string

        afectacion_origen = get_object_or_404(Afectacion, id=afectacion_id)
        efectivo = afectacion_origen.personal
        equipos_asignados = Afectacion.objects.filter(
            personal=efectivo,
            estado__in=["ACTIVA", "ACTIVO", "activa", "activo"],
        ).select_related("equipamiento", "equipamiento__tipo")

        contexto = {
            "personal": efectivo,
            "firmante": afectacion_origen.autorizado_por,
            "jefe_autorizador": Personal.objects.filter(cip="30890285").first(),
            "afectaciones": equipos_asignados,
            "id_acta": _nro_acta_siguiente(afectacion_origen),
            "codigo_barras": _codigo_barras_data_uri(efectivo.cip),
            "observaciones_generales": afectacion_origen.observaciones,
        }
        html = render_to_string("admin/personal/ficha_afectacion.html", contexto, request=request)

        buffer = BytesIO()
        pisa.CreatePDF(html, dest=buffer, encoding="UTF-8")
        pdf = buffer.getvalue()
        if not pdf:
            return HttpResponse(
                "No se pudo generar el PDF.", status=500, content_type="text/plain"
            )

        nombre_archivo = f"acta_afectacion_{afectacion_id}_{efectivo.cip}.pdf"
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    # ------------------------------------------------------------------
    # Acción existente: reporte general (Excel)
    # ------------------------------------------------------------------
    @admin.action(description="📊 Descargar Reporte General de Dotación (Excel)")
    def descargar_reporte_general_excel(self, request: HttpRequest, queryset) -> HttpResponse:
        fichas = ReporteAfectacionService.obtener_fichas_cargo_todo_el_personal()
        buffer = generar_excel_reporte_general(fichas)

        fecha = timezone.now().strftime("%Y%m%d")
        nombre_archivo = f"reporte_general_operadores_especiales_{fecha}.xlsx"

        response = HttpResponse(
            buffer.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
        return response

# ------------------------------------------------------------------
# 📊 DASHBOARD OPERATIVO INTEGRADO (CONTEXT INJECTOR)
# ------------------------------------------------------------------
def _efectivos_json(personal_qs) -> list[dict]:
    """Serializa efectivos del catálogo para el autocompletado (JSON)."""
    return [
        {
            "id": p.id,
            "grado": str(p.grado),
            "nombre": f"{p.apellidos}, {p.nombres}",
            "cip": p.cip,
            "dni": p.dni,
        }
        for p in personal_qs
    ]

admin.site.site_header = "SISTEMA OPERADORES ESPECIALES — DIROESP"
admin.site.index_title = "PANEL DE CONTROL OPERATIVO"
original_index = admin.site.index

def dashboard_index(request: HttpRequest, extra_context=None):
    if extra_context is None:
        extra_context = {}

    total_equipo = Equipamiento.objects.count()
    disponibles = Equipamiento.objects.filter(estado__iexact="DISPONIBLE").count()
    en_mantenimiento = Equipamiento.objects.filter(estado__iexact="MANTENIMIENTO").count()
    asignados = Afectacion.objects.filter(estado__iexact="ACTIVA").count()
    if asignados == 0:
        asignados = Afectacion.objects.filter(estado__iexact="ACTIVO").count()
    total_afectaciones = Afectacion.objects.count()
    alertas_pendientes = Afectacion.objects.filter(estado__iexact="EXTRAVIADA").count()

    personal_activo = Personal.objects.filter(estado__iexact="ACTIVO").count()
    if personal_activo == 0:
        personal_activo = Personal.objects.filter(estado__iexact="ACTIVA").count()
    personal_total = Personal.objects.count()

    alertas_no_resueltas = Alerta.objects.filter(resuelta=False).count()
    eventos_no_atendidos = EventoSeguridad.objects.filter(atendido=False).count()
    auditoria_hoy = RegistroAuditoria.objects.filter(
        fecha__date=timezone.localtime().date()
    ).count()
    intentos_fallidos = IntentoAutenticacion.objects.exclude(
        resultado__iexact="EXITOSO"
    ).count()
    sesiones_activas = SesionActiva.objects.filter(activa=True).count()

    # ── Inventario por tipo (unidades físicas) ──
    por_tipo: dict[int, dict] = {}
    for e in Equipamiento.objects.select_related("tipo").all():
        fila = por_tipo.setdefault(
            e.tipo_id,
            {
                "tipo_id": e.tipo_id,
                "nombre": e.tipo.nombre,
                "total": 0,
                "disponible": 0,
                "afectado": 0,
            },
        )
        if e.numero_serie:
            fila["total"] += 1
            if e.estado.upper() == "DISPONIBLE":
                fila["disponible"] += 1
        else:
            stock = e.stock_disponible or 0
            fila["total"] += stock
            if e.estado.upper() == "DISPONIBLE":
                fila["disponible"] += stock

    afectado_por_tipo = (
        Afectacion.objects.filter(Q(estado__iexact="ACTIVA") | Q(estado__iexact="ACTIVO"))
        .values("equipamiento__tipo_id")
        .annotate(n=Sum("cantidad"))
    )
    for r in afectado_por_tipo:
        fila = por_tipo.get(r["equipamiento__tipo_id"])
        if fila is not None:
            fila["afectado"] += r["n"] or 0

    equipos_por_tipo = sorted(por_tipo.values(), key=lambda x: (-x["total"], x["nombre"]))

    extra_context.update({
        "kpi_total_equipo": total_equipo,
        "kpi_disponibles": disponibles,
        "kpi_en_mantenimiento": en_mantenimiento,
        "kpi_asignados": asignados,
        "kpi_total_afectaciones": total_afectaciones,
        "kpi_alertas_pendientes": alertas_pendientes,
        "kpi_personal_activo": personal_activo,
        "kpi_personal_total": personal_total,
        "kpi_alertas_no_resueltas": alertas_no_resueltas,
        "kpi_eventos_no_atendidos": eventos_no_atendidos,
        "kpi_auditoria_hoy": auditoria_hoy,
        "kpi_intentos_fallidos": intentos_fallidos,
        "kpi_sesiones_activas": sesiones_activas,
        # Inventario consolidado por tipo de equipamiento (unidades físicas).
        "equipos_por_tipo": equipos_por_tipo,
        # Relación detallada de afectaciones para el panel (últimas 12).
        "afectaciones_recientes": Afectacion.objects.select_related(
            "personal", "equipamiento", "equipamiento__tipo", "autorizado_por"
        ).order_by("-fecha_afectacion")[:12],
    })

    return original_index(request, extra_context)

admin.site.index = dashboard_index