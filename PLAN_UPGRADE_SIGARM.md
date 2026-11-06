# SIGARM — GRECCO / SAM DIROPESP
## Estructura completa, funcionalidades actuales y plan de upgrade total

> Generado: 18/09/2026 · Entorno de trabajo: `D:\Proyectos\GRECCOCLAUDE`

---

## 1. Resumen ejecutivo

SIGARM es un sistema web de **control de armamento y equipamiento táctico** del Batallón
GRECCO / SAM DIROPESP (PNP). Actualmente funciona como **una sola aplicación**:

```
Vue 3 (SPA)  ──►  Django REST API  ──►  SQLite (dev) / PostgreSQL (prod)
     │                    │
     └── sirve como static de Django (build en /static/)
```

- **Frontend:** Vue 3 + Vite 6 + Pinia + vue-router + axios + Tailwind (dark táctico).
- **Backend:** Django 6.0.6 + DRF 3.17.1 + Celery + Redis (eager en dev) + reportlab (PDF) + openpyxl (Excel).
- **Base de datos:** SQLite en desarrollo, PostgreSQL en producción (psycopg2 ya instalado).
- **Autenticación activa:** sesión Django del Admin, reutilizada por la SPA (cookies HttpOnly + CSRF).
- **Autenticación biométrica de Personal:** implementada en backend pero **deshabilitada** (`AUTENTICACION_PERSONAL_HABILITADA = False`).
- **Servidor activo:** `0.0.0.0:8000`, accesible en `http://172.20.10.2:8000` (LAN / iPhone), con regla de firewall habilitada.

---

## 2. Estructura de directorios

```
GRECCOCLAUDE/
├── manage.py
├── Procfile.txt              → gunicorn config.wsgi (dev settings)
├── iniciar.ps1               → build frontend + runserver local
├── requirements.txt
├── BACKEND_ESTRUCTURA.md     → documentación previa del backend
├── db.sqlite3                → BD de desarrollo (31 tablas)
├── .git/                     → repo (rama main, remoto origin/main)
├── .env                      → NO EXISTE (usa defaults de base.py)
├── data/
│   ├── armamento/ARMAMENTOS...PNP.xlsx     → fuente de datos al almacén
│   └── usuarios/PERSONAL PNP.xlsx          → fuente de datos de personal
│
├── config/                   → núcleo de configuración
│   ├── settings/base.py      → base común (installed apps, middleware, DRF, Celery, LOGGING)
│   ├── settings/development.py → DEBUG=True, CORS total, Celery eager
│   ├── urls.py               → rutas raíz + catch-all SPA
│   ├── wsgi.py / asgi.py     → entrypoints
│   ├── celery.py             → worker Celery + beat
│   ├── exceptions.py         → handler de excepciones DRF
│   │
├── templates/                → admin override (dashboard, login, base_site)
├── static/                   → estáticos personalizados
├── staticfiles/              → estáticos colectados
│
├── apps/
│   ├── core/                 → views SPA/kpis/buscar, auth_views (login/me/logout), pagination, middleware
│   ├── personal/             → Categoria, Grado, Personal (+ comandos importación)
│   ├── armamento/            → TipoEquipamiento, Equipamiento (+ importar_sigarm)
│   ├── afectaciones/         → Afectacion, servicios, reportes PDF/Excel (app principal)
│   ├── auditoria/            → RegistroAuditoria, EventoSeguridad, Alerta (+ middleware)
│   ├── alertas/              → re-exporta Alerta; tasks Celery (4 tareas programadas)
│   └── autenticacion/        → IntentoAutenticacion, ControlAccesoSeguridad, SesionActiva, auth DRF
│
├── frontend/                 → SPA Vue 3
│   └── src/
│       ├── api/http.js       → axios con CSRF + interceptor 401
│       ├── router/index.js   → 8 rutas + guard de auth
│       ├── stores/auth.js    → Pinia auth (me/login/logout)
│       ├── components/       → BadgeEstado.vue, SelectBusqueda.vue
│       └── views/            → Login, Layout, Dashboard, Equipamiento, Personal, Afectaciones, Alertas, Auditoria
└── venv/                     → entorno Python
```

---

## 3. Modelos de datos (esquema actual)

