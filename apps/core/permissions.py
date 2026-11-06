"""
Permisos y niveles de acceso de SIGARM.

El sistema distingue dos roles operativos sobre el usuario técnico de Django
(`auth.User`), almacenados en `apps.autenticacion.models.PerfilUsuario`:

- ADMIN    : administrador total (gestiona usuarios y todos los módulos).
- ARMERO   : armero/encargado; efectúa y recibe armamento y equipo balístico.

No existe un rol de solo consulta: todo usuario autenticado debe ser ADMIN o
ARMERO para poder usar la API.

`request.user` también puede ser un `Personal` cuando se usa la autenticación
por token de turno (`X-SIGARM-Token`); a ese caso se le asigna el rol ARMERO.
"""

from __future__ import annotations

from rest_framework.permissions import IsAuthenticated

ROL_ADMIN: str = "ADMIN"
ROL_ARMERO: str = "ARMERO"

ROLES_OPERATIVOS: frozenset[str] = frozenset({ROL_ADMIN, ROL_ARMERO})


def rol_de(user) -> str | None:
    """Devuelve el rol efectivo del usuario autenticado (o None si no tiene)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None

    # El superusuario de Django siempre es administrador, aunque no tenga perfil.
    if getattr(user, "is_superuser", False):
        return ROL_ADMIN

    # `getattr` devuelve None cuando el User no tiene perfil asociado
    # (RelatedObjectDoesNotExist hereda de AttributeError).
    perfil = getattr(user, "perfil", None)
    if perfil is not None:
        return perfil.rol

    # El personal técnico del admin conserva capacidad operativa.
    if getattr(user, "is_staff", False):
        return ROL_ARMERO

    # Autenticación por token de turno: `request.user` es un `Personal`.
    if hasattr(user, "cip"):
        return ROL_ARMERO

    return None


def puede_operar(user) -> bool:
    """True si el usuario tiene un rol operativo habilitado."""
    return rol_de(user) in ROLES_OPERATIVOS


class PuedeOperar(IsAuthenticated):
    """
    Permiso global de la API.

    Exige sesión activa **y** un rol operativo (ADMIN o ARMERO) para cualquier
    operación, incluida la lectura. Un usuario sin rol queda bloqueado (403).
    """

    message = "Su usuario no tiene un rol habilitado en SIGARM."

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        return puede_operar(request.user)


class EsAdministrador(IsAuthenticated):
    """Permiso exclusivo para la gestión de usuarios y configuración."""

    message = "Solo un administrador puede realizar esta acción."

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        return rol_de(request.user) == ROL_ADMIN
