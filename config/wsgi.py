"""
Configuración WSGI para el proyecto SIGARM.

Expone el invocable WSGI como una variable de nivel de módulo llamada 'application'.
"""

import os
from django.core.wsgi import get_wsgi_application

# Gunicorn/WSGI siempre corre en producción (PostgreSQL/Supabase + frontend
# compilado). Se fuerza el módulo de settings para que una variable de entorno
# mal configurada en el hosting no haga caer a Django en SQLite (desarrollo).
# El desarrollo local usa `manage.py runserver`, que sí carga development.py.
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.production"

application = get_wsgi_application()