| App | Modelo | Campos principales | Filas actuales |
|---|---|---|---|
| personal | `Categoria` | nombre (unique), descripcion | **6** |
| personal | `Grado` | categoria FK, nombre, orden_jerarquico | **19** |
| personal | `Personal` | cip (unique), dni (unique), nombres, apellidos, categoria FK, grado FK, estado, huella_digital_id, password, telefono, tiene_novedad_pendiente, fecha_inicio_novedad, grupo_servicio | **313** |
| armamento | `TipoEquipamiento` | nombre (unique), requiere_numero_serie, descripcion | **9** |
| armamento | `Equipamiento` | tipo FK, modelo, marca, numero_serie (unique c/nto), estado, stock_disponible, lote_codigo | **1,961** |
| afectaciones | `Afectacion` | personal FK, equipamiento FK, autorizado_por FK, encargado FK, cantidad, estado, fecha_afectacion, fecha_devolucion, estado_devolucion, observaciones | **118** |
| auditoria | `RegistroAuditoria` | personal FK, metodo, ruta, codigo_respuesta, ip_origen, user_agent, duracion_ms, es_operacion_critica, fecha | **1,378** |
| auditoria | `EventoSeguridad` | tipo, severidad, personal FK, descripcion, atendido, fecha_creacion | **0** |
| auditoria | `Alerta` (re-exportada por alertas) | tipo, nivel, mensaje, equipamiento FK, personal FK, resuelta, fecha_creacion | **0** |
| autenticacion | `IntentoAutenticacion` | personal FK, cip_ingresado, resultado, ip_origen, dispositivo, fecha | **43** |
| autenticacion | `ControlAccesoSeguridad` | OneToOne personal, intentos_fallidos, bloqueado_hasta | **2** |
| autenticacion | `SesionActiva` | personal FK, token (unique), fechas, activa, ip_origen | **43** |
| auth (Django) | `User` | admin técnico | **1** (31444673, staff+superuser) |

**Reglas de negocio en BD:**
- `Personal.cip` y `Personal.dni` únicos, validadores (`\d{6,9}` y `\d{8}`).
- `Equipamiento.numero_serie` único cuando no es nulo; stock por lotes para ítems sin serie (linternas).
- `Afectacion`: UniqueConstraint parcial — **un equipamiento no puede tener 2 afectaciones ACTIVAS simultáneas**.
- Índices en: `estado`, `personal+estado`, `equipamiento+estado`, `cip`, `dni`.

---

## 4. API — Endpoints existentes

Todos bajo `/api`, autenticados (sesión Django activa) salvo login.

### Autenticación (SPA, activo)
| Método | Endpoint | Descripción |
|---|---|---|
| POST | `/api/auth/login/` | Login usuario técnico (username/password), csrf_protect |
| POST | `/api/auth/logout/` | Cerrar sesión |
| GET | `/api/auth/me/` | Sesión actual (ensure_csrf_cookie) |
| GET | `/api/dashboard/kpis/` | KPIs del dashboard |
| GET | `/api/dashboard/buscar/` | Buscador global |

### Personal
| Método | Endpoint | Descripción |
|---|---|---|
| CRUD | `/api/personal/categorias/` | Catálogo categorías |
| CRUD | `/api/personal/grados/` | Catálogo grados |
| GET | `/api/personal/personal/` | Lista (filtros estado/categoria/grado, search cip/dni/nombre) |
| POST | `/api/personal/personal/registrar/` | Registrar efectivo |
| PATCH | `/api/personal/personal/{id}/actualizar/` | Editar |
| GET | `/api/personal/personal/activos/` | Solo ACTIVO |

### Armamento
| Método | Endpoint | Descripción |
|---|---|---|
| CRUD | `/api/armamento/tipos/` | Tipos de equipamiento |
| CRUD | `/api/armamento/equipamiento/` | Inventario (filtro estado) |
| POST | `/api/armamento/equipamiento/ingreso/` | Alta de equipo |
| PATCH | `/api/armamento/equipamiento/{id}/actualizar/` | Editar |
| GET | `/api/armamento/equipamiento/disponibles/` | Para afectar |

