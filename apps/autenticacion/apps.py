"""
Configuración de la aplicación `autenticacion`.

El nombre visible en el admin deja explícito que este módulo está en
modo monitoreo/inactivo, para que quede claro al administrador que el
flujo biométrico aún no está operativo.
"""

from __future__ import annotations

from django.apps import AppConfig


class AutenticacionConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.autenticacion"
    verbose_name = "Autenticación Biométrica (Inactivo — Monitoreo)"
