"""Configuración específica del ambiente de DESARROLLO."""

from __future__ import annotations

from .base import * # noqa: F401,F403
from .base import env

# Activamos el modo desarrollo para evitar restricciones de seguridad estrictas locales
DEBUG = True

# Permitimos el acceso desde tu navegador local
ALLOWED_HOSTS: list[str] = ["localhost", "127.0.0.1", "*"]

# Habilitamos CORS total para que tu interfaz de Bootstrap conecte sin problemas con la API
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:5500",
]

# CAMBIO CLAVE: En desarrollo, forzamos a Celery a ejecutar todo en directo (síncrono)
# Así el sistema funciona perfectamente SIN necesidad de instalar o levantar un servidor Redis local.
CELERY_TASK_ALWAYS_EAGER = True

# Email de depuración: los correos van a la consola de la terminal en lugar de enviarse.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"