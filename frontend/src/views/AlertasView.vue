<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Centro de notificaciones</div>
        <h2 class="t-head">Alertas</h2>
      </div>
      <div class="flex gap-2">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 text-slate-300 rounded-lg px-4 py-2 transition"
          :class="{ 'ring-1 ring-sigarm-500 text-slate-100': !soloPendientes }"
          @click="cambiarVista(false)"
        >
          Todas
        </button>
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-amber-500/15 border border-amber-500/40 text-amber-400 hover:bg-amber-500 hover:text-tact-950 rounded-lg px-4 py-2 transition"
          :class="{ 'ring-1 ring-amber-400': soloPendientes }"
          @click="cambiarVista(true)"
        >
          Pendientes
        </button>
      </div>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por mensaje, tipo, nivel, equipamiento, CIP…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <div class="text-xs font-mono text-slate-500 px-2">{{ totalAlertas }} alertas</div>
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-x-auto">
      <table class="w-full text-left">
        <thead>
          <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
            <th class="py-3 px-5">Nivel</th>
            <th class="py-3 px-5">Tipo</th>
            <th class="py-3 px-5">Mensaje</th>
            <th class="py-3 px-5">Equipamiento</th>
            <th class="py-3 px-5">Personal</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5">Fecha</th>
            <th class="py-3 px-5 text-right">Acción</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="a in filtradas" :key="a.id" class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0">
            <td class="py-3 px-5">
              <span class="inline-flex px-2.5 py-1 rounded text-[10px] font-bold uppercase tracking-widest border" :class="nivelClase(a.nivel)">
                {{ a.nivel }}
              </span>
            </td>
            <td class="py-3 px-5 text-sm text-slate-300">{{ a.tipo }}</td>
            <td class="py-3 px-5 text-sm text-slate-200">{{ a.mensaje }}</td>
            <td class="py-3 px-5 text-sm text-slate-400">{{ a.equipamiento_descripcion || '—' }}</td>
            <td class="py-3 px-5 text-sm text-slate-400">{{ a.personal_cip || '—' }}</td>
            <td class="py-3 px-5">
              <badge-estado :estado="a.resuelta ? 'DEVUELTA' : 'MANTENIMIENTO'" :texto="a.resuelta ? 'Resuelta' : 'Pendiente'" />
            </td>
            <td class="py-3 px-5 text-sm text-slate-500 whitespace-nowrap font-mono">{{ fecha(a.fecha_creacion) }}</td>
            <td class="py-3 px-5 text-right">
              <button
                v-if="!a.resuelta"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded px-3 py-1.5 transition"
                @click="resolver(a)"
              >
                Resolver
              </button>
            </td>
          </tr>
          <tr v-if="!filtradas.length">
            <td colspan="8" class="py-10 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Paginación: la búsqueda y el filtro recorren TODAS las alertas -->
    <div class="flex flex-wrap items-center justify-between gap-3 text-xs font-mono text-slate-500">
      <span v-if="totalAlertas">Mostrando {{ desde }}-{{ hasta }} de {{ totalAlertas }}</span>
      <span v-else></span>
      <div class="flex items-center gap-2">
        <button
          class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
          :disabled="pagina <= 1 || cargando"
          @click="irA(pagina - 1)"
        >
          &lt; Anterior
        </button>
        <span class="px-2 text-slate-400">Página {{ pagina }} / {{ totalPaginas }}</span>
        <button
          class="px-3 py-1.5 rounded border border-tact-600 bg-tact-800 hover:bg-tact-700 text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed transition"
          :disabled="pagina >= totalPaginas || cargando"
          @click="irA(pagina + 1)"
        >
          Siguiente &gt;
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import http from '../api/http'
import BadgeEstado from '../components/BadgeEstado.vue'

const alertas = ref([])
const busqueda = ref('')
const soloPendientes = ref(false)
const pagina = ref(1)
const totalPaginas = ref(1)
const totalAlertas = ref(0)
const cargando = ref(false)
const PAGE_SIZE = 50
let temporizador = null

const filtradas = computed(() => alertas.value)

const desde = computed(() => (totalAlertas.value ? (pagina.value - 1) * PAGE_SIZE + 1 : 0))
const hasta = computed(() => Math.min(pagina.value * PAGE_SIZE, totalAlertas.value))

onMounted(() => cargar(false))

function cambiarVista(soloPend) {
  pagina.value = 1
  cargar(soloPend)
}

async function cargar(soloPend) {
  soloPendientes.value = soloPend
  cargando.value = true
  try {
    // Un solo endpoint paginado para ambas pestañas: así la búsqueda y la
    // paginación recorren TODAS las alertas, no solo la página descargada.
    // (El endpoint /pendientes/ se mantiene para otros consumidores, pero no
    // acepta paginación ni búsqueda.)
    const { data } = await http.get('/alertas/alertas/', {
      params: {
        page: pagina.value,
        page_size: PAGE_SIZE,
        ordering: '-fecha_creacion',
        ...(soloPend ? { resuelta: false } : {}),
        search: busqueda.value.trim() || undefined,
      },
    })
    alertas.value = data.results || data
    totalAlertas.value = data.count ?? alertas.value.length
    totalPaginas.value = Math.max(1, Math.ceil(totalAlertas.value / PAGE_SIZE))
  } catch (e) {
    console.error(e)
    alertas.value = []
    totalAlertas.value = 0
    totalPaginas.value = 1
  } finally {
    cargando.value = false
  }
}

function irA(p) {
  if (cargando.value || p < 1 || p > totalPaginas.value || p === pagina.value) return
  pagina.value = p
  cargar(soloPendientes.value)
}

watch(busqueda, () => {
  clearTimeout(temporizador)
  temporizador = setTimeout(() => {
    pagina.value = 1
    cargar(soloPendientes.value)
  }, 350)
})

onBeforeUnmount(() => clearTimeout(temporizador))

function nivelClase(nivel) {
  const n = (nivel || '').toUpperCase()
  if (n === 'URGENTE') return 'bg-rose-500/10 border-rose-500/40 text-rose-400'
  if (n === 'ADVERTENCIA') return 'bg-amber-500/10 border-amber-500/40 text-amber-400'
  return 'bg-sky-500/10 border-sky-500/40 text-sky-400'
}

function fecha(f) {
  if (!f) return '—'
  const d = new Date(f)
  return d.toLocaleDateString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

async function resolver(a) {
  if (!confirm('¿Marcar esta alerta como resuelta?')) return
  try {
    await http.post(`/alertas/alertas/${a.id}/resolver/`)
    await cargar(soloPendientes.value)
    // Si se resolvió el último elemento visible, la página actual puede quedar
    // vacía: retroceder hasta una con contenido.
    if (!alertas.value.length && pagina.value > 1) irA(pagina.value - 1)
  } catch (e) {
    alert(e.response?.data?.error || 'Error al resolver.')
  }
}
</script>