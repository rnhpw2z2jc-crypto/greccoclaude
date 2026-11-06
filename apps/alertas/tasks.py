"""
Tareas asíncronas (Celery) de la aplicación `alertas`.

Se ejecutan periódicamente vía Celery Beat para vigilar proactivamente
el estado del inventario, las afectaciones y la seguridad del sistema.
"""

from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.afectaciones.models import Afectacion
from apps.alertas.models import Alerta
from apps.alertas.services import AlertaService
from apps.armamento.models import Equipamiento
from apps.auditoria.models import EventoSeguridad
from apps.auditoria.services import EventoSeguridadService
from apps.autenticacion.models import ControlAccesoSeguridad

DIAS_MAXIMO_AFECTACION_ARMAMENTO: int = 90
STOCK_MINIMO_LINTERNAS: int = 5
DIAS_MAXIMO_EN_MANTENIMIENTO: int = 15


@shared_task(name="alertas.verificar_afectaciones_vencidas")
def verificar_afectaciones_vencidas() -> int:
    fecha_limite = timezone.now() - timedelta(days=DIAS_MAXIMO_AFECTACION_ARMAMENTO)

    afectaciones_vencidas = Afectacion.objects.filter(
        estado=Afectacion.EstadoAfectacion.ACTIVA,
        fecha_afectacion__lte=fecha_limite,
        equipamiento__numero_serie__isnull=False,
    ).select_related("equipamiento", "personal")

    contador = 0
    for afectacion in afectaciones_vencidas:
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.AFECTACION_VENCIDA,
            nivel=Alerta.Nivel.URGENTE,
            mensaje=(
                f"El equipamiento '{afectacion.equipamiento}' asignado a "
                f"{afectacion.personal.cip} supera los "
                f"{DIAS_MAXIMO_AFECTACION_ARMAMENTO} días sin devolución."
            ),
            equipamiento=afectacion.equipamiento,
            personal=afectacion.personal,
        )
        if alerta:
            contador += 1
            EventoSeguridadService.registrar_evento(
                tipo=EventoSeguridad.TipoEvento.AFECTACION_VENCIDA,
                severidad=EventoSeguridad.Severidad.ALTA,
                descripcion=alerta.mensaje,
                personal=afectacion.personal,
            )

    return contador


@shared_task(name="alertas.verificar_stock_bajo")
def verificar_stock_bajo() -> int:
    lotes_bajos = Equipamiento.objects.filter(
        numero_serie__isnull=True,
        stock_disponible__lt=STOCK_MINIMO_LINTERNAS,
    )

    contador = 0
    for lote in lotes_bajos:
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.STOCK_BAJO,
            nivel=Alerta.Nivel.ADVERTENCIA,
            mensaje=(
                f"El lote '{lote}' tiene stock bajo: "
                f"{lote.stock_disponible or 0} unidades disponibles "
                f"(mínimo esperado: {STOCK_MINIMO_LINTERNAS})."
            ),
            equipamiento=lote,
        )
        if alerta:
            contador += 1

    return contador


@shared_task(name="alertas.verificar_mantenimiento_prolongado")
def verificar_mantenimiento_prolongado() -> int:
    fecha_limite = timezone.now() - timedelta(days=DIAS_MAXIMO_EN_MANTENIMIENTO)

    equipos_en_mantenimiento = Equipamiento.objects.filter(
        estado=Equipamiento.EstadoEquipamiento.MANTENIMIENTO,
        actualizado_en__lte=fecha_limite,
    )

    contador = 0
    for equipo in equipos_en_mantenimiento:
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.MANTENIMIENTO_PENDIENTE,
            nivel=Alerta.Nivel.ADVERTENCIA,
            mensaje=(
                f"El equipamiento '{equipo}' lleva más de "
                f"{DIAS_MAXIMO_EN_MANTENIMIENTO} días en mantenimiento."
            ),
            equipamiento=equipo,
        )
        if alerta:
            contador += 1

    return contador


@shared_task(name="alertas.verificar_cuentas_bloqueadas")
def verificar_cuentas_bloqueadas() -> int:
    controles_bloqueados = ControlAccesoSeguridad.objects.filter(
        bloqueado_hasta__gt=timezone.now()
    ).select_related("personal")

    contador = 0
    for control in controles_bloqueados:
        alerta = AlertaService.crear_alerta_si_no_existe(
            tipo=Alerta.TipoAlerta.CUENTA_BLOQUEADA,
            nivel=Alerta.Nivel.URGENTE,
            mensaje=(
                f"El efectivo '{control.personal.cip}' está bloqueado por "
                f"seguridad hasta {control.bloqueado_hasta:%Y-%m-%d %H:%M:%S} "
                f"({control.intentos_fallidos_consecutivos} intentos fallidos)."
            ),
            personal=control.personal,
        )
        if alerta:
            contador += 1
            EventoSeguridadService.registrar_evento(
                tipo=EventoSeguridad.TipoEvento.BLOQUEO_CUENTA,
                severidad=EventoSeguridad.Severidad.MEDIA,
                descripcion=alerta.mensaje,
                personal=control.personal,
            )

    return contador
