<template>
  <div class="space-y-6">
    <div>
      <div class="t-kicker mb-1">Trazabilidad y registro</div>
      <h2 class="t-head">Auditoría</h2>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar en eventos y registros…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <div class="text-xs font-mono text-slate-500 px-2">{{ totalEventos }} eventos · {{ totalRegistros }} registros</div>
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
      <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white mb-4">▦ Eventos de Seguridad</h3>
      <div class="overflow-x-auto">
        <table class="w-full text-left">
          <thead>
            <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
              <th class="py-2.5 pr-4">Tipo</th>
              <th class="py-2.5 pr-4">Severidad</th>
              <th class="py-2.5 pr-4">Descripción</th>
              <th class="py-2.5 pr-4">Personal</th>
              <th class="py-2.5 pr-4">Atendido</th>
              <th class="py-2.5">Fecha</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="e in eventos" :key="e.id" class="border-b border-tact-800">
              <td class="py-2.5 pr-4 text-sm text-slate-300">{{ e.tipo }}</td>
              <td class="py-2.5 pr-4">
                <span class="inline-flex px-2.5 py-1 rounded text-[10px] font-bold uppercase tracking-widest border" :class="severidadClase(e.severidad)">{{ e.severidad }}</span>
              </td>
              <td class="py-2.5 pr-4 text-sm text-slate-200">{{ e.descripcion }}</td>
              <td class="py-2.5 pr-4 text-sm font-mono text-slate-400">{{ e.personal_cip || '—' }}</td>
              <td class="py-2.5 pr-4 text-sm text-slate-400">{{ e.atendido ? 'Sí' : 'No' }}</td>
              <td class="py-2.5 text-sm text-slate-500 whitespace-nowrap font-mono">{{ fecha(e.fecha_creacion) }}</td>
            </tr>
            <tr v-if="!eventos.length">
              <td colspan="6" class="py-6 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Paginación: la bitácora supera el millar de filas y el endpoint es paginado -->
      <div class="flex flex-wrap items-center justify-between gap-3 mt-4 text-xs font-mono text-slate-500">
        <span v-if="totalEventos">Mostrando {{ rangoDesdeEventos }}–{{ rangoHastaEventos }} de {{ totalEventos }}</span>
        <span v-else></span>
        <div class="flex items-center gap-2">
          <button
            class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
            :disabled="paginaEventos <= 1 || cargando"
            @click="irAEventos(paginaEventos - 1)"
          >
            ‹ Anterior
          </button>
          <span class="px-2 text-slate-400">Página {{ paginaEventos }} / {{ totalPaginasEventos }}</span>
          <button
            class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
            :disabled="paginaEventos >= totalPaginasEventos || cargando"
            @click="irAEventos(paginaEventos + 1)"
          >
            Siguiente ›
          </button>
        </div>
      </div>
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
      <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white mb-4">◈ Registros de Auditoría</h3>
      <div class="overflow-x-auto">
        <table class="w-full text-left">
          <thead>
            <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
              <th class="py-2.5 pr-4">Método</th>
              <th class="py-2.5 pr-4">Ruta</th>
              <th class="py-2.5 pr-4">Código</th>
              <th class="py-2.5 pr-4">IP</th>
              <th class="py-2.5 pr-4">Duración</th>
              <th class="py-2.5 pr-4">Crítico</th>
              <th class="py-2.5">Fecha</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in registros" :key="r.id" class="border-b border-tact-800">
              <td class="py-2.5 pr-4">
                <span class="inline-flex px-2 py-0.5 rounded text-[10px] font-bold font-mono" :class="metodoClase(r.metodo)">{{ r.metodo }}</span>
              </td>
              <td class="py-2.5 pr-4 text-sm font-mono text-slate-400 max-w-xs truncate" :title="r.ruta">{{ r.ruta }}</td>
              <td class="py-2.5 pr-4 text-sm font-mono tabular-nums text-slate-300">{{ r.codigo_respuesta }}</td>
              <td class="py-2.5 pr-4 text-sm font-mono text-slate-500">{{ r.ip_origen }}</td>
              <td class="py-2.5 pr-4 text-sm font-mono tabular-nums text-slate-400">{{ r.duracion_ms }}ms</td>
              <td class="py-2.5 pr-4">
                <span v-if="r.es_operacion_critica" class="inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/10 border border-rose-500/40 text-rose-400">SÍ</span>
                <span v-else class="text-xs text-slate-600">No</span>
              </td>
              <td class="py-2.5 text-sm text-slate-500 whitespace-nowrap font-mono">{{ fecha(r.fecha) }}</td>
            </tr>
            <tr v-if="!registros.length">
              <td colspan="7" class="py-6 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Paginación: sin esto solo se veían los primeros 25 registros -->
      <div class="flex flex-wrap items-center justify-between gap-3 mt-4 text-xs font-mono text-slate-500">
        <span v-if="totalRegistros">Mostrando {{ rangoDesdeRegistros }}–{{ rangoHastaRegistros }} de {{ totalRegistros }}</span>
        <span v-else></span>
        <div class="flex items-center gap-2">
          <button
            class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
            :disabled="paginaRegistros <= 1 || cargando"
            @click="irARegistros(paginaRegistros - 1)"
          >
            ‹ Anterior
          </button>
          <span class="px-2 text-slate-400">Página {{ paginaRegistros }} / {{ totalPaginasRegistros }}</span>
          <button
            class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
            :disabled="paginaRegistros >= totalPaginasRegistros || cargando"
            @click="irARegistros(paginaRegistros + 1)"
          >
            Siguiente ›
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import http from '../api/http'

