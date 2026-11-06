# ──────────────────────────────────────────────────────────────
# SIGARM · imagen de producción (Django + SPA Vue + WhiteNoise)
# Construye el frontend y lo deja servido por Django en /static/.
# ──────────────────────────────────────────────────────────────
FROM node:20-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN VITE_BUILD_BASE=/static/ npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.production

WORKDIR /app

# Dependencias del sistema para psycopg2 / Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend /app/frontend/dist ./frontend/dist

# collectstatic no necesita base de datos: usa settings de desarrollo para
# evitar exigir DATABASE_URL durante el build de la imagen.
RUN python manage.py collectstatic --noinput --settings=config.settings.development

EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 120 --access-logfile - --error-logfile -"]
