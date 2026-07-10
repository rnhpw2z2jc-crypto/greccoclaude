"""Configuración de la aplicación `alertas`."""

from __future__ import annotations

from django.apps import AppConfig


class AlertasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.alertas"
    verbose_name = "Alertas Operativas"