const PAGE_SIZE = 50

const eventos = ref([])
const registros = ref([])
const busqueda = ref('')
const cargando = ref(false)

const paginaEventos = ref(1)
const totalEventos = ref(0)
const paginaRegistros = ref(1)
const totalRegistros = ref(0)

const totalPaginasEventos = computed(() => Math.max(1, Math.ceil(totalEventos.value / PAGE_SIZE)))
const totalPaginasRegistros = computed(() => Math.max(1, Math.ceil(totalRegistros.value / PAGE_SIZE)))

const rangoDesdeEventos = computed(() => (totalEventos.value ? (paginaEventos.value - 1) * PAGE_SIZE + 1 : 0))
const rangoHastaEventos = computed(() => Math.min(paginaEventos.value * PAGE_SIZE, totalEventos.value))
const rangoDesdeRegistros = computed(() => (totalRegistros.value ? (paginaRegistros.value - 1) * PAGE_SIZE + 1 : 0))
const rangoHastaRegistros = computed(() => Math.min(paginaRegistros.value * PAGE_SIZE, totalRegistros.value))

// La búsqueda va al servidor: filtrar en el navegador solo tocaría la página
// ya descargada y ocultaría el resto de la bitácora.
async function cargar() {
  cargando.value = true
  try {
    const params = { page_size: PAGE_SIZE }
    if (busqueda.value.trim()) params.search = busqueda.value.trim()

    const [ev, reg] = await Promise.all([
      http.get('/auditoria/eventos/', {
        params: { ...params, ordering: '-fecha_creacion', page: paginaEventos.value },
      }),
      http.get('/auditoria/registros/', {
        params: { ...params, ordering: '-fecha', page: paginaRegistros.value },
      }),
    ])

    eventos.value = ev.data.results || ev.data
    registros.value = reg.data.results || reg.data
    totalEventos.value = ev.data.count ?? eventos.value.length
    totalRegistros.value = reg.data.count ?? registros.value.length
  } catch (e) {
    console.error(e)
  } finally {
    cargando.value = false
  }
}

function irAEventos(p) {
  if (cargando.value || p < 1 || p > totalPaginasEventos.value || p === paginaEventos.value) return
  paginaEventos.value = p
  cargar()
}

function irARegistros(p) {
  if (cargando.value || p < 1 || p > totalPaginasRegistros.value || p === paginaRegistros.value) return
  paginaRegistros.value = p
  cargar()
}

let temporizador = null
watch(busqueda, () => {
  if (temporizador) clearTimeout(temporizador)
  temporizador = setTimeout(() => {
    paginaEventos.value = 1
    paginaRegistros.value = 1
    cargar()
  }, 350)
})

onMounted(cargar)
onBeforeUnmount(() => temporizador && clearTimeout(temporizador))

function severidadClase(s) {
  const sev = (s || '').toUpperCase()
  if (sev === 'CRITICA') return 'bg-rose-500/10 border-rose-500/40 text-rose-400'
  if (sev === 'ALTA') return 'bg-orange-500/10 border-orange-500/40 text-orange-400'
  if (sev === 'MEDIA') return 'bg-amber-500/10 border-amber-500/40 text-amber-400'
  return 'bg-sky-500/10 border-sky-500/40 text-sky-400'
}

function metodoClase(m) {
  const metodo = (m || '').toUpperCase()
  if (metodo === 'GET') return 'bg-emerald-500/10 border border-emerald-500/40 text-emerald-400'
  if (metodo === 'POST') return 'bg-sky-500/10 border border-sky-500/40 text-sky-400'
  if (metodo === 'PUT' || metodo === 'PATCH') return 'bg-amber-500/10 border-amber-500/40 text-amber-400'
  if (metodo === 'DELETE') return 'bg-rose-500/10 border-rose-500/40 text-rose-400'
  return 'bg-tact-700/50 border border-tact-700 text-slate-400'
}

function fecha(f) {
  if (!f) return '—'
  const d = new Date(f)
  return d.toLocaleDateString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
</script>