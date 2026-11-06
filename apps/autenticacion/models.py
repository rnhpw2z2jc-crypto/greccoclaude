"""
Modelos de dominio para la aplicación `autenticacion`.

Gestiona:
- El registro de intentos de autenticación biométrica (auditoría de acceso).
- El control de seguridad por efectivo (intentos fallidos y bloqueo temporal).
- Las sesiones activas emitidas tras una autenticación exitosa.

La verificación biométrica se simula como un esquema 1:1: el efectivo se
identifica primero por CIP y luego se contrasta la huella capturada contra
el hash almacenado en `Personal.huella_digital_id` (evita comparación 1:N
contra toda la base biométrica, más realista y seguro).
"""

from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.personal.models import Personal


class IntentoAutenticacion(models.Model):
    """
    Registro de auditoría de cada intento de autenticación biométrica,
    exitoso o fallido, realizado sobre el sistema SIGARM.
    """

    class Resultado(models.TextChoices):
        EXITOSO = "EXITOSO", "Exitoso"
        FALLIDO_PASSWORD = "FALLIDO_PASSWORD", "Contraseña incorrecta"
        FALLIDO_NO_APTO = "FALLIDO_NO_APTO", "Personal no apto para el servicio"
        FALLIDO_BLOQUEADO = "FALLIDO_BLOQUEADO", "Cuenta bloqueada temporalmente"
        FALLIDO_CIP_INEXISTENTE = (
            "FALLIDO_CIP_INEXISTENTE",
            "CIP no registrado en el sistema",
        )
        FALLIDO_SIN_PASSWORD = (
            "FALLIDO_SIN_PASSWORD",
            "El efectivo no tiene contraseña configurada",
        )

    personal = models.ForeignKey(
        Personal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="intentos_autenticacion",
        help_text="Nulo si el CIP ingresado no corresponde a ningún efectivo registrado.",
    )
    cip_ingresado: str = models.CharField(
        max_length=9,
        help_text="CIP tal como fue ingresado/capturado en el intento.",
    )
    resultado: str = models.CharField(max_length=40, choices=Resultado.choices)
    ip_origen: str | None = models.GenericIPAddressField(null=True, blank=True)
    dispositivo: str | None = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        help_text="Identificador del dispositivo/lector biométrico de origen.",
    )
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Intento de Autenticación"
        verbose_name_plural = "Intentos de Autenticación"
        ordering = ["-fecha"]
        indexes = [
            models.Index(fields=["cip_ingresado"]),
            models.Index(fields=["resultado"]),
            models.Index(fields=["fecha"]),
        ]

    def __str__(self) -> str:
        return f"[{self.fecha:%Y-%m-%d %H:%M:%S}] CIP {self.cip_ingresado} -> {self.resultado}"


class ControlAccesoSeguridad(models.Model):
    """
    Estado de seguridad de acceso asociado 1:1 a un efectivo (`Personal`).

    Acumula intentos fallidos consecutivos y determina si el efectivo se
    encuentra bajo bloqueo temporal por motivos de seguridad.
    """

    personal = models.OneToOneField(
        Personal,
        on_delete=models.CASCADE,
        related_name="control_acceso",
    )
    intentos_fallidos_consecutivos: int = models.PositiveSmallIntegerField(default=0)
    bloqueado_hasta = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Si tiene valor y es futuro, el efectivo está bloqueado hasta esa fecha/hora.",
    )
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Control de Acceso y Seguridad"
        verbose_name_plural = "Controles de Acceso y Seguridad"

    def __str__(self) -> str:
        return f"Seguridad de {self.personal.cip} - Fallos: {self.intentos_fallidos_consecutivos}"


class SesionActiva(models.Model):
    """
    Representa una sesión operativa vigente emitida tras una autenticación
    biométrica exitosa. Utilizada como control de turno/servicio dentro
    del sistema SIGARM (no reemplaza el sistema de sesión propio de Django).
    """

    personal = models.ForeignKey(
        Personal,
        on_delete=models.CASCADE,
        related_name="sesiones",
    )
    token: str = models.CharField(max_length=64, unique=True, editable=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_expiracion = models.DateTimeField()
    activa: bool = models.BooleanField(default=True)
    ip_origen: str | None = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Sesión Activa"
        verbose_name_plural = "Sesiones Activas"
        ordering = ["-fecha_creacion"]
        indexes = [
            models.Index(fields=["token"]),
            models.Index(fields=["activa"]),
        ]

    def __str__(self) -> str:
        estado = "ACTIVA" if self.activa else "CERRADA"
        return f"Sesión {estado} de {self.personal.cip} (exp: {self.fecha_expiracion:%Y-%m-%d %H:%M})"


class PerfilUsuario(models.Model):
    """
    Perfil y nivel de acceso del usuario técnico que ingresa a SIGARM.

    El sistema de login de la SPA usa `django.contrib.auth.User`; este perfil
    le agrega el rol operativo. Los armeros/encargados pueden efectuar y
    recibir armamento y equipo balístico (crear/actualizar afectaciones,
    procesar devoluciones e internamientos); el perfil de consulta solo puede
    leer.
    """

    class Rol(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        ARMERO = "ARMERO", "Armero / Encargado"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
        help_text="Usuario técnico de Django al que pertenece este perfil.",
    )
    rol: str = models.CharField(
        max_length=12,
        choices=Rol.choices,
        default=Rol.ARMERO,
        help_text="Nivel de acceso del usuario dentro de SIGARM.",
    )
    telefono: str = models.CharField(
        max_length=20,
        blank=True,
        default="",
        help_text="Teléfono/Celular de contacto del usuario.",
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Perfil de Usuario"
        verbose_name_plural = "Perfiles de Usuario"
        ordering = ["user__username"]

    def __str__(self) -> str:
        return f"{self.user.username} · {self.get_rol_display()}"
