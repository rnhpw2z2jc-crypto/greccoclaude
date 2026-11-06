# SIGARM / GRECCOCLAUDE — Backend (Django 6.0.6 + DRF 3.17)

## Stack

- **Django 6.0.6** + **Django REST Framework 3.17**
- **Celery 5.6** + Redis (con `CELERY_TASK_ALWAYS_EAGER=True` en dev, no requiere Redis local)
- Base de datos: **SQLite** en dev (`db.sqlite3`), PostgreSQL en prod
- Auth: sesión propia Django + **SesionActivaAuthentication** (DRF, token propio)
- Otros: whitenoise (estáticos), django-cors-headers, django-environ, openpyxl (Excel), reportlab (PDF)

## Rutas raíz (`config/urls.py`)

```
/admin/                              → Django Admin (interfaz actual)
/api/personal/                       → app personal
/api/armamento/                      → app armamento
/api/autenticacion/                  → app autenticacion (login biométrico)
/api/afectaciones/                   → app afectaciones
/api/auditoria/                      → app auditoria
/api/alertas/                        → app alertas
/                                    → landing page (inicio.html)
```

## Apps y sus modelos

### `apps/personal` — Efectivos GRECCO

**`Categoria`** (nombre, descripcion) — ej: Oficial, Sub Oficial

**`Grado`** (categoria FK, nombre, orden_jerarquico) — ej: Coronel, SO1

**`Personal`**:
- `cip` — unique, 6-9 dígitos
- `dni` — unique
- `nombres`, `apellidos`
- `categoria` FK, `grado` FK
- `estado` — ACTIVO / INACTIVO / DISPONIBILIDAD
- `huella_digital_id` — hash biométrico (null)
- `tiene_novedad_pendiente` — bool, control 72h
- `fecha_inicio_novedad`
- `grupo_servicio` — ALFA / BRAVO

### `apps/armamento` — Almacén SAM DIROPESP

**`TipoEquipamiento`**:
- `nombre` — unique (Fusil, Mira Holográfica, Casco, Placa, Linterna Táctica)
- `requiere_numero_serie` — bool
- `descripcion`

**`Equipamiento`**:
- `tipo` FK
- `modelo`
- `numero_serie` — unique solo si no es nulo (linternas sin serie, por lote)
- `estado` — DISPONIBLE / ASIGNADO / MANTENIMIENTO / BAJA
- `stock_disponible` — solo ítems sin serie (ej. linternas por lote)
- `lote_codigo`

### `apps/afectaciones` — Vínculo "quién tiene qué"

**`Afectacion`**:
- `personal` FK
- `equipamiento` FK
- `autorizado_por` FK
- `cantidad`
- `estado` — ACTIVA / DEVUELTA / EXTRAVIADA
- `fecha_afectacion`, `fecha_devolucion`
- `estado_devolucion` — BUEN_ESTADO / DANADO / EXTRAVIADO
- `observaciones`

> **Regla BD**: UniqueConstraint — un equipamiento no puede tener 2 afectaciones ACTIVAS simultáneas.

### `apps/auditoria` — Trazabilidad

**`RegistroAuditoria`**:
- `personal` FK (null)
- `metodo` — GET / POST / PUT / PATCH / DELETE
- `ruta`, `codigo_respuesta`, `ip_origen`, `user_agent`, `duracion_ms`
- `es_operacion_critica` — bool
- `fecha`
- Capturado por `AuditoriaMiddleware` (no editable)

**`EventoSeguridad`**:
- `tipo` — BLOQUEO_CUENTA / ACCESO_NO_AUTORIZADO / EQUIPAMIENTO_EXTRAVIADO / AFECTACION_VENCIDA
- `severidad` — BAJA / MEDIA / ALTA / CRITICA
- `personal` FK, `descripcion`, `atendido`, `fecha_creacion`

**`Alerta`**:
- `tipo` — STOCK_BAJO / AFECTACION_VENCIDA / MANTENIMIENTO_PENDIENTE / CUENTA_BLOQUEADA
- `nivel` — INFORMATIVO / ADVERTENCIA / URGENTE
- `mensaje`, `equipamiento` FK, `personal` FK
- `resuelta`, `fecha_creacion`

