"""
Configuración del Django Admin para `armamento`.

Vista de monitoreo del inventario del almacén SAM DIROPESP, diferenciando
claramente ítems con número de serie de lotes controlados por stock.
"""

from __future__ import annotations

from django.contrib import admin
from django.contrib import messages
from django.db import models
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import path, reverse

from apps.armamento.models import (
    Equipamiento,
    MovimientoInventario,
    MovimientoInventarioItem,
    TipoEquipamiento,
)


@admin.register(TipoEquipamiento)
class TipoEquipamientoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "requiere_numero_serie", "descripcion")
    list_filter = ("requiere_numero_serie",)
    search_fields = ("nombre",)


@admin.register(Equipamiento)
class EquipamientoAdmin(admin.ModelAdmin):
    list_display = (
        "id", "tipo", "marca", "modelo", "numero_serie", "estado",
        "stock_disponible", "lote_codigo", "actualizado_en",
    )
    list_filter = ("tipo", "estado")

    # 🚀 Agregamos soporte para buscar también si escriben el tipo de equipo (ej: Fusil)
    search_fields = ("modelo", "marca", "numero_serie", "lote_codigo", "tipo__nombre")

    def get_search_results(self, request, queryset, search_term):
        """Extiende la búsqueda del changelist para que 'MICH' encuentre
        los cascos almacenados como 'A3AMCH3A670'."""
        qs, use_distinct = super().get_search_results(
            request, queryset, search_term
        )
        alias = (search_term or "").lower().strip()
        if "mich" in alias or "amch" in alias:
            qs |= self.model.objects.filter(
                models.Q(modelo__icontains="A3AMCH3A670")
            )
        return qs, use_distinct

    ordering = ("tipo", "modelo")
    readonly_fields = ("creado_en", "actualizado_en")

    add_form_template = "admin/armamento/equipamiento/add_form.html"

    def changelist_view(self, request, extra_context=None):
        context = {
            "alta_rapida_url": reverse("admin:armamento_equipamiento_add"),
        }
        if extra_context:
            context.update(extra_context)
        return super().changelist_view(request, extra_context=context)

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "buscar-equipo/",
                self.admin_site.admin_view(self.vista_buscar_equipo),
                name="armamento_buscar_equipo",
            ),
            path(
                "buscar-tipos/",
                self.admin_site.admin_view(self.vista_buscar_tipos),
                name="armamento_buscar_tipos",
            ),
        ]
        return custom_urls + urls

    def vista_buscar_equipo(self, request):
        """
        Endpoint AJAX: autocompletado para el alta de equipamiento.
        Devuelve dos grupos:
          - 'tipos':  TipoEquipamiento cuyo nombre coincide (ej. "Mira", "Linterna")
          - 'equipos': registros existentes que coinciden por modelo, marca o N/S,
                       para rellenar (tipo, marca, modelo) repetitivamente.
        """
        q = (request.GET.get("q") or "").strip()
        if len(q) < 1:
            return JsonResponse({"resultados": []})

        tipos = [
            {
                "solo_tipo": True,
                "tipo_id": t.pk,
                "tipo": t.nombre,
                "requiere_serie": t.requiere_numero_serie,
                "modelo": "",
                "marca": "",
                "numero_serie": "",
            }
            for t in TipoEquipamiento.objects.filter(nombre__icontains=q).order_by("nombre")[:10]
        ]

        equipos = (
            Equipamiento.objects.select_related("tipo")
            .filter(
                models.Q(modelo__icontains=q)
                | models.Q(marca__icontains=q)
                | models.Q(numero_serie__icontains=q)
                | models.Q(tipo__nombre__icontains=q)
            )
        )
        # ALIAS de búsqueda: "MICH" se almacena en BD como A3AMCH3A670
        alias = q.lower().strip()
        if "mich" in alias or "amch" in alias:
            equipos = equipos | Equipamiento.objects.select_related("tipo").filter(
                models.Q(modelo__icontains="A3AMCH3A670")
            )
        equipos = equipos.order_by("tipo__nombre", "marca", "modelo")[:30]

        combos = {}
        for e in equipos:
            clave = (e.tipo_id, e.marca, e.modelo)
            if clave not in combos:
                combos[clave] = {
                    "solo_tipo": False,
                    "tipo_id": e.tipo_id,
                    "tipo": e.tipo.nombre,
                    "requiere_serie": e.tipo.requiere_numero_serie,
                    "modelo": e.modelo,
                    "marca": e.marca,
                    "numero_serie": e.numero_serie,
                }
        resultados = tipos + list(combos.values())

        return JsonResponse({"resultados": resultados})

    def vista_buscar_tipos(self, request):
        """Endpoint AJAX: autocompletado de tipos de equipamiento para el alta."""
        q = (request.GET.get("q") or "").strip()
        if len(q) < 1:
            return JsonResponse({"resultados": []})
        tipos = TipoEquipamiento.objects.filter(nombre__icontains=q).order_by("nombre")[:10]
        return JsonResponse({
            "resultados": [
                {
                    "id": t.pk,
                    "nombre": t.nombre,
                    "requiere_serie": t.requiere_numero_serie,
                }
                for t in tipos
            ]
        })

    def _render_ventana_alta(self, request, valores=None, errores=None):
        contexto = {
            "valores": valores
            or {
                "tipo_id": "",
                "marca": "",
                "modelo": "",
                "numero_serie": "",
                "estado": "DISPONIBLE",
                "stock_disponible": "",
                "lote_codigo": "",
            },
            "errores": errores or [],
            "estados": Equipamiento.EstadoEquipamiento.choices,
            "tipos_json": [
                {
                    "id": t.pk,
                    "nombre": t.nombre,
                    "requiere_serie": t.requiere_numero_serie,
                }
                for t in TipoEquipamiento.objects.all().order_by("nombre")
            ],
        }
        return render(
            request,
            "admin/armamento/equipamiento/add_form.html",
            contexto,
        )

    def add_view(self, request, form_url="", extra_context=None):
        """VENTANA DE ALTA DE EQUIPAMIENTO: autocompletado por tipo/marca/modelo/N/S."""
        if request.method == "POST":
            from django.core.exceptions import ValidationError
            from apps.armamento.services import EquipamientoService, IngresoEquipamientoDTO

            tipo_id = request.POST.get("tipo_id", "").strip()
            marca = request.POST.get("marca", "").strip()
            modelo = request.POST.get("modelo", "").strip()
            numero_serie = request.POST.get("numero_serie", "").strip()
            estado = request.POST.get("estado", "").strip() or "DISPONIBLE"
            stock_raw = request.POST.get("stock_disponible", "").strip()
            lote_codigo = request.POST.get("lote_codigo", "").strip()

            valores = {
                "tipo_id": tipo_id,
                "marca": marca,
                "modelo": modelo,
                "numero_serie": numero_serie,
                "estado": estado,
                "stock_disponible": stock_raw,
                "lote_codigo": lote_codigo,
            }

            errores: list[str] = []
            if not tipo_id:
                errores.append("Seleccione el Tipo de Equipamiento.")
            if not modelo:
                errores.append("Indique el Modelo del equipamiento (ej: TL6, ARAD 5).")
            if numero_serie and lote_codigo:
                errores.append(
                    "Un ítem se registra con N° de Serie O con Lote/Stock, no ambos."
                )

            if not errores:
                try:
                    stock = int(stock_raw) if stock_raw else 1
                except (TypeError, ValueError):
                    stock = 1

                dto = IngresoEquipamientoDTO(
                    tipo_equipamiento_id=int(tipo_id),
                    modelo=modelo,
                    marca=marca,
                    numero_serie=numero_serie or None,
                    cantidad=stock,
                    lote_codigo=lote_codigo or None,
                )
                try:
                    creado = EquipamientoService.ingresar_equipamiento(dto)
                    # El servicio siempre inicia como DISPONIBLE; respetamos el estado elegido.
                    if estado and estado != creado.estado:
                        creado.estado = estado
                        creado.save(update_fields=["estado", "actualizado_en"])
                except ValidationError as exc:
                    errores = list(exc.messages)

            if errores:
                return self._render_ventana_alta(request, valores, errores)

            messages.success(
                request,
                f"Equipamiento registrado correctamente: {creado}",
            )
            return redirect(reverse("admin:armamento_equipamiento_changelist"))

        return self._render_ventana_alta(request)

    @admin.display(description="Tipo")
    def tipo_nombre(self, obj: Equipamiento) -> str:
        return obj.tipo.nombre


