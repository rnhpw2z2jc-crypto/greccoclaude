<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Módulo de Operaciones</div>
        <h2 class="t-head">Internamientos de Equipo</h2>
      </div>
      <button
        class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
        @click="goNuevo"
      >
        ＋ Registrar Internamiento
      </button>
    </div>

    <div v-if="errorTopo" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ errorTopo }}</div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <select
        v-model="estadoFiltro"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none transition"
      >
        <option value="">Todos los estados</option>
        <option value="INTERNADO">Internado</option>
        <option value="REINGRESADO">Reingresado</option>
        <option value="BAJA_DEFINITIVA">Baja definitiva</option>
      </select>
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por equipo, tipo, motivo, estado…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <div class="text-xs font-mono text-slate-500 px-2">{{ totalRegistros }} internamiento(s)</div>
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
            <th class="py-3 px-5">Equipamiento</th>
            <th class="py-3 px-5">Tipo</th>
            <th class="py-3 px-5">Motivo</th>
            <th class="py-3 px-5">Faltantes</th>
            <th class="py-3 px-5">Ingreso</th>
            <th class="py-3 px-5">Egreso previsto</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="i in filtradas"
            :key="i.id"
            class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0"
          >
            <td class="py-3 px-5 text-sm text-slate-200">
              <div>{{ i.equipamiento_descripcion }}</div>
            </td>
            <td class="py-3 px-5 text-sm text-slate-400">
              <span class="inline-block border border-tact-600/60 rounded px-1.5 py-0.5 text-[10px] uppercase tracking-widest font-semibold">{{ i.tipo_label }}</span>
            </td>
            <td class="py-3 px-5 text-sm text-slate-300 max-w-[280px] truncate" :title="i.motivo">{{ i.motivo }}</td>
            <td class="py-3 px-5">
              <span
                v-if="!i.total_novedades_pendientes"
                class="text-[10px] uppercase tracking-widest text-slate-600"
              >—</span>
              <button
                v-else
                type="button"
                class="text-left border border-amber-500/50 bg-amber-500/10 text-amber-300 rounded px-2 py-1 text-[10px] font-bold uppercase tracking-widest hover:bg-amber-500/20 transition"
                :title="detalleFaltantes(i)"
                @click="toggleDetalle(i.id)"
              >
                {{ i.total_novedades_pendientes }}
                {{ i.total_novedades_pendientes === 1 ? 'faltante' : 'faltantes' }}
                <span class="ml-1">{{ abierto === i.id ? '▲' : '▼' }}</span>
              </button>
            </td>
            <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ i.fecha_ingreso }}</td>
            <td class="py-3 px-5 text-sm font-mono text-slate-500">{{ i.fecha_egreso_prevista || '—' }}</td>
            <td class="py-3 px-5">
              <span
                class="inline-block text-[10px] font-bold uppercase tracking-widest rounded px-2 py-1"
                :class="badgeClase(i.estado)"
              >
                {{ i.estado_label }}
              </span>
            </td>
            <td class="py-3 px-5 text-right whitespace-nowrap">
              <template v-if="i.estado === 'INTERNADO'">
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-emerald-600/20 border border-emerald-500/40 text-emerald-400 hover:bg-emerald-600 hover:text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                  @click="reingresar(i)"
                >
                  Reingresar
                </button>
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-rose-600/20 border border-rose-500/40 text-rose-400 hover:bg-rose-600 hover:text-white rounded px-3 py-1.5 transition"
                  @click="baja(i)"
                >
                  Baja definitiva
                </button>
              </template>
            </td>
          </tr>

          <!-- Detalle de los faltantes del internamiento -->
          <tr
            v-if="abierto === i.id && i.novedades?.length"
            :key="`det-${i.id}`"
            class="border-b border-tact-800 bg-amber-500/5"
          >
            <td colspan="7" class="px-5 py-4">
              <div class="text-[10px] font-bold uppercase tracking-[0.2em] text-amber-400/80 mb-2">
                Faltantes detectados al internar
              </div>
              <ul class="space-y-1.5">
                <li
                  v-for="n in i.novedades"
                  :key="n.id"
                  class="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm"
                >
                  <span
                    class="border border-tact-600/60 rounded px-1.5 py-0.5 text-[10px] uppercase tracking-widest font-semibold text-slate-300 shrink-0"
                  >{{ n.tipo_label }}</span>
                  <span class="text-slate-200">
                    <span v-if="n.cantidad > 1" class="font-mono text-amber-300">{{ n.cantidad }} × </span>
                    {{ n.descripcion }}
                  </span>
                  <span class="text-[11px] text-slate-500 font-mono">CIP {{ n.personal_cip }}</span>
                  <span
                    class="text-[10px] uppercase tracking-widest"
                    :class="n.estado === 'PENDIENTE' ? 'text-amber-300' : 'text-emerald-400'"
                  >{{ n.estado_label }}</span>
                </li>
              </ul>
            </td>
          </tr>

          <tr v-if="!filtradas.length">
            <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Paginación: la búsqueda recorre TODOS los internamientos -->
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
import http, { cargarTodo } from '../api/http'
import operacionesApi from '../api/operaciones'

