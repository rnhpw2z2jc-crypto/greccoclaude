<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Registro de material</div>
        <h2 class="t-head">Equipamiento / Armamento</h2>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <button
          v-if="isAdmin"
          class="font-display uppercase tracking-widest text-sm font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-4 py-2.5 transition"
          @click="goMovimientos"
        >
          ⇅ Altas / Bajas
        </button>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
          @click="goNuevo"
        >
          ＋ Nuevo Equipamiento
        </button>
      </div>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por serie, modelo, marca, tipo, lote…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <select
        v-model="filtroEstado"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 transition"
      >
        <option value="">Todos los estados</option>
        <option value="DISPONIBLE">DISPONIBLE</option>
        <option value="ASIGNADO">ASIGNADO</option>
        <option value="MANTENIMIENTO">MANTENIMIENTO</option>
        <option value="INTERNADO">INTERNADO</option>
        <option value="BAJA">BAJA</option>
      </select>
      <div class="text-xs font-mono text-slate-500 px-2">
        {{ cargando ? 'buscando…' : `${totalRegistros} registros` }}
      </div>
      <button
        class="ml-auto font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
        @click="cargar"
      >
        ⟳ Refrescar
      </button>
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-x-auto">
      <table class="w-full text-left">
        <thead>
          <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
            <th class="py-3 px-5">Tipo</th>
            <th class="py-3 px-5">Modelo</th>
            <th class="py-3 px-5">Marca</th>
            <th class="py-3 px-5">N° Serie</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="e in equipos" :key="e.id" class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0">
            <td class="py-3 px-5 text-xs font-semibold uppercase tracking-wider text-sigarm-400">{{ tipoNombre(e) }}</td>
            <td class="py-3 px-5 text-sm font-medium text-slate-100">{{ e.modelo }}</td>
            <td class="py-3 px-5 text-sm text-slate-400">{{ e.marca || '—' }}</td>
            <td class="py-3 px-5 text-sm font-mono text-slate-300">{{ e.numero_serie || e.lote_codigo || '—' }}</td>
            <td class="py-3 px-5">
              <badge-estado :estado="e.estado" />
            </td>
            <td class="py-3 px-5 text-right whitespace-nowrap">
              <button
                v-if="!['BAJA', 'ASIGNADO', 'INTERNADO'].includes(e.estado)"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-rose-600/20 border border-rose-500/40 text-rose-400 hover:bg-rose-600 hover:text-white rounded px-3 py-1.5 transition mr-1.5"
                @click="goBaja(e)"
              >
                Baja
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sky-600/20 border border-sky-500/40 text-sky-400 hover:bg-sky-600 hover:text-white rounded px-3 py-1.5 transition"
                @click="goEditar(e)"
              >
                Editar
              </button>
            </td>
          </tr>
          <tr v-if="cargando">
            <td colspan="6" class="py-10 text-center text-slate-500 font-mono text-sm">BUSCANDO…</td>
          </tr>
          <tr v-else-if="error">
            <td colspan="6" class="py-10 text-center text-rose-400 font-mono text-sm">{{ error }}</td>
          </tr>
          <tr v-else-if="!equipos.length">
            <td colspan="6" class="py-10 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Paginación: la búsqueda recorre TODO el inventario, no solo la 1ª página -->
    <div class="flex flex-wrap items-center justify-between gap-3 text-xs font-mono text-slate-500">
      <span v-if="totalRegistros">
        Mostrando {{ desde }}–{{ hasta }} de {{ totalRegistros }}
      </span>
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

const equipos = ref([])
const busqueda = ref('')
const filtroEstado = ref('')
const pagina = ref(1)
const totalPaginas = ref(1)
const totalRegistros = ref(0)
const cargando = ref(false)
const error = ref('')

const PAGE_SIZE = 50
let temporizador = null

const desde = computed(() => (totalRegistros.value ? (pagina.value - 1) * PAGE_SIZE + 1 : 0))
const hasta = computed(() => Math.min(pagina.value * PAGE_SIZE, totalRegistros.value))

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    const { data } = await http.get('/armamento/equipamiento/', {
      params: {
        page: pagina.value,
        page_size: PAGE_SIZE,
        search: busqueda.value.trim() || undefined,
        estado: filtroEstado.value || undefined,
      },
    })
    equipos.value = data.results || data
    totalRegistros.value = data.count ?? equipos.value.length
    totalPaginas.value = Math.max(1, Math.ceil(totalRegistros.value / PAGE_SIZE))
  } catch (e) {
    error.value = e?.response?.data?.detail || 'No se pudo cargar el inventario.'
    equipos.value = []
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

onMounted(cargar)
onBeforeUnmount(() => clearTimeout(temporizador))

function tipoNombre(e) {
  return e.tipo_nombre || (e.tipo && e.tipo.nombre) || e.tipo || '—'
}

function goNuevo() {
  router.push('/equipamiento/nuevo')
}

function goEditar(e) {
  router.push(`/equipamiento/${e.id}/editar`)
}

function goMovimientos() {
  router.push('/equipamiento/movimientos')
}

function goBaja(e) {
  router.push({
    path: '/equipamiento/movimientos/nuevo',
    query: { tipo: 'BAJA', equipamiento: e.id },
  })
}
</script>
