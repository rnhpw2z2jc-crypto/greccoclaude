<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <div class="t-kicker mb-1">Control de accesos</div>
        <h2 class="t-head">Usuarios y Roles</h2>
      </div>
      <button
        class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
        @click="abrirNuevo"
      >
        ＋ Nuevo Usuario
      </button>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por usuario, nombres o email…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <select
        v-model="filtroRol"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 transition"
      >
        <option value="">Todos los roles</option>
        <option v-for="r in roles" :key="r.value" :value="r.value">{{ r.label }}</option>
      </select>
      <div class="text-xs font-mono text-slate-500 px-2">{{ filtrados.length }} usuarios</div>
    </div>

    <div v-if="error && !modal && !modalClave" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">
      {{ error }}
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-x-auto">
      <table class="w-full text-left">
        <thead>
          <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
            <th class="py-3 px-5">Usuario</th>
            <th class="py-3 px-5">Rol</th>
            <th class="py-3 px-5">Teléfono</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5">Último acceso</th>
            <th class="py-3 px-5 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="u in filtrados" :key="u.id" class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0">
            <td class="py-3 px-5">
              <div class="text-sm font-medium text-slate-100">{{ u.nombre }}</div>
              <div class="text-[11px] font-mono text-slate-500">{{ u.username }}</div>
            </td>
            <td class="py-3 px-5">
              <span :class="claseRol(u.rol)" class="inline-block text-[10px] font-bold uppercase tracking-widest rounded px-2.5 py-1">
                {{ rolLabel(u.rol) }}
              </span>
            </td>
            <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ u.telefono || '—' }}</td>
            <td class="py-3 px-5">
              <span
                class="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-widest"
                :class="u.is_active ? 'text-emerald-400' : 'text-rose-400'"
              >
                <span class="w-1.5 h-1.5 rounded-full" :class="u.is_active ? 'bg-emerald-400' : 'bg-rose-400'"></span>
                {{ u.is_active ? 'Activo' : 'Inactivo' }}
              </span>
            </td>
            <td class="py-3 px-5 text-xs font-mono text-slate-500">{{ fecha(u.last_login) }}</td>
            <td class="py-3 px-5 text-right whitespace-nowrap">
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sky-600/20 border border-sky-500/40 text-sky-400 hover:bg-sky-600 hover:text-white rounded px-3 py-1.5 mr-2 transition"
                @click="abrirEditar(u)"
              >
                Editar
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-amber-500/20 border border-amber-500/40 text-amber-300 hover:bg-amber-500 hover:text-tact-950 rounded px-3 py-1.5 mr-2 transition"
                @click="abrirClave(u)"
              >
                Clave
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold rounded px-3 py-1.5 mr-2 transition"
                :class="u.is_active
                  ? 'bg-rose-500/20 border border-rose-500/40 text-rose-300 hover:bg-rose-600 hover:text-white'
                  : 'bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-600 hover:text-white'"
                :disabled="u.is_superuser"
                :title="u.is_superuser ? 'El superusuario no se puede desactivar' : ''"
                @click="alternarActivo(u)"
              >
                {{ u.is_active ? 'Desactivar' : 'Activar' }}
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-tact-800 border border-tact-600 text-slate-400 hover:bg-rose-600 hover:border-rose-500 hover:text-white rounded px-3 py-1.5 transition disabled:opacity-30 disabled:cursor-not-allowed"
                :disabled="u.is_superuser"
                @click="eliminar(u)"
              >
                Eliminar
              </button>
            </td>
          </tr>
          <tr v-if="!filtrados.length">
            <td colspan="6" class="py-10 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="text-[11px] text-slate-500 font-mono leading-relaxed">
      <strong class="text-slate-400">ADMIN:</strong> acceso total y gestión de usuarios ·
      <strong class="text-slate-400">ARMERO / ENCARGADO:</strong> efectúa y recibe armamento y equipo balístico.
    </div>

    <!-- Modal Crear / Editar -->
    <div v-if="modal" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-lg shadow-glow">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-sigarm-500 to-transparent"></div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">
            {{ editando ? 'Editar Usuario' : 'Nuevo Usuario' }}
          </h3>
          <button class="text-slate-500 hover:text-white" @click="cerrarModal">✕</button>
        </div>
        <div class="p-6">
          <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3 mb-4">
            {{ error }}
          </div>
          <div class="grid grid-cols-2 gap-4">
            <div class="col-span-2" v-if="!editando">
              <label class="campo">Usuario</label>
              <input v-model="form.username" class="input-mono" placeholder="CIP o usuario técnico" autocomplete="off" />
            </div>
            <div class="col-span-2" v-if="!editando">
              <label class="campo">Contraseña</label>
              <input v-model="form.password" type="password" class="input-mono" placeholder="Mínimo 8 caracteres" autocomplete="new-password" />
            </div>
            <div>
              <label class="campo">Nombres</label>
              <input v-model="form.first_name" class="input-base" />
            </div>
            <div>
              <label class="campo">Apellidos</label>
              <input v-model="form.last_name" class="input-base" />
            </div>
            <div class="col-span-2">
              <label class="campo">Email</label>
              <input v-model="form.email" type="email" class="input-base" />
            </div>
            <div>
              <label class="campo">Rol / Nivel de acceso</label>
              <select v-model="form.rol" class="input-base">
                <option v-for="r in roles" :key="r.value" :value="r.value">{{ r.label }}</option>
              </select>
            </div>
            <div>
              <label class="campo">Teléfono</label>
              <input v-model="form.telefono" class="input-base" />
            </div>
            <div class="col-span-2 flex items-center gap-2 pt-1">
              <input id="chkActivo" v-model="form.is_active" type="checkbox" class="accent-emerald-500" />
              <label for="chkActivo" class="text-sm text-slate-300">Cuenta activa</label>
            </div>
          </div>
          <div class="mt-6 flex justify-end gap-3">
            <button class="btn-ghost" @click="cerrarModal">Cancelar</button>
            <button class="btn-primary" :disabled="guardando" @click="guardar">
              {{ guardando ? 'Guardando…' : (editando ? 'Guardar cambios' : 'Crear usuario') }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Modal Cambiar clave -->
    <div v-if="modalClave" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-sm shadow-glow">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-sigarm-500 to-transparent"></div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">Cambiar Clave</h3>
          <button class="text-slate-500 hover:text-white" @click="modalClave = null">✕</button>
        </div>
        <div class="p-6">
          <p class="text-sm text-slate-400 mb-4">
            Usuario <span class="font-mono text-slate-200">{{ modalClave.username }}</span>
          </p>
          <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3 mb-4">
            {{ error }}
          </div>
          <label class="campo">Nueva contraseña</label>
          <input v-model="nuevaClave" type="password" class="input-mono" placeholder="Mínimo 8 caracteres" autocomplete="new-password" />
          <div class="mt-6 flex justify-end gap-3">
            <button class="btn-ghost" @click="modalClave = null">Cancelar</button>
            <button class="btn-primary" :disabled="guardando" @click="guardarClave">
              {{ guardando ? 'Guardando…' : 'Actualizar clave' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()

const usuarios = ref([])
const cargando = ref(false)
const error = ref('')
const busqueda = ref('')
const filtroRol = ref('')

const roles = [
  { value: 'ADMIN', label: 'Administrador' },
  { value: 'ARMERO', label: 'Armero / Encargado' },
]

const modal = ref(false)
const editando = ref(null)
const guardando = ref(false)
const modalClave = ref(null)
const nuevaClave = ref('')

const form = ref(nuevoFormulario())

function nuevoFormulario() {
  return {
    username: '',
    password: '',
    first_name: '',
    last_name: '',
    email: '',
    rol: 'ARMERO',
    telefono: '',
    is_active: true,
  }
}

const filtrados = computed(() => {
  const q = busqueda.value.trim().toLowerCase()
  return usuarios.value.filter((u) => {
    if (filtroRol.value && u.rol !== filtroRol.value) return false
    if (!q) return true
    return [u.username, u.nombre, u.first_name, u.last_name, u.email]
      .filter(Boolean)
      .some((v) => String(v).toLowerCase().includes(q))
  })
})

function rolLabel(valor) {
  return roles.find((r) => r.value === valor)?.label || valor
}

function claseRol(valor) {
  if (valor === 'ADMIN') return 'bg-fuchsia-500/15 border border-fuchsia-500/40 text-fuchsia-300'
  return 'bg-sigarm-500/15 border border-sigarm-500/40 text-sigarm-400'
}

function fecha(valor) {
  if (!valor) return '—'
  return new Date(valor).toLocaleString('es-PE', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

function mensajeError(e, porDefecto = 'No se pudo completar la operación.') {
  const data = e?.response?.data
  if (!data) return porDefecto
  if (Array.isArray(data.error)) return data.error.join(' ')
  if (data.error) return data.error
  if (typeof data === 'string') return data
  const primero = Object.values(data)[0]
  if (Array.isArray(primero)) return primero.join(' ')
  if (primero) return String(primero)
  return porDefecto
}

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    const { data } = await http.get('/usuarios/')
    usuarios.value = Array.isArray(data) ? data : (data.results || [])
  } catch (e) {
    error.value = mensajeError(e, 'No se pudieron cargar los usuarios.')
  } finally {
    cargando.value = false
  }
}

function abrirNuevo() {
  editando.value = null
  form.value = nuevoFormulario()
  error.value = ''
  modal.value = true
}

function abrirEditar(u) {
  editando.value = u
  form.value = {
    username: u.username,
    password: '',
    first_name: u.first_name || '',
    last_name: u.last_name || '',
    email: u.email || '',
    rol: u.rol,
    telefono: u.telefono || '',
    is_active: u.is_active,
  }
  error.value = ''
  modal.value = true
}

function cerrarModal() {
  modal.value = false
  editando.value = null
  error.value = ''
}

async function guardar() {
  error.value = ''
  const f = form.value
  if (!editando.value) {
    if (!f.username.trim()) { error.value = 'El usuario es obligatorio.'; return }
    if (!f.password || f.password.length < 8) { error.value = 'La contraseña debe tener al menos 8 caracteres.'; return }
  }
  guardando.value = true
  try {
    if (editando.value) {
      const { data } = await http.patch(`/usuarios/${editando.value.id}/`, {
        first_name: f.first_name,
        last_name: f.last_name,
        email: f.email,
        rol: f.rol,
        telefono: f.telefono,
        is_active: f.is_active,
      })
      const idx = usuarios.value.findIndex((u) => u.id === data.id)
      if (idx >= 0) usuarios.value[idx] = data
      if (data.username === auth.user?.username) await auth.obtenerUsuario()
    } else {
      const { data } = await http.post('/usuarios/', {
        username: f.username.trim(),
        password: f.password,
        first_name: f.first_name,
        last_name: f.last_name,
        email: f.email,
        rol: f.rol,
        telefono: f.telefono,
        is_active: f.is_active,
      })
      usuarios.value.push(data)
    }
    cerrarModal()
  } catch (e) {
    error.value = mensajeError(e)
  } finally {
    guardando.value = false
  }
}

function abrirClave(u) {
  modalClave.value = u
  nuevaClave.value = ''
  error.value = ''
}

async function guardarClave() {
  error.value = ''
  if (!nuevaClave.value || nuevaClave.value.length < 8) {
    error.value = 'La contraseña debe tener al menos 8 caracteres.'
    return
  }
  guardando.value = true
  try {
    await http.post(`/usuarios/${modalClave.value.id}/reset-password/`, {
      password: nuevaClave.value,
    })
    modalClave.value = null
    nuevaClave.value = ''
  } catch (e) {
    error.value = mensajeError(e)
  } finally {
    guardando.value = false
  }
}

async function alternarActivo(u) {
  error.value = ''
  try {
    const { data } = await http.patch(`/usuarios/${u.id}/`, { is_active: !u.is_active })
    const idx = usuarios.value.findIndex((x) => x.id === data.id)
    if (idx >= 0) usuarios.value[idx] = data
  } catch (e) {
    error.value = mensajeError(e)
  }
}

async function eliminar(u) {
  if (!window.confirm(`¿Eliminar al usuario "${u.username}"? Esta acción no se puede deshacer.`)) return
  error.value = ''
  try {
    await http.delete(`/usuarios/${u.id}/`)
    usuarios.value = usuarios.value.filter((x) => x.id !== u.id)
  } catch (e) {
    error.value = mensajeError(e)
  }
}

onMounted(cargar)
</script>

<style scoped>
.campo {
  display: block;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: #94a3b8;
  margin-bottom: 0.375rem;
}
.input-base,
.input-mono {
  width: 100%;
  border-radius: 0.5rem;
  background: #0b1120;
  border: 1px solid #334155;
  padding: 0.5rem 0.75rem;
  font-size: 0.875rem;
  color: #e2e8f0;
  outline: none;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.input-mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
.input-base:focus,
.input-mono:focus {
  border-color: #10b981;
  box-shadow: 0 0 0 1px rgba(16, 185, 129, 0.35);
}
.btn-primary {
  border-radius: 0.5rem;
  background: #059669;
  color: #04211a;
  font-family: inherit;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  font-size: 0.75rem;
  padding: 0.6rem 1.2rem;
  transition: background 0.15s;
}
.btn-primary:hover { background: #10b981; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-ghost {
  border-radius: 0.5rem;
  border: 1px solid #334155;
  background: #1e293b;
  color: #cbd5e1;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  font-size: 0.75rem;
  padding: 0.6rem 1.2rem;
  transition: background 0.15s;
}
.btn-ghost:hover { background: #334155; }
</style>
