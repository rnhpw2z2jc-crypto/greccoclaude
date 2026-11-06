"""
Tareas asíncronas (Celery) del módulo OPERACIONES (SIGARM).

Se ejecutan periódicamente vía Celery Beat para vigilar:
- Servicios Diarios vencidos (> 24h sin cerrar).
- Equipos sin retorno (NO_RETORNO > 2h de la hora prevista).
- Comisiones vencidas o no iniciadas.
- Internamientos prolongados (> 30 días).
"""

from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.alertas.models import Alerta
from apps.alertas.services import AlertaService
from apps.auditoria.models import EventoSeguridad
from apps.auditoria.services import EventoSeguridadService

DIAS_INTERNAMIENTO_MAXIMO: int = 30
HORAS_SERVICIO_MAXIMO: int = 24
HORAS_NO_RETORNO_TOLERANCIA: int = 2
DIAS_COMISION_NO_INICIADA: int = 3


@shared_task(name="operaciones.cerrar_servicios_vencidos")
def cerrar_servicios_vencidos() -> int:
    """Cierra servicios abiertos por más de 24h y alerta al encargado."""
    from .models import ServicioDiario

    limite = timezone.now() - timedelta(hours=HORAS_SERVICIO_MAXIMO)
    servicios = ServicioDiario.objects.filter(
        estado__in=[ServicioDiario.Estado.ABIERTO, ServicioDiario.Estado.EN_CURSO],
        fecha_apertura__lt=limite,
    ).select_related("grupo", "abierto_por")

    contador = 0
    for s in servicios:
        s.estado = ServicioDiario.Estado.CERRADO_OBSERVADO
        s.fecha_cierre = timezone.now()
        s.observaciones += (
            f"\n[{timezone.now():%Y-%m-%d %H:%M}] "
            "Cierre automático por vencimiento (24h)."
        )
        s.save(update_fields=["estado", "fecha_cierre", "observaciones"])

        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.SERVICIO_VENCIDO,
            nivel=Alerta.Nivel.ALTA,
            mensaje=(
                f"Servicio del {s.fecha} ({s.grupo.nombre}, turno {s.get_turno_display()}) "
                "cerrado automáticamente por exceder 24h."
            ),
        )
        if alerta:
            contador += 1

    return contador


@shared_task(name="operaciones.alertar_no_retorno")
def alertar_no_retorno() -> int:
    """Alerta equipos sin retorno > 2h de la hora prevista."""
    from .models import MovimientoEquipo

    limite = timezone.now() - timedelta(hours=HORAS_NO_RETORNO_TOLERANCIA)
    movs = MovimientoEquipo.objects.filter(
        estado_salida=MovimientoEquipo.EstadoSalida.EN_SERVICIO,
        hora_retorno_prevista__lt=limite,
    ).select_related("equipamiento", "personal")

    contador = 0
    for m in movs:
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.NO_RETORNO,
            nivel=Alerta.Nivel.CRITICA,
            mensaje=(
                f"Equipo {m.equipamiento} no retornó (previsto: "
                f"{m.hora_retorno_prevista:%d/%m/%Y %H:%M}). "
                f"Portador: {m.personal.cip} - {m.personal}."
            ),
            equipamiento=m.equipamiento,
            personal=m.personal,
        )
        if alerta:
            contador += 1
            EventoSeguridadService.registrar_evento(
                tipo=EventoSeguridad.TipoEvento.EQUIPAMIENTO_EXTRAVIADO,
                severidad=EventoSeguridad.Severidad.ALTA,
                descripcion=alerta.mensaje,
                personal=m.personal,
            )

    return contador


@shared_task(name="operaciones.alertar_comisiones_vencidas")
def alertar_comisiones_vencidas() -> int:
    """Alerta comisiones vencidas (EN_CURSO) o no iniciadas (PLANIFICADA)."""
    from .models import ComisionServicio

    hoy = timezone.localdate()
    contador = 0

    for c in ComisionServicio.objects.filter(
        estado=ComisionServicio.Estado.EN_CURSO,
        fecha_fin_prevista__lt=hoy,
    ):
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.COMISION_VENCIDA,
            nivel=Alerta.Nivel.ALTA,
            mensaje=(
                f"Comisión {c.codigo} venció el "
                f"{c.fecha_fin_prevista:%d/%m/%Y} y sigue en curso."
            ),
        )
        if alerta:
            contador += 1

    for c in ComisionServicio.objects.filter(
        estado=ComisionServicio.Estado.PLANIFICADA,
        fecha_inicio__lt=hoy - timedelta(days=DIAS_COMISION_NO_INICIADA),
    ):
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.COMISION_NO_INICIADA,
            nivel=Alerta.Nivel.MEDIA,
            mensaje=(
                f"Comisión {c.codigo} (inicio {c.fecha_inicio:%d/%m/%Y}) "
                "no fue iniciada en la fecha prevista."
            ),
        )
        if alerta:
            contador += 1

    return contador


@shared_task(name="operaciones.alertar_internamientos_prolongados")
def alertar_internamientos_prolongados() -> int:
    """Alerta internamientos activos por más de 30 días."""
    from .models import InternamientoEquipo

    limite = timezone.localdate() - timedelta(days=DIAS_INTERNAMIENTO_MAXIMO)
    internamientos = InternamientoEquipo.objects.filter(
        estado=InternamientoEquipo.Estado.INTERNADO,
        fecha_ingreso__lt=limite,
    ).select_related("equipamiento")

    contador = 0
    for i in internamientos:
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.INTERNAMIENTO_PROLONGADO,
            nivel=Alerta.Nivel.MEDIA,
            mensaje=(
                f"Equipo {i.equipamiento} internado desde "
                f"{i.fecha_ingreso:%d/%m/%Y} "
                f"(> {DIAS_INTERNAMIENTO_MAXIMO} días)."
            ),
            equipamiento=i.equipamiento,
        )
        if alerta:
            contador += 1

    return contador