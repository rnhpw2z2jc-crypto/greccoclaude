"""
Middleware de auditoría y seguridad para SIGARM.

Registra de forma transparente cada petición HTTP procesada por la API,
identificando al efectivo autenticado (vía token de `SesionActiva`,
FASE 2) y persistiendo la traza mediante `AuditoriaService`.

Se instala en `MIDDLEWARE` durante la FASE 5 (config/settings).
"""

from __future__ import annotations

import time
from typing import Callable

from django.http import HttpRequest, HttpResponse

from apps.auditoria.services import AuditoriaService, RegistroAuditoriaDTO
from apps.autenticacion.services import AutenticacionBiometricaError, AutenticacionService

HEADER_TOKEN_SESION: str = "X-SIGARM-Token"


class AuditoriaMiddleware:
    """
    Middleware que audita cada petición entrante a la API de SIGARM.

    Responsabilidades:
    - Medir el tiempo de procesamiento de la petición.
    - Resolver al efectivo autenticado a partir del token de sesión
      (header `X-SIGARM-Token`), sin bloquear la petición si es inválido
      (la autorización específica de cada endpoint es responsabilidad
      de las vistas/permissions de DRF).
    - Persistir un `RegistroAuditoria` por cada petición procesada.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        inicio = time.monotonic()

        personal_id = self._resolver_personal_id(request)

        response = self.get_response(request)

        duracion_ms = int((time.monotonic() - inicio) * 1000)

        # Solo se audita tráfico de la API; se ignoran assets estáticos/admin
        # para no saturar la bitácora con ruido irrelevante.
        if request.path.startswith("/api/"):
            AuditoriaService.registrar_peticion(
                RegistroAuditoriaDTO(
                    metodo=request.method or "GET",
                    ruta=request.path,
                    codigo_respuesta=response.status_code,
                    personal_id=personal_id,
                    ip_origen=self._obtener_ip_origen(request),
                    user_agent=request.META.get("HTTP_USER_AGENT", ""),
                    duracion_ms=duracion_ms,
                )
            )

        return response

    @staticmethod
    def _resolver_personal_id(request: HttpRequest) -> int | None:
        """
        Intenta resolver el efectivo autenticado a partir del token de
        sesión enviado en el header `X-SIGARM-Token`. No lanza excepciones:
        si el token es inválido/expirado, simplemente se audita como anónimo.
        """
        token = request.headers.get(HEADER_TOKEN_SESION)
        if not token:
            return None
        try:
            personal = AutenticacionService.validar_sesion(token)
            return personal.pk
        except AutenticacionBiometricaError:
            return None

    @staticmethod
    def _obtener_ip_origen(request: HttpRequest) -> str | None:
        """Obtiene la IP real del cliente, considerando proxies/balanceadores."""
        forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR")

"""
Modelos de dominio para la aplicación `alertas`.

Una `Alerta` es una notificación operativa generada automáticamente
(por tareas Celery) o manualmente, dirigida a los responsables del SAM
DIROPESP para acción correctiva (ej. stock bajo, armamento vencido,
efectivo bloqueado).
"""

from django.db import models

from apps.armamento.models import Equipamiento
from apps.personal.models import Personal


class Alerta(models.Model):
    """
    Notificación operativa dirigida a los responsables del SAM DIROPESP.
    """

    class TipoAlerta(models.TextChoices):
        STOCK_BAJO = "STOCK_BAJO", "Stock bajo de ítem sin serie"
        AFECTACION_VENCIDA = "AFECTACION_VENCIDA", "Afectación excede plazo máximo"
        MANTENIMIENTO_PENDIENTE = "MANTENIMIENTO_PENDIENTE", "Equipamiento en mantenimiento prolongado"
        CUENTA_BLOQUEADA = "CUENTA_BLOQUEADA", "Efectivo con cuenta bloqueada por seguridad"

    class Nivel(models.TextChoices):
        INFORMATIVO = "INFORMATIVO", "Informativo"
        ADVERTENCIA = "ADVERTENCIA", "Advertencia"
        URGENTE = "URGENTE", "Urgente"

    tipo: str = models.CharField(max_length=30, choices=TipoAlerta.choices)
    nivel: str = models.CharField(max_length=15, choices=Nivel.choices)
    mensaje: str = models.TextField()

    equipamiento = models.ForeignKey(
        Equipamiento,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="alertas",
    )
    personal = models.ForeignKey(
        Personal,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="alertas",
    )

    resuelta: bool = models.BooleanField(default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_resolucion = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Alerta"
        verbose_name_plural = "Alertas"
        ordering = ["-fecha_creacion"]
        indexes = [
            models.Index(fields=["tipo"]),
            models.Index(fields=["resuelta"]),
            models.Index(fields=["nivel"]),
        ]
        constraints = [
            # Evita generar alertas duplicadas para el mismo tipo+objeto
            # mientras la alerta previa siga sin resolver.
            models.UniqueConstraint(
                fields=["tipo", "equipamiento", "personal"],
                condition=models.Q(resuelta=False),
                name="uq_alerta_activa_por_tipo_y_objeto",
            ),
        ]

    def __str__(self) -> str:
        estado = "RESUELTA" if self.resuelta else "PENDIENTE"
        return f"[{self.nivel}] {self.tipo} - {estado}"

"""
Capa de servicios para la aplicación `alertas`.