const router = useRouter()
const internamientos = ref([])
const personal = ref([])
const cargando = ref(false)
const errorTopo = ref('')
const estadoFiltro = ref('')
const busqueda = ref('')

// Fila desplegada para ver los faltantes de un internamiento.
const abierto = ref(null)
const toggleDetalle = (id) => { abierto.value = abierto.value === id ? null : id }
const detalleFaltantes = (i) =>
  (i.novedades || [])
    .map((n) => `${n.tipo_label}: ${n.descripcion} (CIP ${n.personal_cip})`)
    .join('\n')

const en = (v) => (v || '').toString().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

const filtradas = computed(() => internamientos.value)

const pagina = ref(1)
const totalPaginas = ref(1)
const totalRegistros = ref(0)
const PAGE_SIZE = 50
let temporizador = null

const desde = computed(() => (totalRegistros.value ? (pagina.value - 1) * PAGE_SIZE + 1 : 0))
const hasta = computed(() => Math.min(pagina.value * PAGE_SIZE, totalRegistros.value))

function badgeClase(e) {
  return {
    INTERNADO: 'bg-amber-500/10 text-amber-400 border border-amber-500/30',
    REINGRESADO: 'bg-sky-500/10 text-sky-400 border border-sky-500/30',
    BAJA_DEFINITIVA: 'bg-rose-500/10 text-rose-400 border border-rose-500/30',
  }[e] || 'bg-slate-500/10 text-slate-300'
}

onMounted(cargar)

async function cargar() {
  cargando.value = true
  try {
    // Búsqueda y filtro de estado en el servidor: antes se recorría solo la
    // primera página del endpoint paginado.
    const [i, pe] = await Promise.all([
      operacionesApi.listarInternamientos({
        ordering: '-fecha_ingreso',
        page: pagina.value,
        page_size: PAGE_SIZE,
        search: busqueda.value.trim() || undefined,
        estado: estadoFiltro.value || undefined,
      }),
      cargarTodo('/personal/personal/'),
    ])
    internamientos.value = i.data.results || i.data
    totalRegistros.value = i.data.count ?? internamientos.value.length
    totalPaginas.value = Math.max(1, Math.ceil(totalRegistros.value / PAGE_SIZE))
    personal.value = pe
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['No se pudo cargar los internamientos.']).join(' · ')
    console.error(e)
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

watch(estadoFiltro, () => {
  pagina.value = 1
  cargar()
})

onBeforeUnmount(() => clearTimeout(temporizador))

function goNuevo() {
  router.push('/operaciones/internamientos/nuevo')
}

async function reingresar(i) {
  cargando.value = true
  errorTopo.value = ''
  try {
    const { data } = await operacionesApi.reingresar(i.id, { usuario_id: personal.value[0]?.id || null, observaciones: 'Reingreso del equipo al servicio.' })
    const idx = internamientos.value.findIndex((x) => x.id === data.id)
    if (idx >= 0) internamientos.value[idx] = data
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['Error al reingresar.']).join(' · ')
  } finally {
    cargando.value = false
  }
}

async function baja(i) {
  cargando.value = true
  errorTopo.value = ''
  try {
    const motivo = prompt(`Motivo de la baja definitiva de: ${i.equipamiento_descripcion}`)
    if (!motivo) {
      cargando.value = false
      return
    }
    const { data } = await operacionesApi.bajaDefinitiva(i.id, { usuario_id: personal.value[0]?.id || null, motivo })
    const idx = internamientos.value.findIndex((x) => x.id === data.id)
    if (idx >= 0) internamientos.value[idx] = data
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['Error al dar de baja.']).join(' · ')
  } finally {
    cargando.value = false
  }
}
</script>