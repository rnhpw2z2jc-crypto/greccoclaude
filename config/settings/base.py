"""
Configuración base de SIGARM, compartida por todos los ambientes.

Los ambientes específicos (`development.py`, `production.py`) heredan de
este módulo y sobreescriben únicamente lo necesario.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY: str = env("DJANGO_SECRET_KEY", default="inseguro-solo-para-desarrollo")

# ----------------------------------------------------------------------
# Aplicaciones instaladas
# ----------------------------------------------------------------------
DJANGO_APPS: list[str] = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS: list[str] = [
    "rest_framework",
    "corsheaders",
    "django_celery_beat",
    "django_celery_results",
]

LOCAL_APPS: list[str] = [
    "apps.personal.apps.PersonalConfig",
    "apps.armamento.apps.ArmamentoConfig",
    "apps.autenticacion.apps.AutenticacionConfig",
    "apps.afectaciones.apps.AfectacionesConfig",
    "apps.auditoria.apps.AuditoriaConfig",
    "apps.alertas.apps.AlertasConfig",
]

INSTALLED_APPS: list[str] = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ----------------------------------------------------------------------
# Middleware
# ----------------------------------------------------------------------
MIDDLEWARE: list[str] = [

    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # 📱 Línea para los estilos en el celular
    "django.contrib.sessions.middleware.SessionMiddleware",
    # ... los demás se quedan igual ...
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Middleware propio de SIGARM (FASE 4): audita cada petición a /api/.
    "apps.auditoria.middleware.AuditoriaMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],  # 👈 DEJA ESTA LÍNEA EXACTAMENTE ASÍ
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# ----------------------------------------------------------------------
# Base de datos temporal SQLite para desarrollo (Requisito local)
# ----------------------------------------------------------------------
# NOTA: Cambiamos temporalmente el motor de PostgreSQL a SQLite para que 
# puedas levantar la web en tu computadora de inmediato sin instalar programas pesados.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ----------------------------------------------------------------------
# Validación de contraseñas (para el `User` técnico de Django admin)
# ----------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ----------------------------------------------------------------------
# Internacionalización
# ----------------------------------------------------------------------
LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

import os

STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")

# Comprime los archivos para que cargue rápido con los datos del celular
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

# ----------------------------------------------------------------------
# Django REST Framework
# ----------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.autenticacion.authentication.SesionActivaAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "autenticacion": "10/min",
    },
    "EXCEPTION_HANDLER": "config.exceptions.sigarm_exception_handler",
}

# ----------------------------------------------------------------------
# CORS
# ----------------------------------------------------------------------
CORS_ALLOWED_ORIGINS: list[str] = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True

# ----------------------------------------------------------------------
# Celery (FASE 4: tareas asíncronas de alertas)
# ----------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = "django-db"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

ALLOWED_HOSTS = ["*", "127.0.0.1", "localhost"]

CELERY_BEAT_SCHEDULE = {
    "verificar-afectaciones-vencidas": {
        "task": "alertas.verificar_afectaciones_vencidas",
        "schedule": timedelta(hours=6),
    },
    "verificar-stock-bajo": {
        "task": "alertas.verificar_stock_bajo",
        "schedule": timedelta(hours=12),
    },
    "verificar-mantenimiento-prolongado": {
        "task": "alertas.verificar_mantenimiento_prolongado",
        "schedule": timedelta(hours=24),
    },
    "verificar-cuentas-bloqueadas": {
        "task": "alertas.verificar_cuentas_bloqueadas",
        "schedule": timedelta(minutes=15),
    },
}

# ----------------------------------------------------------------------
# Logging (Corregido y bien cerrado)
# ----------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name} - {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "sigarm": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
    },
}