### Afectaciones (módulo central)
| Método | Endpoint | Descripción |
|---|---|---|
| GET | `/api/afectaciones/afectaciones/` | Lista (ordering -fecha) |
| POST | `/api/afectaciones/afectaciones/afectar/` | Afectar un ítem |
| POST | `/api/afectaciones/afectaciones/afectar-kit/` | Afectar kit multi-ítem |
| POST | `/api/afectaciones/afectaciones/{id}/devolver/` | Devolución (estado_bien/danado/extraviado) |
| PATCH | `/api/afectaciones/afectaciones/{id}/actualizar/` | Editar (equipamiento inmutable) |
| DELETE | `/api/afectaciones/afectaciones/{id}/eliminar/` | Eliminar |
| GET | `/api/afectaciones/afectaciones/por-personal/{personal_id}/` | Afectaciones de un efectivo |
| GET | `/api/afectaciones/afectaciones/ficha-cargo/{personal_id}/` | Ficha JSON |
| GET | `/api/afectaciones/afectaciones/ficha-cargo/{personal_id}/excel/` | Ficha Excel (openpyxl) |
| GET | `/api/afectaciones/afectaciones/ficha-cargo/{personal_id}/pdf/` | Acta PDF (reportlab) — consumida por `window.open` |
| GET | `/api/afectaciones/afectaciones/reporte-general/pdf/` | Reporte general PDF |
| GET | `/api/afectaciones/afectaciones/reporte-general/excel/` | Reporte general Excel |

### Auditoría y Alertas
| Método | Endpoint | Descripción |
|---|---|---|
| GET | `/api/auditoria/eventos/?ordering=-fecha_creacion` | Eventos de seguridad |
| GET | `/api/auditoria/registros/?ordering=-fecha` | Registros de auditoría |
| GET | `/api/alertas/alertas/` | Alertas |
| GET | `/api/alertas/alertas/pendientes/` | Pendientes |
| POST | `/api/alertas/alertas/{id}/resolver/` | Resolver |

### Autenticación biométrica (backend listo, **deshabilitada**)
`POST /api/autenticacion/login/`, `logout/`, `enrolar-huella/` — no montadas mientras
`AUTENTICACION_PERSONAL_HABILITADA=False`.

---

## 5. Funcionalidades corriendo actualmente

1. **Login único** (Django session + CSRF) reutilizado por la SPA.
2. **Dashboard** con KPIs (equipo, disponibles, mantenimiento, asignados, afectaciones, alertas, personal activo), donut de disponibilidad, inventario por tipo, últimas 10 afectaciones.
3. **Gestión de Personal** — CRUD con modales, grados/categorías, botón "Acta" (ficha PDF).
4. **Gestión de Equipamiento** — CRUD, tipos, filtro por estado, alta con N° de serie/lote.
5. **Afectaciones** — asignación de kits multi-ítem (autocompletado con `SelectBusqueda`), autorizador (MESCUA) y encargados (BALBOA/LEIVA/GUTIERREZ) con CIPs hardcodeados, devolución, edición, eliminación, impresión de **Acta de Afectación Temporal** (PDF 1 hoja, B/N, barcode CIP del receptor) y **ficha Excel**.
6. **Alertas** — centro de notificaciones (todas/pendientes), resolver.
7. **Auditoría** — eventos de seguridad + registros de auditoría (middleware registra cada petición `/api/`).
8. **Reportes** — reporte general PDF/Excel de dotación.
9. **Admin Django** — panel técnico con dashboard KPI (template override dark glassmorphism), plantillas de acta/ficha/devolución.
10. **Celery** — 4 tareas programadas (afectaciones vencidas 6h, stock bajo 12h, mantenimiento 24h, cuentas bloqueadas 15min) con **eager en dev** (no requiere Redis local).

---

## 6. Conexiones y configuración de red

| Elemento | Valor |
|---|---|
| Servidor en ejecución | `runserver 0.0.0.0:8000 --noreload` (pid activo) |
| URL local | `http://127.0.0.1:8000/` |
| URL LAN / iPhone | `http://172.20.10.2:8000/` |
| Firewall | Regla "SIGARM Django 8000" → TCP 8000 IN, permitir, todos los perfiles (incluida pública) |
| Admin | `http://172.20.10.2:8000/admin/` (user `31444673`) |
| API base | `http://172.20.10.2:8000/api/` |
| Frontend dev (no usado) | Vite `localhost:5173` con proxy `/api`, `/admin`, `/static` → `:8000` |
| Frontend prod | Build en `frontend/dist`, servido por Django bajo `/static/` (whitenoise) |
| DB dev | SQLite `db.sqlite3` |
| Celery dev | `CELERY_TASK_ALWAYS_EAGER=True` (síncrono, sin Redis) |
| Celery prod (config) | `CELERY_BROKER_URL=redis://localhost:6379/0`, resultados en `django-db` |
| `.env` | No existe → defaults seguros sólo para desarrollo (`SECRET_KEY=inseguro...`) |
| CORS | Dev: `CORS_ALLOW_ALL_ORIGINS=True`. Prod: lista desde env |
| ALLOWED_HOSTS | `["localhost","127.0.0.1","*"]` |

