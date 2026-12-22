"""
Configuración de PRODUCCIÓN de SIGARM.

Se activa con `DJANGO_SETTINGS_MODULE=config.settings.production` y toma los
secretos del entorno (nunca del repositorio). Pensada para un servidor de
aplicaciones (Render/Railway/Fly.io) con PostgreSQL gestionado (Supabase,
Neon, Railway...) y el frontend compilado servido por Django/WhiteNoise.
"""

from __future__ import annotations

import hashlib
import logging

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import BASE_DIR, env

logger = logging.getLogger("sigarm")

# ----------------------------------------------------------------------
# Núcleo
# ----------------------------------------------------------------------
DEBUG = False

# Clave secreta: se toma de DJANGO_SECRET_KEY (o SECRET_KEY). Si el hosting
# no la definió, se deriva una clave estable del DATABASE_URL para que el
# arranque no falle; es recomendable definir DJANGO_SECRET_KEY en Render.
SECRET_KEY = env("DJANGO_SECRET_KEY", default=env("SECRET_KEY", default=""))

_DEFAULT_ALLOWED_HOSTS = [
    "grecco-sam.onrender.com",
    ".onrender.com",
    "localhost",
    "127.0.0.1",
]
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=_DEFAULT_ALLOWED_HOSTS)

# ----------------------------------------------------------------------
# Base de datos PostgreSQL (OBLIGATORIA en producción)
# ----------------------------------------------------------------------
# Formato: postgres://usuario:clave@host:5432/nombre?sslmode=require
# Acepta también los nombres alternativos que suelen usar los hostings.
_DATABASE_URL = ""
for _var in (
    "DATABASE_URL",
    "DATABASE_URL_UNPOOLED",
    "POSTGRES_URL",
    "POSTGRESQL_URL",
    "DB_URL",
):
    _value = env(_var, default="").strip()
    if _value:
        _DATABASE_URL = _value
        break

if not _DATABASE_URL:
    raise ImproperlyConfigured(
        "Falta DATABASE_URL en las variables de entorno del servidor "
        "(cadena de conexión PostgreSQL de Supabase)."
    )

if not SECRET_KEY:
    SECRET_KEY = hashlib.sha256(
        f"sigarm-secret-fallback-{_DATABASE_URL}".encode()
    ).hexdigest()
    logger.warning(
        "DJANGO_SECRET_KEY no está definida; usando clave derivada. "
        "Defínela en Render para mayor seguridad."
    )

DATABASES = {"default": env.db_url_config(_DATABASE_URL)}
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
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=["https://grecco-sam.onrender.com"],
)
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True

# ----------------------------------------------------------------------
# Archivos estáticos (frontend Vue compilado + admin de Django)
# ----------------------------------------------------------------------
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        # Sin manifiesto obligatorio: si `collectstatic` no se ejecutó en el
        # hosting (runtime Python), el admin de Django fallaba con 500 por
        # "Missing staticfiles manifest entry". CompressedStaticFilesStorage
        # sirve los archivos comprimidos directamente desde staticfiles/.
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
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
