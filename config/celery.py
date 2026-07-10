"""
Punto de entrada de Celery para SIGARM.

Descubre automáticamente las tareas (`tasks.py`) de cada app en `INSTALLED_APPS`
(ej. `apps/alertas/tasks.py` de la FASE 4) y las ejecuta según el
`CELERY_BEAT_SCHEDULE` definido en `settings/base.py`.
"""

from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("sigarm")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self) -> None:
    """Tarea de diagnóstico para verificar que el worker Celery está operativo."""
    print(f"Request: {self.request!r}")
    
"""
Asegura que Celery se cargue junto con Django al iniciar el proyecto,
para que las tareas definidas con @shared_task en cada app sean reconocidas.
"""

from __future__ import annotations

from .celery import app as celery_app

__all__ = ("celery_app",)