### `apps/autenticacion` — Biometría (simulada, hash 1:1)

**`IntentoAutenticacion`**:
- `personal` FK, `cip_ingresado`
- `resultado` — EXITOSO / FALLIDO_HUELLA / FALLIDO_NO_APTO / FALLIDO_BLOQUEADO / FALLIDO_CIP_INEXISTENTE / FALLIDO_SIN_HUELLA_ENROLADA
- `ip_origen`, `dispositivo`, `fecha`

**`ControlAccesoSeguridad`**:
- OneToOne con Personal
- `intentos_fallidos_consecutivos`, `bloqueado_hasta`

**`SesionActiva`**:
- `personal` FK, `token` (unique), `fecha_creacion`, `fecha_expiracion`, `activa`, `ip_origen`

## Endpoints API

Todos requieren `IsAuthenticated` salvo login.

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/autenticacion/login/` | Autenticación biométrica (AllowAny, throttle 10/min). Body: `cip`, `huella_capturada`, `dispositivo?` |
| POST | `/api/autenticacion/logout/` | Cierra sesión. Body: `token` |
| POST | `/api/autenticacion/enrolar-huella/` | Enrola huella. Body: `personal_id`, `huella_hash` |
| CRUD | `/api/personal/categorias/` | Catálogo |
| CRUD | `/api/personal/grados/` | Catálogo |
| GET | `/api/personal/personal/` | Lista personal (filtros: estado, categoria, grado; search: cip/dni/nombres/apellidos) |
| POST | `/api/personal/personal/registrar/` | Registro con validaciones de negocio |
| GET | `/api/personal/personal/activos/` | Solo personal ACTIVO |
| CRUD | `/api/armamento/tipos/` | Catálogo tipos |
| CRUD | `/api/armamento/equipamiento/` | Equipamiento (filtro por estado) |
| CRUD | `/api/afectaciones/afectaciones/` | Afectaciones |
| CRUD | `/api/auditoria/registros/` | Registros de auditoría |
| CRUD | `/api/auditoria/eventos/` | Eventos de seguridad |
| CRUD | `/api/alertas/alertas/` | Alertas |

**Auth para la API**: header `Authorization: Token <token-de-sesionactiva>` (clase `SesionActivaAuthentication`). Sin sesión Django el endpoint da 401/403.

## Dashboard Admin (interfaz actual)

- Se usa Django Admin con template override en `templates/admin/` (`base_site.html`, `index.html`, `login.html`) — estilo glassmorphism dark.
- El conteo de KPIs se inyecta desde `apps/afectaciones/admin.py` → función `dashboard_index`.
- Variables de contexto disponibles:
  - `kpi_total_equipo`, `kpi_disponibles`, `kpi_en_mantenimiento`
  - `kpi_asignados`, `kpi_total_afectaciones`, `kpi_alertas_pendientes`
  - `kpi_personal_activo`, `kpi_personal_total`
  - `kpi_alertas_no_resueltas`, `kpi_eventos_no_atendidos`, `kpi_auditoria_hoy`
  - `kpi_intentos_fallidos`, `kpi_sesiones_activas`

> **Advertencia**: el flujo completo (login admin, sesiones, permisos) está amarrado al Admin de Django. Un frontend nuevo en React/Vue debería consumir la API REST con tokens de `SesionActiva` y no duplicar el login de Django admin.

## Tareas Celery (`apps/alertas/tasks.py`)

| Tarea | Frecuencia |
|-------|------------|
| `verificar_afectaciones_vencidas` | cada 6h |
| `verificar_stock_bajo` | cada 12h |
| `verificar_mantenimiento_prolongado` | cada 24h |
| `verificar_cuentas_bloqueadas` | cada 15min |

## Configuración clave

- `config/settings/base.py` — DATABASES, DRF, CORS, Celery, LOGGING
- `config/settings/development.py` — DEBUG=True, CORS total, Celery síncrono
- `config/exceptions.py` — handler de excepciones DRF
- Requiere `.env` con `DJANGO_SECRET_KEY`, `CORS_ALLOWED_ORIGINS`, `CELERY_BROKER_URL`

## Cómo correr el servidor

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.development"
& ".\venv\Scripts\python.exe" manage.py runserver 8000
```
