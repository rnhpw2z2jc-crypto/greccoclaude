"""
Capa de servicios para la aplicación `autenticacion`.

Contiene toda la lógica de negocio referente a:
- Enrolamiento de huella digital (simulada) de un efectivo.
- Verificación biométrica 1:1 (CIP + huella) con control de intentos y bloqueo.
- Emisión, validación y cierre de sesiones activas (tokens de turno/servicio).

Ningún modelo ni futura vista contiene lógica de negocio: todo pasa por
las clases de servicio definidas en este archivo.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.autenticacion.models import (
    ControlAccesoSeguridad,
    IntentoAutenticacion,
    SesionActiva,
)
from apps.personal.models import Personal
from apps.personal.services import PersonalService

# --- Parámetros de seguridad del módulo biométrico ---
MAX_INTENTOS_FALLIDOS: int = 3
MINUTOS_BLOQUEO_TEMPORAL: int = 15
HORAS_DURACION_SESION: int = 8  # Duración de un turno operativo estándar


@dataclass(frozen=True)
class IntentoAutenticacionDTO:
    """Datos de entrada de un intento de autenticación biométrica."""

    cip: str
    huella_capturada: str
    ip_origen: str | None = None
    dispositivo: str | None = None


class AutenticacionBiometricaError(ValidationError):
    """Excepción específica para fallos del subsistema de autenticación biométrica."""


class BiometriaService:
    """Servicio encargado del enrolamiento de huellas digitales del efectivo."""

    @staticmethod
    @transaction.atomic
    def enrolar_huella(personal_id: int, huella_hash: str) -> Personal:
        """
        Registra o actualiza el hash de huella digital biométrica de un efectivo.

        Args:
            personal_id: PK del efectivo (`Personal`) a enrolar.
            huella_hash: Hash/identificador simulado de la huella capturada.

        Returns:
            La instancia de `Personal` actualizada.

        Raises:
            ValidationError: Si el efectivo no existe, el hash está vacío,
                o el hash ya se encuentra asignado a otro efectivo.
        """
        if not huella_hash or not huella_hash.strip():
            raise ValidationError("El hash de huella digital no puede estar vacío.")

        huella_hash = huella_hash.strip()

        try:
            personal = Personal.objects.get(pk=personal_id)
        except Personal.DoesNotExist as exc:
            raise ValidationError(
                f"No existe personal con id={personal_id}."
            ) from exc

        ya_asignada = (
            Personal.objects.filter(huella_digital_id=huella_hash)
            .exclude(pk=personal.pk)
            .exists()
        )
        if ya_asignada:
            raise ValidationError(
                "Esta huella digital ya se encuentra enrolada a otro efectivo."
            )

        personal.huella_digital_id = huella_hash
        personal.save(update_fields=["huella_digital_id", "actualizado_en"])
        return personal


class AutenticacionService:
    """
    Servicio principal de autenticación biométrica y gestión de sesiones
    operativas del sistema SIGARM.
    """

    # ------------------------------------------------------------------
    # Autenticación
    # ------------------------------------------------------------------
    @staticmethod
    @transaction.atomic
    def autenticar(data: IntentoAutenticacionDTO) -> SesionActiva:
        """
        Ejecuta el flujo completo de autenticación biométrica 1:1:

        1. Ubica al efectivo por CIP.
        2. Verifica que no se encuentre bajo bloqueo de seguridad.
        3. Verifica que tenga huella enrolada.
        4. Contrasta la huella capturada contra la almacenada.
        5. Verifica que el efectivo esté APTO para el servicio (estado ACTIVO).
        6. Registra el intento (éxito o fallo) y actualiza el contador de seguridad.
        7. Si todo es correcto, emite una `SesionActiva` con token y expiración.

        Args:
            data: DTO con CIP, huella capturada, y metadatos opcionales.

        Returns:
            La `SesionActiva` recién creada.

        Raises:
            AutenticacionBiometricaError: Ante cualquier fallo del flujo,
                con un mensaje descriptivo del motivo específico.
        """
        personal = Personal.objects.filter(cip=data.cip).first()

        if personal is None:
            AutenticacionService._registrar_intento(
                personal=None,
                data=data,
                resultado=IntentoAutenticacion.Resultado.FALLIDO_CIP_INEXISTENTE,
            )
            raise AutenticacionBiometricaError(
                "CIP no registrado en el sistema SIGARM."
            )

        control, _ = ControlAccesoSeguridad.objects.get_or_create(personal=personal)

        if AutenticacionService._esta_bloqueado(control):
            AutenticacionService._registrar_intento(
                personal=personal,
                data=data,
                resultado=IntentoAutenticacion.Resultado.FALLIDO_BLOQUEADO,
            )
            raise AutenticacionBiometricaError(
                f"Efectivo bloqueado por seguridad hasta "
                f"{control.bloqueado_hasta:%Y-%m-%d %H:%M:%S}."
            )

        if not personal.huella_digital_id:
            AutenticacionService._registrar_intento(
                personal=personal,
                data=data,
                resultado=IntentoAutenticacion.Resultado.FALLIDO_SIN_HUELLA_ENROLADA,
            )
            raise AutenticacionBiometricaError(
                "El efectivo no tiene huella digital enrolada. Contacte al SAM DIROPESP."
            )

        if not AutenticacionService._huella_coincide(
            personal.huella_digital_id, data.huella_capturada
        ):
            AutenticacionService._registrar_fallo_y_evaluar_bloqueo(control)
            AutenticacionService._registrar_intento(
                personal=personal,
                data=data,
                resultado=IntentoAutenticacion.Resultado.FALLIDO_HUELLA,
            )
            raise AutenticacionBiometricaError(
                "La huella digital capturada no coincide con el registro biométrico."
            )

        if not PersonalService.validar_apto_para_servicio(personal):
            AutenticacionService._registrar_intento(
                personal=personal,
                data=data,
                resultado=IntentoAutenticacion.Resultado.FALLIDO_NO_APTO,
            )
            raise AutenticacionBiometricaError(
                f"El efectivo se encuentra en estado '{personal.estado}' y no es apto "
                "para operar en el servicio."
            )

        # Autenticación exitosa: se resetea el contador de intentos fallidos.
        control.intentos_fallidos_consecutivos = 0
        control.bloqueado_hasta = None
        control.save(update_fields=["intentos_fallidos_consecutivos", "bloqueado_hasta", "actualizado_en"])

        AutenticacionService._registrar_intento(
            personal=personal,
            data=data,
            resultado=IntentoAutenticacion.Resultado.EXITOSO,
        )

        return AutenticacionService._emitir_sesion(personal, data.ip_origen)

    # ------------------------------------------------------------------
    # Gestión de sesiones
    # ------------------------------------------------------------------
    @staticmethod
    def _emitir_sesion(personal: Personal, ip_origen: str | None) -> SesionActiva:
        """Genera y persiste una nueva `SesionActiva` con token único."""
        token = secrets.token_hex(32)
        expiracion = timezone.now() + timedelta(hours=HORAS_DURACION_SESION)

        return SesionActiva.objects.create(
            personal=personal,
            token=token,
            fecha_expiracion=expiracion,
            activa=True,
            ip_origen=ip_origen,
        )

    @staticmethod
    def validar_sesion(token: str) -> Personal:
        """
        Valida que un token de sesión esté activo y vigente, retornando
        al efectivo propietario.

        Args:
            token: Token de sesión a validar.

        Returns:
            La instancia de `Personal` propietaria de la sesión.

        Raises:
            AutenticacionBiometricaError: Si el token no existe, está
                cerrado, o ha expirado.
        """
        sesion = SesionActiva.objects.filter(token=token).first()

        if sesion is None:
            raise AutenticacionBiometricaError("Token de sesión inválido.")

        if not sesion.activa:
            raise AutenticacionBiometricaError("La sesión ha sido cerrada.")

        if sesion.fecha_expiracion <= timezone.now():
            sesion.activa = False
            sesion.save(update_fields=["activa"])
            raise AutenticacionBiometricaError("La sesión ha expirado.")

        return sesion.personal

    @staticmethod
    def cerrar_sesion(token: str) -> bool:
        """
        Cierra (invalida) una sesión activa de forma explícita.

        Args:
            token: Token de la sesión a cerrar.

        Returns:
            True si se cerró una sesión activa, False si el token no
            existe o ya estaba cerrado.
        """
        actualizado = SesionActiva.objects.filter(
            token=token, activa=True
        ).update(activa=False)
        return bool(actualizado)

    # ------------------------------------------------------------------
    # Helpers internos de seguridad
    # ------------------------------------------------------------------
    @staticmethod
    def _huella_coincide(huella_almacenada: str, huella_capturada: str) -> bool:
        """
        Compara la huella capturada contra la almacenada.

        Nota: en un entorno real, `huella_capturada` debe llegar ya
        procesada/hasheada por el middleware del lector biométrico
        (ej. SDK del sensor), nunca en crudo. Se usa `secrets.compare_digest`
        para mitigar ataques de temporización.
        """
        if not huella_capturada:
            return False
        return secrets.compare_digest(huella_almacenada, huella_capturada.strip())

    @staticmethod
    def _esta_bloqueado(control: ControlAccesoSeguridad) -> bool:
        """Determina si un `ControlAccesoSeguridad` está actualmente bloqueado."""
        return bool(
            control.bloqueado_hasta and control.bloqueado_hasta > timezone.now()
        )

    @staticmethod
    def _registrar_fallo_y_evaluar_bloqueo(control: ControlAccesoSeguridad) -> None:
        """
        Incrementa el contador de intentos fallidos consecutivos y aplica
        bloqueo temporal si se alcanza el umbral `MAX_INTENTOS_FALLIDOS`.
        """
        control.intentos_fallidos_consecutivos += 1

        if control.intentos_fallidos_consecutivos >= MAX_INTENTOS_FALLIDOS:
            control.bloqueado_hasta = timezone.now() + timedelta(
                minutes=MINUTOS_BLOQUEO_TEMPORAL
            )

        control.save(update_fields=["intentos_fallidos_consecutivos", "bloqueado_hasta", "actualizado_en"])

    @staticmethod
    def _registrar_intento(
        personal: Personal | None,
        data: IntentoAutenticacionDTO,
        resultado: str,
    ) -> IntentoAutenticacion:
        """Persiste un registro de auditoría en `IntentoAutenticacion`."""
        return IntentoAutenticacion.objects.create(
            personal=personal,
            cip_ingresado=data.cip,
            resultado=resultado,
            ip_origen=data.ip_origen,
            dispositivo=data.dispositivo,
        )
