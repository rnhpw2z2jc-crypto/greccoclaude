<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Registro de efectivos</div>
        <h2 class="t-head">Personal Policial</h2>
      </div>
      <button
        class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
        @click="registroModal = true"
      >
        ＋ Registrar Efectivo
      </button>
      <button
        v-if="isAdmin"
        class="font-display uppercase tracking-widest text-sm font-bold bg-rose-600/20 border border-rose-500/40 text-rose-300 hover:bg-rose-600 hover:text-white rounded-lg px-5 py-2.5 transition"
        @click="router.push('/personal/bajas')"
      >
        ⇅ Bajas
      </button>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por CIP, DNI, nombres, apellidos…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <select
        v-model="filtroEstado"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 transition"
      >
        <option value="">Todos los estados</option>
        <option value="ACTIVO">ACTIVO</option>
        <option value="INACTIVO">INACTIVO</option>
        <option value="DISPONIBILIDAD">DISPONIBILIDAD</option>
        <option value="RETIRADO">RETIRADO</option>
      </select>
      <div class="text-xs font-mono text-slate-500 px-2">{{ totalRegistros }} efectivos</div>
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-x-auto">
      <table class="w-full text-left">
        <thead>
          <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
            <th class="py-3 px-5">Efectivo</th>
            <th class="py-3 px-5">CIP</th>
            <th class="py-3 px-5">DNI</th>
            <th class="py-3 px-5">Grado</th>
            <th class="py-3 px-5">Categoría</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in filtrados" :key="p.id" class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0">
            <td class="py-3 px-5 text-sm font-medium text-slate-100">{{ p.apellidos }}, {{ p.nombres }}</td>
            <td class="py-3 px-5 text-sm font-mono text-slate-300">{{ p.cip }}</td>
            <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ p.dni }}</td>
            <td class="py-3 px-5 text-sm text-slate-300">{{ p.grado_nombre || '—' }}</td>
            <td class="py-3 px-5 text-sm text-slate-400">{{ p.categoria_nombre || '—' }}</td>
            <td class="py-3 px-5">
              <badge-estado :estado="p.estado" />
            </td>
            <td class="py-3 px-5 text-right whitespace-nowrap">
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded px-3 py-1.5 mr-2 transition"
                title="Ficha de cargo / Acta (PDF)"
                @click="verActa(p)"
              >
                Acta
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-amber-500/20 border border-amber-500/40 text-amber-300 hover:bg-amber-500 hover:text-tact-950 rounded px-3 py-1.5 mr-2 transition"
                title="Equipos afectados al efectivo"
                @click="verAfectaciones(p)"
              >
                Afectaciones
              </button>
              <button
                v-if="isAdmin && p.estado !== 'RETIRADO'"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-rose-600/20 border border-rose-500/40 text-rose-300 hover:bg-rose-600 hover:text-white rounded px-3 py-1.5 mr-2 transition"
                @click="router.push(`/personal/bajas/nueva?personal=${p.id}`)"
              >
                Baja
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sky-600/20 border border-sky-500/40 text-sky-400 hover:bg-sky-600 hover:text-white rounded px-3 py-1.5 transition"
                @click="abrirEditar(p)"
              >
                Editar
              </button>
            </td>
          </tr>
          <tr v-if="!filtrados.length">
            <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Paginación: la búsqueda recorre TODO el padrón, no solo la 1ª página -->
    <div class="flex flex-wrap items-center justify-between gap-3 text-xs font-mono text-slate-500">
      <span v-if="totalRegistros">Mostrando {{ desde }}–{{ hasta }} de {{ totalRegistros }}</span>
      <span v-else></span>
      <div class="flex items-center gap-2">
        <button
          class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
          :disabled="pagina <= 1 || cargando"
          @click="irA(pagina - 1)"
        >
          ‹ Anterior
        </button>
        <span class="px-2 text-slate-400">Página {{ pagina }} / {{ totalPaginas }}</span>
        <button
          class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
          :disabled="pagina >= totalPaginas || cargando"
          @click="irA(pagina + 1)"
        >
          Siguiente ›
        </button>
      </div>
    </div>

    <!-- Modal Editar -->
    <div v-if="editando" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-md shadow-glow">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-sigarm-500 to-transparent"></div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">Editar Efectivo</h3>
          <button class="text-slate-500 hover:text-white" @click="editando = null">✕</button>
        </div>
        <div class="p-6">
          <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3 mb-4">
            {{ error }}
          </div>
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">CIP</label>
              <input v-model="formEdit.cip" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">DNI</label>
              <input v-model="formEdit.dni" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Nombres</label>
              <input v-model="formEdit.nombres" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Apellidos</label>
              <input v-model="formEdit.apellidos" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Categoría</label>
              <select v-model="formEdit.categoria_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
                <option v-for="c in categorias" :key="c.id" :value="c.id">{{ c.nombre }}</option>
              </select>
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Grado</label>
              <select v-model="formEdit.grado_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
                <option v-for="g in grados" :key="g.id" :value="g.id">{{ g.nombre }}</option>
              </select>
            </div>
          </div>
          <button
            class="w-full mt-5 font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg py-2.5 transition"
            :disabled="cargando"
            @click="guardarEdit"
          >
            {{ cargando ? 'Guardando…' : 'Guardar' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Modal Registrar -->
    <div v-if="registroModal" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-md shadow-glow">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-sigarm-500 to-transparent"></div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">Registrar Efectivo</h3>
          <button class="text-slate-500 hover:text-white" @click="registroModal = false">✕</button>
        </div>
        <div class="p-6">
          <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3 mb-4">
            {{ error }}
          </div>
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">CIP</label>
              <input v-model="form.cip" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">DNI</label>
              <input v-model="form.dni" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Nombres</label>
              <input v-model="form.nombres" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Apellidos</label>
              <input v-model="form.apellidos" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Categoría</label>
              <select v-model="form.categoria_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
                <option v-for="c in categorias" :key="c.id" :value="c.id">{{ c.nombre }}</option>
              </select>
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Grado</label>
              <select v-model="form.grado_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
                <option v-for="g in grados" :key="g.id" :value="g.id">{{ g.nombre }}</option>
              </select>
            </div>
          </div>
          <button
            class="w-full mt-5 font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg py-2.5 transition"
            :disabled="cargando"
            @click="guardar"
          >
            {{ cargando ? 'Guardando…' : 'Guardar' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import http from '../api/http'
import BadgeEstado from '../components/BadgeEstado.vue'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.rol === 'ADMIN')

const personal = ref([])
const categorias = ref([])
const grados = ref([])
const busqueda = ref('')
const filtroEstado = ref('')
const registroModal = ref(false)
const editando = ref(null)
const cargando = ref(false)
const error = ref('')

const form = ref({ cip: '', dni: '', nombres: '', apellidos: '', categoria_id: '', grado_id: '' })
const formEdit = ref({ cip: '', dni: '', nombres: '', apellidos: '', categoria_id: '', grado_id: '' })

const pagina = ref(1)
const totalPaginas = ref(1)
const totalRegistros = ref(0)
const PAGE_SIZE = 50

const desde = computed(() => (totalRegistros.value ? (pagina.value - 1) * PAGE_SIZE + 1 : 0))
const hasta = computed(() => Math.min(pagina.value * PAGE_SIZE, totalRegistros.value))

const filtrados = computed(() => personal.value)

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    // Búsqueda y filtro van al servidor: filtrar en el navegador solo
    // alcanzaba a los registros ya descargados.
    const { data } = await http.get('/personal/personal/', {
      params: {
        page: pagina.value,
        page_size: PAGE_SIZE,
        search: busqueda.value.trim() || undefined,
        estado: filtroEstado.value || undefined,
      },
    })
    personal.value = data.results || data
    totalRegistros.value = data.count ?? personal.value.length
    totalPaginas.value = Math.max(1, Math.ceil(totalRegistros.value / PAGE_SIZE))
  } catch (e) {
    console.error(e)
    personal.value = []
    totalRegistros.value = 0
    totalPaginas.value = 1
  } finally {
    cargando.value = false
  }
}

function irA(p) {
  if (cargando.value || p < 1 || p > totalPaginas.value || p === pagina.value) return
  pagina.value = p
  cargar()
}

let temporizador = null

watch(busqueda, () => {
  clearTimeout(temporizador)
  temporizador = setTimeout(() => {
    pagina.value = 1
    cargar()
  }, 350)
})

watch(filtroEstado, () => {
  pagina.value = 1
  cargar()
})

onMounted(async () => {
  try {
    const [ca, gr] = await Promise.all([
      http.get('/personal/categorias/'),
      http.get('/personal/grados/'),
    ])
    categorias.value = ca.data.results || ca.data
    grados.value = gr.data.results || gr.data
  } catch (e) {
    console.error(e)
  }
  await cargar()
})

onBeforeUnmount(() => clearTimeout(temporizador))

async function guardar() {
  cargando.value = true
  error.value = ''
  try {
    await http.post('/personal/personal/registrar/', {
      cip: form.value.cip,
      dni: form.value.dni,
      nombres: form.value.nombres,
      apellidos: form.value.apellidos,
      categoria_id: form.value.categoria_id,
      grado_id: form.value.grado_id,
    })
    registroModal.value = false
    await cargar()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al registrar.'
  } finally {
    cargando.value = false
  }
}

function verActa(p) {
  window.open(`/api/afectaciones/afectaciones/ficha-cargo/${p.id}/pdf/`, '_blank')
}

function verAfectaciones(p) {
  router.push(`/personal/${p.id}/afectaciones`)
}

function abrirEditar(p) {
  error.value = ''
  formEdit.value = {
    cip: p.cip || '',
    dni: p.dni || '',
    nombres: p.nombres || '',
    apellidos: p.apellidos || '',
    categoria_id: p.categoria || '',
    grado_id: p.grado || '',
  }
  editando.value = p
}

async function guardarEdit() {
  cargando.value = true
  error.value = ''
  try {
    await http.patch(`/personal/personal/${editando.value.id}/actualizar/`, formEdit.value)
    editando.value = null
    await cargar()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al actualizar.'
  } finally {
    cargando.value = false
  }
}
</script>