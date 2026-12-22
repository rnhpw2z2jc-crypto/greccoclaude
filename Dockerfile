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
        libcairo2-dev pkg-config python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend /app/frontend/dist ./frontend/dist

# collectstatic con los settings de PRODUCCIÓN para generar el manifiesto
# (hashed filenames) que exige WhiteNoise. No se conecta a la base de datos:
# las variables son solo para que `env()` pueda leerlas durante el build.
RUN DJANGO_SECRET_KEY=build-only-secret-key-not-used-at-runtime \
    DJANGO_ALLOWED_HOSTS=localhost \
    DATABASE_URL=postgres://build:build@localhost:5432/build \
    python manage.py collectstatic --noinput --settings=config.settings.production

EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput --settings=config.settings.production && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 120 --access-logfile - --error-logfile -"]
