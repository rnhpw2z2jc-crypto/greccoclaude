from __future__ import annotations

import os

from django.shortcuts import render, redirect
from django.utils import timezone
from django.db.models import Count, Q
from django.urls import reverse
from django.http import HttpResponse, HttpResponseNotFound
from django.conf import settings
from apps.core.permissions import PuedeOperar
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.armamento.models import Equipamiento, TipoEquipamiento
from apps.personal.models import Personal
from apps.auditoria.models import Alerta, EventoSeguridad, RegistroAuditoria
from apps.autenticacion.models import IntentoAutenticacion, SesionActiva
from apps.afectaciones.models import Afectacion


#: Única ruta pública de la SPA (pantalla de credenciales).
SPA_LOGIN_ROUTE = "/login"


def index_spa(request):
    """Sirve el index.html del frontend Vue compilado (SPA).

    Comportamiento "tipo producción": la puerta de acceso se controla en el
    SERVIDOR, no en el navegador. Si la petición no tiene sesión activa, toda
    ruta (acceso directo, marcador, URL escrita a mano, refresh) responde 302
    hacia la pantalla de credenciales, en lugar de entregar la aplicación.
    """
    if not request.user.is_authenticated:
        if request.path.rstrip("/") != SPA_LOGIN_ROUTE:
            return redirect(f"{SPA_LOGIN_ROUTE}?next={request.get_full_path()}")
        # La propia pantalla de login sí se sirve sin sesión.
        return _index_html()

    return _index_html()


def _index_html():
    """Lee y devuelve el index.html compilado del frontend."""
    index_path = os.path.join(settings.FRONTEND_DIST_DIR, "index.html")
    if not os.path.exists(index_path):
        return HttpResponseNotFound(
            "El frontend aún no está compilado. Ejecuta `npm run build` "
            "dentro de la carpeta `frontend/`."
        )
    with open(index_path, "r", encoding="utf-8") as f:
        contenido = f.read()
    return HttpResponse(contenido, content_type="text/html; charset=utf-8")


def inicio(request):
    total = Equipamiento.objects.count()
    disponibles = Equipamiento.objects.filter(estado="DISPONIBLE").count()
    asignados = Equipamiento.objects.filter(estado="ASIGNADO").count()
    mantenimiento = Equipamiento.objects.filter(estado="MANTENIMIENTO").count()

    armas = Equipamiento.objects.filter(
        tipo__nombre__in=["Fusil", "Pistola", "Carabina"]
    ).count()
    equipo = Equipamiento.objects.exclude(
        tipo__nombre__in=["Fusil", "Pistola", "Carabina"]
    ).count()

    ctx = {
        "total": total,
        "disponibles": disponibles,
        "asignados": asignados,
        "mantenimiento": mantenimiento,
        "armas": armas,
        "equipo": equipo,
    }
    return render(request, "inicio.html", ctx)


class DashboardKpisView(APIView):
    """
    GET /api/dashboard/kpis/

    Endpoint de solo lectura que expone los KPIs operativos del dashboard.
    Reutiliza exactamente los mismos cálculos del `dashboard_index` del
    Django Admin; el frontend NO debe recalcular nada.
    """

    permission_classes = [PuedeOperar]

    def get(self, request):
        total_equipo = Equipamiento.objects.count()
        disponibles = Equipamiento.objects.filter(estado__iexact="DISPONIBLE").count()
        en_mantenimiento = Equipamiento.objects.filter(
            estado__iexact="MANTENIMIENTO"
        ).count()
        asignados = Afectacion.objects.filter(estado__iexact="ACTIVA").count()
        if asignados == 0:
            asignados = Afectacion.objects.filter(estado__iexact="ACTIVO").count()
        total_afectaciones = Afectacion.objects.count()
        alertas_pendientes = Afectacion.objects.filter(
            estado__iexact="EXTRAVIADA"
        ).count()

        personal_activo = Personal.objects.filter(estado__iexact="ACTIVO").count()
        if personal_activo == 0:
            personal_activo = Personal.objects.filter(estado__iexact="ACTIVA").count()
        personal_total = Personal.objects.count()

        # Desglose por clase basado en las AFECTACIONES realizadas.
        resumen_por_clase = list(
            TipoEquipamiento.objects.annotate(
                total=Count("equipamientos"),
                disponibles=Count(
                    "equipamientos",
                    filter=Q(equipamientos__estado__iexact="DISPONIBLE"),
                ),
                afectados=Count(
                    "equipamientos__afectaciones",
                    filter=Q(equipamientos__afectaciones__estado__iexact="ACTIVA")
                    | Q(equipamientos__afectaciones__estado__iexact="ACTIVO"),
                ),
            )
            .order_by("-total")
            .values("id", "nombre", "total", "disponibles", "afectados")
        )

        alertas_no_resueltas = Alerta.objects.filter(resuelta=False).count()
        eventos_no_atendidos = EventoSeguridad.objects.filter(atendido=False).count()
        auditoria_hoy = RegistroAuditoria.objects.filter(
            fecha__date=timezone.localtime().date()
        ).count()
        intentos_fallidos = IntentoAutenticacion.objects.exclude(
            resultado__iexact="EXITOSO"
        ).count()
        sesiones_activas = SesionActiva.objects.filter(activa=True).count()

        return Response({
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
            "resumen_por_clase": resumen_por_clase,
        })


class BuscarView(APIView):
    """
    GET /api/dashboard/buscar/?q=...

    Se utiliza para la búsqueda global del panel: mientras el usuario
    escribe, devuelve coincidencias de equipamiento/armamento (por número
    de serie, modelo o marca) y de personal (por apellidos, nombres o CIP).

    Cada resultado incluye la URL del registro en el Django Admin; los
    resultados NO requieren el prefijo de la url de administración.
    """

    permission_classes = [PuedeOperar]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        if len(q) < 2:
            return Response({"resultados": []})

        resultados = []
        equipos = Equipamiento.objects.filter(
            Q(numero_serie__icontains=q)
            | Q(modelo__icontains=q)
            | Q(marca__icontains=q)
            | Q(lote_codigo__icontains=q)
            | Q(tipo__nombre__icontains=q)
        ).select_related("tipo")[:8]
        for e in equipos:
            resultados.append({
                "categoria": "Equipamiento",
                "tipo": e.tipo.nombre,
                "titulo": f"{e.tipo.nombre} {e.modelo}".strip(),
                "detalle": (
                    f"S/N: {e.numero_serie or e.lote_codigo or 's/n'} · {e.estado}"
                ),
                "url": reverse("admin:armamento_equipamiento_change", args=[e.id]),
            })

        efectivos = Personal.objects.filter(
            Q(apellidos__icontains=q)
            | Q(nombres__icontains=q)
            | Q(cip__icontains=q)
            | Q(dni__icontains=q)
        ).select_related("grado")[:8]
        for p in efectivos:
            resultados.append({
                "categoria": "Personal",
                "tipo": str(p.grado),
                "titulo": f"{p.apellidos}, {p.nombres}".strip(),
                "detalle": f"CIP: {p.cip} · {p.grupo_servicio or ''}",
                "url": reverse("admin:personal_personal_change", args=[p.id]),
            })

        return Response({"resultados": resultados})
