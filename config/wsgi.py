"""
Configuración WSGI para el proyecto SIGARM.

Expone el invocable WSGI como una variable de nivel de módulo llamada 'application'.
"""

import os
from django.core.wsgi import get_wsgi_application

# Establece el archivo de configuración por defecto (usando local para tu desarrollo)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

application = get_wsgi_application()