# SIGARM · Guía de paso a producción

Esta guía lleva el sistema desde tu PC (Windows + SQLite) hasta un servidor
público con HTTPS, PostgreSQL y respaldo de datos. Incluye la creación de
usuarios **armeros/encargados** con su nivel de acceso.

> **Estado actual (5/11/2026):** el código con roles ADMIN/ARMERO ya está
> subido al repositorio privado de GitHub (`main`). Las cuentas de Balboa y
> Leiva ya existen como ARMERO. Lo que falta es crear la base PostgreSQL y
> desplegar el backend (secciones 3 y 4), que requieren tus cuentas de
> Supabase/Neon y Render/Railway.

---

## 0. Decisión de arquitectura (leer primero)

### Lo que NO se puede hacer tal cual

| Idea | Realidad |
|---|---|
| **Django en Vercel** | Vercel es *serverless*: no mantiene procesos, no tiene disco persistente y las funciones tienen límite de tiempo. SIGARM usa **SQLite**, **Celery** y genera **PDF** (ReportLab). No encaja en Vercel. |
| **Firebase como base de datos** | Firebase (Firestore) es **NoSQL**. El ORM de Django habla SQL relacional. No existe un backend de Firebase para Django. Migrar a Firestore obligaría a reescribir todos los modelos, servicios y consultas. |
| **SQLite en la nube** | SQLite es un archivo local; en un host efímero se borra en cada despliegue y no soporta varios procesos. |

### Lo que sí funciona (y recomendamos)

```
┌──────────────────────────┐        ┌──────────────────────────────┐
│  Backend Django + Vue    │───────▶│  PostgreSQL gestionado       │
│  Render / Railway        │        │  Supabase / Neon / Railway   │
│  (Docker, gunicorn)      │        └──────────────────────────────┘
└──────────────────────────┘
        ▲
        │ (opcional) rewrites /api
┌──────────────────────────┐
│  Frontend en Vercel      │
└──────────────────────────┘
```

- **Backend + frontend juntos** en Render o Railway (recomendado): Django sirve
  la SPA compilada y la API en el mismo dominio. Es la arquitectura actual y
  evita problemas de cookies/CSRF.
- **Base de datos**: PostgreSQL. Si buscabas algo “tipo Firebase”, **Supabase**
  es la opción más parecida: Postgres + panel web + backups.
- **Vercel** puede alojar el frontend, pero el backend igual debe vivir en
  Render/Railway. En esa guía usamos *rewrites* para que el navegador vea todo
  como un solo dominio.

> **Resumen:** Vercel solo para la parte visual; Django y la base de datos van
> en otro host. Firebase no se usa.

---

## 1. Respaldo de los datos actuales (SQLite)

Antes de tocar nada, guarda una copia de la base real:

```powershell
cd D:\PROYECTOS\GRECCOCLAUDE
Copy-Item db.sqlite3 "db.sqlite3.backup-$(Get-Date -Format yyyyMMdd-HHmm).bak"
```

Exporta toda la información a JSON (lo que luego se carga en PostgreSQL):

```powershell
.\venv\Scripts\python.exe manage.py dumpdata --indent 2 ^
  --exclude contenttypes --exclude auth.permission ^
  --exclude admin.logentry --exclude sessions.session ^
  --exclude django_celery_results --exclude django_celery_beat ^
  -o respaldo_sigarm.json
```

- Incluye personal, armamento, afectaciones, actas, novedades, operaciones,
  auditoría y los usuarios de Django (con sus contraseñas ya hasheadas).
- **No** incluye la contraseña en texto plano de nadie: son hashes.
- Guarda `respaldo_sigarm.json` fuera del repositorio (contiene datos reales).

> ✅ **Ya generado:** el archivo `respaldo_sigarm.json` (~2.6 MB) existe en la
> raíz del proyecto y está excluido de Git. Es el que se subirá al servidor.

---

## 2. Limpiar el repositorio y subirlo a GitHub

> ✅ **Ya hecho:** se dejaron de versionar `db.sqlite3`, `__pycache__`, `data/`
> (Excel con datos personales) y los respaldos; el commit con roles y despliegue
> ya está en `origin/main` del repositorio privado. Los pasos siguientes se
> conservan como referencia.

El repositorio ya existe (`origin` → `https://github.com/rnhpw2z2jc-crypto/greccoclaude.git`),
pero hoy **está versionando `db.sqlite3`, `__pycache__` y otros archivos que no
deben publicarse**. La base contiene datos personales: **no debe estar en GitHub**.

### 2.1 Dejar de versionar archivos sensibles

Desde la raíz del proyecto:

```powershell
# Quita del índice (NO borra los archivos locales)
git ls-files | Select-String -Pattern '(^|/)__pycache__/|^db\.sqlite3$' | ForEach-Object {
  git rm --cached --quiet -- $_.Line
}
git add .gitignore
git status
```