Contiene la lógica de creación idempotente y resolución de alertas
operativas, consumida por las tareas periódicas de Celery (`tasks.py`).
"""


from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from apps.alertas.models import Alerta
from apps.armamento.models import Equipamiento
from apps.personal.models import Personal


class AlertaService:
    """Servicio encargado de la creación y ciclo de vida de las `Alerta`."""

    @staticmethod
    def crear_alerta_si_no_existe(
        tipo: str,
        nivel: str,
        mensaje: str,
        equipamiento: Equipamiento | None = None,
        personal: Personal | None = None,
    ) -> Alerta | None:
        """
        Crea una nueva alerta de forma idempotente: si ya existe una alerta
        PENDIENTE del mismo tipo para el mismo equipamiento/personal, no
        se duplica (evita saturar a los operadores con alertas repetidas
        en cada ejecución del scheduler).

        Args:
            tipo: Uno de `Alerta.TipoAlerta`.
            nivel: Uno de `Alerta.Nivel`.
            mensaje: Descripción legible de la alerta.
            equipamiento: Equipamiento relacionado, si aplica.
            personal: Efectivo relacionado, si aplica.

        Returns:
            La `Alerta` creada, o `None` si ya existía una pendiente equivalente.
        """
        try:
            return Alerta.objects.create(
                tipo=tipo,
                nivel=nivel,
                mensaje=mensaje,
                equipamiento=equipamiento,
                personal=personal,
            )
        except IntegrityError:
            # Ya existe una alerta activa equivalente (constraint uq_alerta_activa_...).
            return None

    @staticmethod
    def resolver_alerta(alerta_id: int) -> Alerta:
        """
        Marca una alerta como resuelta.

        Args:
            alerta_id: PK de la `Alerta` a resolver.

        Returns:
            La instancia de `Alerta` actualizada.

        Raises:
            ValidationError: Si la alerta no existe.
        """
        try:
            alerta = Alerta.objects.get(pk=alerta_id)
        except Alerta.DoesNotExist as exc:
            raise ValidationError(f"No existe alerta con id={alerta_id}.") from exc

        alerta.resuelta = True
        alerta.fecha_resolucion = timezone.now()
        alerta.save(update_fields=["resuelta", "fecha_resolucion"])
        return alerta

    @staticmethod
    def listar_alertas_pendientes(nivel: str | None = None) -> list[Alerta]:
        """
        Retorna las alertas pendientes, opcionalmente filtradas por nivel.

        Args:
            nivel: Uno de `Alerta.Nivel`, o None para no filtrar.

        Returns:
            Lista de `Alerta` pendientes (no resueltas), más recientes primero.
        """
        qs = Alerta.objects.filter(resuelta=False)
        if nivel:
            qs = qs.filter(nivel=nivel)
        return list(qs.select_related("equipamiento", "personal"))

"""
Tareas asíncronas (Celery) de la aplicación `alertas`.

Estas tareas se ejecutan periódicamente vía Celery Beat (configurado en la
FASE 5, `config/settings/`) para vigilar proactivamente el estado del
inventario, las afectaciones y la seguridad del sistema SIGARM, generando
`Alerta`s y `EventoSeguridad` cuando corresponda.
"""

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.afectaciones.models import Afectacion
from apps.alertas.models import Alerta
from apps.alertas.services import AlertaService
from apps.armamento.models import Equipamiento
from apps.auditoria.models import EventoSeguridad
from apps.autenticacion.models import ControlAccesoSeguridad

# --- Umbrales operativos configurables ---
DIAS_MAXIMO_AFECTACION_ARMAMENTO: int = 90
STOCK_MINIMO_LINTERNAS: int = 5
DIAS_MAXIMO_EN_MANTENIMIENTO: int = 15


@shared_task(name="alertas.verificar_afectaciones_vencidas")
def verificar_afectaciones_vencidas() -> int:
    """
    Detecta afectaciones de armamento/equipamiento serializado que superan
    el plazo máximo permitido (`DIAS_MAXIMO_AFECTACION_ARMAMENTO`) sin ser
    devueltas, y genera una `Alerta` de nivel URGENTE por cada una.

    Returns:
        Cantidad de alertas nuevas generadas.
    """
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
    """
    Detecta lotes de equipamiento sin número de serie (Linternas Tácticas)
    cuyo `stock_disponible` cayó por debajo de `STOCK_MINIMO_LINTERNAS`,
    generando una `Alerta` de nivel ADVERTENCIA para reposición.

    Returns:
        Cantidad de alertas nuevas generadas.
    """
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
    """
    Detecta equipamiento serializado que permanece en estado MANTENIMIENTO
    por más de `DIAS_MAXIMO_EN_MANTENIMIENTO` días, generando una `Alerta`
    de nivel ADVERTENCIA para su seguimiento logístico.

    Returns:
        Cantidad de alertas nuevas generadas.
    """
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
    """
    Detecta efectivos actualmente bajo bloqueo de seguridad
    (`ControlAccesoSeguridad.bloqueado_hasta` vigente) y genera una
    `Alerta` de nivel URGENTE junto a un `EventoSeguridad` para revisión
    del Oficial de Seguridad del SAM DIROPESP.

    Returns:
        Cantidad de alertas nuevas generadas.
    """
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