**Flujo SPA-API:** cookie `csrftoken` + header `X-CSRFToken` + `withCredentials: true`; interceptor redirige a `/login` en 401.

---

## 7. Diagnóstico / deuda técnica detectada

Impedimentos y riesgos actuales:

1. **`AUTENTICACION_PERSONAL_HABILITADA = False`** — la autenticación biométrica/CIP está desarrollada pero no activada; la SPA depende de la sesión del Admin, no de un login de efectivo.
2. **CIPs hardcodeados en frontend** (`AfectacionesView.vue:264-265`) para autorizador/encargados — debe ser configuración del backend.
3. **Clave `DJANGO_SECRET_KEY` insegura** en dev (default) y **sin `.env`**.
4. **SQLite vs PostgreSQL** — `db.sqlite3` cumple en dev, pero hay diferencias con prod (el UniqueConstraint parcial funciona en ambos, pero rendimiento/transacciones/concurrencia cambian). 1,961 equipos ya rozan límites de SQLite bajo concurrencia.
5. **Sin migraciones de consolidación** de `Alerta` en `auditoria` (re-export); mezcla de responsabilidades auditoría/alertas.
6. **Frontend sin TypeScript, sin ESLint/Prettier, sin tests**.
7. **Sin suite de pruebas backend unitarias/integración** (no hay `tests.py` con contenido relevante verificado).
8. **`window.open` directo para PDF** — sin control de errores/descarga progresiva.
9. **`iniciar.ps1`** apunta a otra ruta (`C:\Users\maximo.gutierrez\Desktop\MGT\...`) — desfasado.
10. **Sin backup automatizado de la BD** ni documentación de restauración.
11. **`data/` (Excel fuente)** no está normalizado ni versionado en cuanto a línea de importación (se reimporta manualmente).
12. **Sin logging persistente de errores** (solo consola).
13. **Sin paginación robusta en SPA** (usa `page_size=1000` en varios endpoints).
14. **PDF/Excel** dependen de fuentes Helvetica (Latin-1): tildes `N°`, `Ó` requieren tratamiento (ya hay normalización parcial).

---

## 8. Plan de upgrade total — Propuesta a fondo

### Fase 0 — Fundamentos y saneamiento (semana 1)
Objetivo: base estable y reproducible antes de tocar funcionalidad.

- [ ] Crear `.env` con `DJANGO_SECRET_KEY` real, `CORS_ALLOWED_ORIGINS`, `ALLOWED_HOSTS`, `CELERY_BROKER_URL`.
- [ ] Corregir `iniciar.ps1` (rutas actuales) + añadir `iniciar_prod.ps1` (collectstatic + gunicorn).
- [ ] Migrar la BD a **PostgreSQL** en dev (o docker-compose `postgres+redis`) para igualar prod.
- [ ] Backup inicial de `db.sqlite3` (con firma SHA-256) y script `backup_db.ps1`.
- [ ] Integrar `pytest` + `django-testing`: crear tests mínimos de cada servicio (afectar, devolver, kit, reportes).
- [ ] Configurar logging a archivo (`logs/sigarm.log`) + rotación.
- [ ] Commit de sweeping (`.gitignore` limpio para `.env`, `logs/`, `data/`, `staticfiles/`).

### Fase 1 — Autenticación real de efectivos (semana 2)
- [ ] Activar `AUTENTICACION_PERSONAL_HABILITADA = True` con migración de datos (asignar `password` a Personal).
- [ ] Login SPA por **CIP + contraseña** (o huella simulada) usando `/api/autenticacion/login/` y token `SesionActiva`.
- [ ] Proteger las vistas de la SPA con el token; mantener Admin accesible para técnicos.
- [ ] Mover **autorizador/encargado** a config del backend (tabla de config o campos en modelo) — eliminar hardcode del frontend.
- [ ] Enrolamiento de huellas en Admin + test de control de bloqueo (5 intentos fallidos ⇒ 15 min).