> ⚠️ `db.sqlite3` ya aparece en un commit antiguo. Si ese commit fue subido a
> GitHub, los datos ya están expuestos. Haz el repositorio **privado** de
> inmediato y, si quieres borrar el historial, usa `git filter-repo` o BFG y
> fuerza el push. Si el repo es nuevo y nadie lo clonó, es más simple crear un
> repositorio nuevo y subir solo el estado actual.

### 2.2 Primer commit de la versión limpia

```powershell
git add .
git commit -m "Fase produccion: roles de usuario, configuracion y despliegue"
git push origin main
```

Si el remoto no existe o quieres uno nuevo:

```powershell
git remote set-url origin https://github.com/TU-USUARIO/TU-REPO.git
git push -u origin main
```

---

## 3. Crear la base de datos PostgreSQL (Supabase / Neon)

### Opción Supabase (recomendada si querías “tipo Firebase”)

1. Crea cuenta en <https://supabase.com> y un proyecto nuevo (región más cercana).
2. Ve a **Project Settings → Database → Connection string → URI**.
3. Elige **Session pooler** (puerto `5432`) o **Direct connection**. Evita el
   *transaction pooler* (puerto `6543`) para las migraciones: Django ejecuta
   varias sentencias por transacción y ese modo puede fallar.
4. Agrega `?sslmode=require` al final si no viene incluido.
5. Guarda la contraseña de la base en un lugar seguro.

Quedará así:

```
postgres://postgres.PROYECTO:CLAVE@aws-0-us-east-1.pooler.supabase.com:5432/postgres?sslmode=require
```

### Opción Neon

1. <https://neon.tech> → proyecto nuevo.
2. Copia la cadena `postgres://...@ep-xxxx-pooler.region.aws.neon.tech/neondb?sslmode=require`.

> Railway también incluye PostgreSQL; sirve igual.

---

## 4. Desplegar el backend (Render con Docker)

El repositorio ya incluye:

- `Dockerfile` (compila el frontend Vue y lo deja en Django).
- `config/settings/production.py` (HTTPS, PostgreSQL, WhiteNoise).
- `.env.example` (todas las variables necesarias).

### 4.1 Crear el servicio

1. <https://render.com> → **New → Web Service**.
2. Conecta el repositorio de GitHub.
3. Runtime: **Docker**. Plan gratuito o de pago.
4. Nombre: `sigarm` (la URL será `https://sigarm.onrender.com`).

### 4.2 Variables de entorno (Environment)

Copia y ajusta desde `.env.example`:

| Variable | Valor |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
| `DJANGO_SECRET_KEY` | clave larga y aleatoria |
| `DJANGO_ALLOWED_HOSTS` | `sigarm.onrender.com` |
| `DATABASE_URL` | cadena de Supabase/Neon |
| `CSRF_TRUSTED_ORIGINS` | `https://sigarm.onrender.com` (+ dominio de Vercel si aplica) |
| `SECURE_SSL_REDIRECT` | `True` |
| `CELERY_TASK_ALWAYS_EAGER` | `True` |

Genera la `SECRET_KEY` con:

```powershell
.\venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

### 4.3 Despliegue

Render construye la imagen y al arrancar ejecuta automáticamente:

```bash
python manage.py migrate --noinput
gunicorn config.wsgi:application ...
```

Espera el estado **Live** y abre `https://sigarm.onrender.com/admin/`.
Inicia sesión con el usuario administrador (`31444673` y su clave actual).

### 4.4 Cargar los datos reales

El archivo `respaldo_sigarm.json` **no va dentro de la imagen** (contiene datos
personales). Se carga una sola vez desde tu PC, apuntando a la base en la nube.

En PowerShell, en la raíz del proyecto:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.production"
$env:DJANGO_SECRET_KEY = "temporal-solo-para-estos-comandos"
$env:DJANGO_ALLOWED_HOSTS = "localhost"
$env:DATABASE_URL = "postgres://...cadena-de-supabase-o-neon..."

# 1) Crear el esquema en PostgreSQL
.\venv\Scripts\python.exe manage.py migrate --noinput

# 2) Importar los datos reales
.\venv\Scripts\python.exe manage.py loaddata respaldo_sigarm.json

# 3) Reajustar las secuencias de IDs
.\venv\Scripts\python.exe manage.py shell -c "from django.core.management import call_command; from django.db import connection; s=call_command('sqlsequencereset','personal','armamento','afectaciones','operaciones','alertas','auditoria','autenticacion'); connection.cursor().execute(s)"

# 4) Verificar
.\venv\Scripts\python.exe manage.py shell -c "from apps.personal.models import Personal; from apps.armamento.models import Equipamiento; print(Personal.objects.count(), Equipamiento.objects.count())"

