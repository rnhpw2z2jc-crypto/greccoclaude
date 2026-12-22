"""
Configuración de PRODUCCIÓN de SIGARM.

Se activa con `DJANGO_SETTINGS_MODULE=config.settings.production` y toma los
secretos del entorno (nunca del repositorio). Pensada para un servidor de
aplicaciones (Render/Railway/Fly.io) con PostgreSQL gestionado (Supabase,
Neon, Railway...) y el frontend compilado servido por Django/WhiteNoise.
"""

from __future__ import annotations

from .base import *  # noqa: F401,F403
from .base import BASE_DIR, env

# ----------------------------------------------------------------------
# Núcleo
# ----------------------------------------------------------------------
DEBUG = False

# Obligatoria en producción: genera una con
#   python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
SECRET_KEY = env("DJANGO_SECRET_KEY")

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

# ----------------------------------------------------------------------
# Base de datos PostgreSQL (OBLIGATORIA en producción)
# ----------------------------------------------------------------------
# Formato: postgres://usuario:clave@host:5432/nombre?sslmode=require
DATABASES = {"default": env.db("DATABASE_URL")}
# Supabase usa un pooler (Supavisor) que puede cerrar conexiones inactivas.
# Mantener conexiones persistentes con `CONN_MAX_AGE > 0` deja a los workers
# de gunicorn con conexiones muertas: toda consulta a la BD falla con 500
# (login, admin, sesiones...) hasta que el proceso se reinicia.
# Con 0 cada petición abre/cierra su conexión a través del pooler y se activa
# la comprobación de salud para no reutilizar conexiones rotas.
DATABASES["default"]["CONN_MAX_AGE"] = 0
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

# ----------------------------------------------------------------------
# Seguridad detrás de proxy / HTTPS
# ----------------------------------------------------------------------
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Si el frontend se sirve desde otro dominio (Vercel) usando rewrites hacia
# este backend, deja "Lax". Si se usa CORS directo cross-site, usa "None".
SESSION_COOKIE_SAMESITE = env("SESSION_COOKIE_SAMESITE", default="Lax")
CSRF_COOKIE_SAMESITE = env("CSRF_COOKIE_SAMESITE", default="Lax")
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "SAMEORIGIN"

# Dominios propios (p. ej. https://sigarm.midominio.pe) y del frontend si
# se despliega aparte (Vercel): https://sigarm.vercel.app
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True

# ----------------------------------------------------------------------
# Archivos estáticos (frontend Vue compilado + admin de Django)
# ----------------------------------------------------------------------
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# ----------------------------------------------------------------------
# Celery
# ----------------------------------------------------------------------
# Si el host no tiene Redis ni worker, deja TRUE para ejecutar las tareas en
# el mismo proceso (suficiente para este sistema).
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=True)

# ----------------------------------------------------------------------
# Email
# ----------------------------------------------------------------------
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend",
)
