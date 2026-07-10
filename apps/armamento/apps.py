"""Configuración de la aplicación `armamento`."""

from __future__ import annotations

from django.apps import AppConfig


class ArmamentoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.armamento"
    verbose_name = "Armamento y Equipamiento (SAM DIROPESP)"