class MovimientoInventarioItemInline(admin.TabularInline):
    """Detalle de solo lectura: el movimiento se registra desde la SPA."""

    model = MovimientoInventarioItem
    extra = 0
    can_delete = False
    readonly_fields = (
        "equipamiento", "tipo_nombre", "modelo", "marca", "numero_serie",
        "lote_codigo", "cantidad", "estado_anterior", "estado_nuevo",
    )

    def has_add_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(admin.ModelAdmin):
    """Bitácora de altas y bajas del inventario (solo lectura)."""

    list_display = (
        "id", "tipo", "documento_tipo", "documento_numero", "documento_fecha",
        "motivo_corto", "registrado_por", "creado_en",
    )
    list_filter = ("tipo", "documento_tipo", "documento_fecha")
    search_fields = ("motivo", "documento_numero", "documento_referencia")
    date_hierarchy = "creado_en"
    list_display_links = None
    inlines = [MovimientoInventarioItemInline]

    def has_add_permission(self, request) -> bool:
        # Los movimientos se crean por la API, que aplica las reglas de negocio.
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        # Es evidencia de trazabilidad: no se elimina desde el admin.
        return False

    @admin.display(description="Motivo")
    def motivo_corto(self, obj: MovimientoInventario) -> str:
        texto = (obj.motivo or "").strip().replace("\n", " ")
        return texto[:60] + ("…" if len(texto) > 60 else "")
