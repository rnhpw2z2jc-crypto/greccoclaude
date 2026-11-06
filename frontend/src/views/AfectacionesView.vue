<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Asignación de material</div>
        <h2 class="t-head">Afectaciones</h2>
      </div>
      <button
        class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
        @click="goNueva"
      >
        ＋ Nueva Afectación
      </button>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por CIP, nombre o serie…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <select
        v-model="filtroEstado"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 transition"
      >
        <option value="">Todos los estados</option>
        <option value="ACTIVA">ACTIVA</option>
        <option value="DEVUELTA">DEVUELTA</option>
        <option value="EXTRAVIADA">EXTRAVIADA</option>
      </select>
      <div class="text-xs font-mono text-slate-500 px-2">{{ totalRegistros }} registros</div>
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
            <th class="py-3 px-5">Efectivo</th>
            <th class="py-3 px-5">Equipamiento</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5">Fecha</th>
            <th class="py-3 px-5 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="a in filtrados" :key="a.id" class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0">
            <td class="py-3 px-5">
              <div class="font-medium text-slate-100 text-sm">{{ efectivo(a) }}</div>
              <div class="text-[11px] font-mono text-slate-500">CIP {{ a.personal_cip || '—' }}</div>
            </td>
            <td class="py-3 px-5 text-sm text-slate-300">
              <div>{{ a.equipamiento_descripcion }}</div>
              <div class="text-[11px] font-mono text-slate-500">{{ a.equipamiento_numero_serie || '' }} · Cant: {{ a.cantidad }}</div>
            </td>
            <td class="py-3 px-5">
              <badge-estado :estado="a.estado" />
            </td>
            <td class="py-3 px-5 text-sm text-slate-400 whitespace-nowrap font-mono">{{ fecha(a.fecha_afectacion) }}</td>
            <td class="py-3 px-5 text-right whitespace-nowrap">
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                title="Acta de cargo (PDF)"
                @click="verActa(a)"
              >
                Acta
              </button>
              <button
                v-if="esActiva(a)"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sky-600 hover:bg-sky-500 text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                @click="devolver(a)"
              >
                Devolver
              </button>
              <button
                v-if="esActiva(a)"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-amber-600/20 border border-amber-500/40 text-amber-400 hover:bg-amber-600 hover:text-white rounded px-3 py-1.5 mr-1 transition"
                @click="goEditar(a)"
              >
                Editar
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-rose-600/20 border border-rose-500/40 text-rose-400 hover:bg-rose-600 hover:text-white rounded px-3 py-1.5 transition"
                @click="eliminar(a)"
              >
                Eliminar
              </button>
            </td>
          </tr>
          <tr v-if="!filtrados.length">
            <td colspan="5" class="py-10 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Paginación: la búsqueda recorre TODAS las afectaciones -->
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
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import http from '../api/http'
import BadgeEstado from '../components/BadgeEstado.vue'

const router = useRouter()
const afectaciones = ref([])
const busqueda = ref('')
const filtroEstado = ref('')
const pagina = ref(1)
const totalPaginas = ref(1)
const totalRegistros = ref(0)
const cargando = ref(false)
const PAGE_SIZE = 50
let temporizador = null

const filtrados = computed(() => afectaciones.value)

const desde = computed(() => (totalRegistros.value ? (pagina.value - 1) * PAGE_SIZE + 1 : 0))
const hasta = computed(() => Math.min(pagina.value * PAGE_SIZE, totalRegistros.value))

onMounted(cargar)

async function cargar() {
  cargando.value = true
  try {
    // Búsqueda, filtro de estado y paginación van al servidor; antes se
    // filtraba en el navegador sobre una sola página descargada.
    const { data } = await http.get('/afectaciones/afectaciones/', {
      params: {
        page: pagina.value,
        page_size: PAGE_SIZE,
        ordering: '-fecha_afectacion',
        search: busqueda.value.trim() || undefined,
        estado: filtroEstado.value || undefined,
      },
    })
    afectaciones.value = data.results || data
    totalRegistros.value = data.count ?? afectaciones.value.length
    totalPaginas.value = Math.max(1, Math.ceil(totalRegistros.value / PAGE_SIZE))
  } catch (e) {
    console.error(e)
    afectaciones.value = []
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

onBeforeUnmount(() => clearTimeout(temporizador))

function efectivo(a) {
  if (a.personal_nombres || a.personal_apellidos) return `${a.personal_apellidos}, ${a.personal_nombres}`.replace(', ,', ',').replace(/^,\s/, '')
  return `ID ${a.personal}`
}

function esActiva(a) {
  const e = (a.estado || '').toUpperCase()
  return e === 'ACTIVA' || e === 'ACTIVO'
}

function verActa(a) {
  window.open(`/api/afectaciones/afectaciones/ficha-cargo/${a.personal}/pdf/`, '_blank')
}

function fecha(f) {
  if (!f) return '—'
  const d = new Date(f)
  return d.toLocaleDateString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function goNueva() {
  router.push('/afectaciones/nueva')
}

function goEditar(a) {
  router.push(`/afectaciones/${a.id}/editar`)
}

async function devolver(a) {
  if (!confirm(`¿Devolver ${a.equipamiento_descripcion} de ${efectivo(a)}?`)) return
  try {
    await http.post(`/afectaciones/afectaciones/${a.id}/devolver/`, { estado_devolucion: 'BUEN_ESTADO' })
    await cargar()
  } catch (e) {
    alert(e.response?.data?.error || 'Error al devolver.')
  }
}

async function eliminar(a) {
  if (!confirm(`¿Eliminar la afectación #${a.id}? El equipo volverá a DISPONIBLE.`)) return
  try {
    await http.delete(`/afectaciones/afectaciones/${a.id}/eliminar/`)
    await cargar()
  } catch (e) {
    alert(e.response?.data?.error || 'Error al eliminar.')
  }
}
</script>