# 5) Limpiar las variables de esta sesion
Remove-Item Env:DJANGO_SETTINGS_MODULE,Env:DJANGO_SECRET_KEY,Env:DJANGO_ALLOWED_HOSTS,Env:DATABASE_URL
```

> Alternativa: si tu plan de Render incluye **Shell**, sube el archivo y ejecuta
> los mismos comandos `manage.py` allí.

---

## 5. Publicar el frontend en Vercel (opcional)

> Solo si quieres el frontend separado. Si usas Render sirviendo la SPA, este
> paso **no es necesario**.

1. <https://vercel.com> → **Add New → Project** → importa el repositorio.
2. **Root Directory**: `frontend`.
3. Framework: **Vite**. Build: `npm run build`. Output: `dist`.
4. Variable de entorno: `VITE_BUILD_BASE=/` (assets desde la raíz de Vercel).
5. Edita `frontend/vercel.json` y reemplaza `TU-BACKEND.onrender.com` por tu
   backend real. Los *rewrites* hacen que el navegador llame `/api` contra
   Vercel y Vercel lo reenvíe a Render: así las cookies de sesión y CSRF son
   del mismo dominio y no hay que pelear con CORS.
6. En Render agrega a `CSRF_TRUSTED_ORIGINS` el dominio de Vercel, p. ej.
   `https://sigarm.vercel.app,https://sigarm.onrender.com`.
7. Redeploy en Vercel y prueba el login.

Si en lugar de rewrites usas CORS directo (backend y frontend en dominios
distintos sin proxy), además hay que poner `SESSION_COOKIE_SAMESITE=None` y
`CSRF_COOKIE_SAMESITE=None`; es más frágil. Los rewrites son la vía simple.

---

## 6. Usuarios y roles

El sistema tiene **solo dos roles**:

| Rol | Puede leer | Puede crear/editar/eliminar | Gestión de usuarios |
|---|---|---|---|
| **ADMIN** | Sí | Sí | Sí |
| **ARMERO / ENCARGADO** | Sí | Sí (operativo) | No |

No existe rol de solo consulta: todo usuario debe ser ADMIN o ARMERO para poder
usar la API. El backend valida el rol en cada petición (no solo se oculta en el
menú); un usuario sin rol recibe **403**.

### Cuentas ya creadas

| CIP / Usuario | Nombre | Rol | Contraseña inicial |
|---|---|---|---|
| `31444673` | MAXIMO GUTIERREZ TRUJILLO | ADMIN (superusuario) | `45077138` (cambiar) |
| `31478548` | MAO ERATOSTENES BALBOA ALEJANDRO | ARMERO / ENCARGADO | `Balboa2026` (cambiar) |
| `31457730` | Yuri Alex LEIVA CANTO | ARMERO / ENCARGADO | `Leiva2026` (cambiar) |

Los dos encargados ya pueden iniciar sesión y efectuar/recibir armamento y
equipo balístico, procesar devoluciones e internamientos y registrar novedades.

### Crear o editar usuarios (solo ADMIN)

1. Entra a **Usuarios** en el menú lateral (solo visible para administradores).
2. **＋ Nuevo Usuario**.
3. Completa **Usuario** (CIP), **Contraseña** (mínimo 8 caracteres), nombres,
   apellidos, email/teléfono y **Rol** = `Armero / Encargado`.
4. Guarda.

### Contraseñas

- Desde **Usuarios → Clave** un ADMIN puede resetear la clave de cualquier
  usuario sin entrar al admin de Django.
- Cambia las contraseñas iniciales de Balboa y Leiva antes de publicar el
  sistema.
- La cuenta `31444673` (superusuario) no se puede eliminar ni desactivar desde
  la plataforma, para no dejar el sistema sin administrador.

---

## 7. Lista de verificación post-despliegue

- [ ] `/admin/` abre con HTTPS y el login funciona.
- [ ] La SPA abre y el menú **Usuarios** aparece solo con ADMIN.
- [ ] Se creó un armero y puede iniciar sesión.
- [ ] El armero puede efectuar un equipo y luego devolverlo.
- [ ] Los PDF de actas y fichas de cargo se generan.
- [ ] Los conteos de personal/equipamiento coinciden con el sistema local.
- [ ] Hay respaldo automático de la base (Supabase/Neon lo incluyen; activa el
      plan que lo permita).
- [ ] `DEBUG=False` y la `SECRET_KEY` no está en el repositorio.

---

## 8. Notas de seguridad importantes

1. **El `db.sqlite3` con datos reales no debe estar en GitHub.** Si ya se subió,
   haz el repo privado y limpia el historial.
2. La clave actual del administrador (`45077138`) es numérica y débil para
   producción. Cámbiala por una clave larga desde **Usuarios → Clave** (o
   `/admin/`), apenas termines las pruebas.
3. Guarda `respaldo_sigarm.json` en un lugar cifrado: contiene datos personales
   (CIP, DNI, nombres) y hashes de contraseña.
4. No compartas el `.env` ni la cadena `DATABASE_URL`.
5. Activa el modo privado del repositorio mientras el sistema tenga datos reales.