### Fase 2 — Endurecer el inventario y las reglas de negocio (semana 3)
- [ ] Normalizar serie-lote: validar marca/modelo contra tipo, unicidad global de serie, gestión de `stock_disponible` transaccional (con `select_for_update`).
- [ ] Mover la **única afectación activa** a nivel de servicio transaccional + auditoría de disputas de concurrencia.
- [ ] Devoluciones parciales/por lote y trámite de "extraviado" con `EventoSeguridad` automático.
- [ ] Workflow **1-hoja** OPEX: estados configurados del PDF (margen, barcode) en settings, no en código.

### Fase 3 — Frontend moderno (semanas 4-6)
- [ ] Migrar a **TypeScript** progresivo (primero stores y api layer).
- [ ] Extraer componentes: `DataTable`, `ModalBase`, `ConfirmDialog`, `Toast`, `SelectBusqueda` (ya existe) como librería interna.
- [ ] Paginación real (server-side) en vez de `page_size=1000`.
- [ ] Caché/estado: react-query-like con Pinia (tiers: static catálogos, inventario, sesiones).
- [ ] Modo offline/local-first para inventario en campo (indexedDB + sync). *(opcional fase avanzada)*
- [ ] Diseño responsive consolidado para móviles/IPhone (ya accesible por LAN).
- [ ] Descarga de PDF con manejo de errores + toast, no `window.open` disperso.
- [ ] Dashboard con gráficas de librería (Chart.js) en vez de SVG manual (opcional).
- [ ] Pruebas E2E (Playwright) de los flujos críticos (login → afectar kit → devolver → generación acta).

### Fase 4 — Alertas, auditoría y automatización (semana 7)
- [ ] Separar `Alerta` a su app `alertas` (migración de datos) — resolver la re-export.
- [ ] Notificaciones push/email reales (celery + SMTP) para alertas CRITICA/URGENTE.
- [ ] Contrato de API versionado (`/api/v1/`) con rutas estables y deprecación gradual.
- [ ] Export auditoría a CSV/Excel desde Admin, retención configurable.

### Fase 5 — Producción y despliegue (semana 8)
- [ ] **Docker Compose** de producción: `web (gunicorn)` + `nginx` + `postgres` + `redis` + `celery worker` + `celery beat`.
- [ ] SSL/TLS (cert bot o proxy), headers de seguridad (HSTS, CSP).
- [ ] `ALLOWED_HOSTS` estricto, CORS por lista, secretos en secrecion/vault.
- [ ] Healthchecks (`/healthz`, `/readyz`), monitorización de errores (Sentry opcional).
- [ ] Migración final de datos SQLite→PostgreSQL con script idempotente y verificación de conteos.

### Backlog / mejoras futuras
- QR/barcode por equipo físico (etiquetas).
- Historial completo de vida de cada equipo (timeline).
- Reportes configurados por rango de fechas y por grupo ALFA/BRAVO.
- Control de 72h (novedad) automatizado con tarea diaria y vista de pendientes.
- API pública de consulta de dotación (solo lectura) para aplicaciones externas.

---

## 9. Orden de ejecución sugerido

```
Fase 0 (saneamiento)   ──►  Fase 1 (auth real)   ──►  Fase 2 (reglas negocio)
        │                          │                            │
        ▼                          ▼                            ▼
        └─────── Fase 3 (frontend) ─────────────────────────────┼──► Fase 4 (alertas/audit) ──► Fase 5 (producción)
```

**Recomendación:** Fase 0 primero (7 días). Sin una base con tests y BD productiva, cada mejora posterior es frágil.

---

## 10. Preguntas abiertas para decidir el alcance

1. ¿La autenticación biométrica (huella simulada) es requisito funcional para producción, o basta CIP+contraseña?
2. ¿El despliegue será on-premise en la red de la unidad (LAN) o en un VPS/cloud?
3. ¿Cuántos usuarios concurrentes se esperan (para dimensionar gunicorn/nginx/BD)?
4. ¿Se requiere acceso desde internet (VPN/HTTPS) o solo red interna/localhot host?
5. ¿Los 1,961 equipos son el total real del almacén, o habrá carga masiva con más lotes?
6. ¿Priorizas primero la experiencia móvil (iPhone) o la versión desktop?