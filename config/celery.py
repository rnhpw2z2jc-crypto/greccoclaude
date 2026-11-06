"""
Punto de entrada de Celery para SIGARM.

Registra las tareas (`tasks.py`) de cada app: los módulos de tareas se
importan explícitamente para garantizar que cada `@shared_task` quede
registrado en la instancia `app` (además de `autodiscover_tasks()` como
redundancia para futuras apps).
"""

from __future__ import annotations

import os

import django
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
django.setup()

app = Celery("sigarm")
app.config_from_object("django.conf:settings", namespace="CELERY")

import apps.alertas.tasks  # noqa: E402,F401  (registra @shared_task en `app`)
import apps.operaciones.tasks  # noqa: E402,F401
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self) -> None:
    """Tarea de diagnóstico para verificar que el worker Celery está operativo."""
    print(f"Request: {self.request!r}")