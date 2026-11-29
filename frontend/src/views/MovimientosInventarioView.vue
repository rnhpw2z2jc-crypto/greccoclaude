<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Armamento
        </button>
        <div>
          <div class="t-kicker mb-1">Control patrimonial</div>
          <h2 class="t-head">Altas / Bajas de Inventario</h2>
        </div>
      </div>
      <button
        class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
        @click="nuevo"
      >
        ＋ Nuevo Movimiento
      </button>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por motivo, documento, serie, modelo…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <select
        v-model="filtroTipo"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 transition"
      >
        <option value="">Altas y bajas</option>
        <option value="ALTA">Solo altas</option>
        <option value="BAJA">Solo bajas</option>
      </select>
      <div class="text-xs font-mono text-slate-500 px-2">
        {{ cargando ? 'buscando…' : `${totalRegistros} movimientos` }}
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
            <th class="py-3 px-4">Fecha</th>
            <th class="py-3 px-4">Tipo</th>
            <th class="py-3 px-4">Documento</th>
            <th class="py-3 px-4">Motivo</th>
            <th class="py-3 px-4 text-center">Ítems</th>
            <th class="py-3 px-4">Registrado por</th>
            <th class="py-3 px-4 text-right">Detalle</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="m in movimientos" :key="m.id">
            <tr class="border-b border-tact-800 hover:bg-tact-800/40">
              <td class="py-3 px-4 text-xs font-mono text-slate-400 whitespace-nowrap">
                {{ fechaCorta(m.creado_en) }}
              </td>
              <td class="py-3 px-4">
                <span
                  class="inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-[10px] font-bold uppercase tracking-widest border"
                  :class="m.tipo === 'ALTA'
                    ? 'bg-emerald-500/10 border-emerald-500/40 text-emerald-400'
                    : 'bg-rose-500/10 border-rose-500/40 text-rose-400'"
                >
                  {{ m.tipo }}
                </span>
              </td>
              <td class="py-3 px-4">
                <div class="text-sm font-mono text-slate-200">{{ m.documento_numero }}</div>
                <div class="text-[10px] uppercase tracking-widest text-slate-500">
                  {{ m.documento_tipo_display }} · {{ m.documento_fecha }}
                </div>
              </td>
              <td class="py-3 px-4 text-sm text-slate-300 max-w-[320px]">
                <span class="line-clamp-2">{{ m.motivo }}</span>
              </td>
              <td class="py-3 px-4 text-center text-sm font-mono text-slate-300">
                {{ m.items?.length || 0 }} / {{ m.total_unidades }}
              </td>
              <td class="py-3 px-4 text-xs text-slate-400">{{ m.registrado_por_nombre || '—' }}</td>
              <td class="py-3 px-4 text-right">
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-tact-800 border border-tact-600 text-slate-300 hover:bg-tact-700 rounded px-3 py-1.5 transition"
                  @click="alternar(m.id)"
                >
                  {{ expandidos[m.id] ? 'Ocultar' : 'Ver ítems' }}
                </button>
              </td>
            </tr>
            <tr v-if="expandidos[m.id]" class="border-b border-tact-800 bg-tact-950/60">
              <td colspan="7" class="px-4 py-3">
                <div v-if="m.documento_referencia" class="text-xs text-slate-500 mb-2">
                  Referencia del documento: <span class="text-slate-300">{{ m.documento_referencia }}</span>
                </div>
                <div v-if="m.observaciones" class="text-xs text-slate-500 mb-2">
                  Observaciones: <span class="text-slate-300">{{ m.observaciones }}</span>
                </div>
                <table class="w-full text-left">
                  <thead>
                    <tr class="text-[10px] uppercase tracking-widest text-slate-500">
                      <th class="py-1.5 pr-4">Tipo</th>
                      <th class="py-1.5 pr-4">Modelo</th>
                      <th class="py-1.5 pr-4">Marca</th>
                      <th class="py-1.5 pr-4">Serie / Lote</th>
                      <th class="py-1.5 pr-4 text-right">Cant.</th>
                      <th class="py-1.5 pr-4">Estado</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="it in m.items" :key="it.id" class="border-t border-tact-800/70">
                      <td class="py-1.5 pr-4 text-xs text-sigarm-400 uppercase tracking-wider">{{ it.tipo_nombre }}</td>
                      <td class="py-1.5 pr-4 text-xs text-slate-200">{{ it.modelo || '—' }}</td>
                      <td class="py-1.5 pr-4 text-xs text-slate-400">{{ it.marca || '—' }}</td>
                      <td class="py-1.5 pr-4 text-xs font-mono text-slate-300">{{ it.numero_serie || it.lote_codigo || '—' }}</td>
                      <td class="py-1.5 pr-4 text-xs font-mono text-slate-300 text-right">{{ it.cantidad }}</td>
                      <td class="py-1.5 pr-4 text-[10px] font-mono text-slate-500">
                        <span v-if="it.estado_anterior">{{ it.estado_anterior }} →</span>
                        {{ it.estado_nuevo || '—' }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </td>
            </tr>
          </template>
          <tr v-if="cargando">
            <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">BUSCANDO…</td>
          </tr>
          <tr v-else-if="error">
            <td colspan="7" class="py-10 text-center text-rose-400 font-mono text-sm">{{ error }}</td>
          </tr>
          <tr v-else-if="!movimientos.length">
            <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">SIN MOVIMIENTOS REGISTRADOS</td>
          </tr>
        </tbody>
      </table>
    </div>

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

const router = useRouter()

const movimientos = ref([])
const busqueda = ref('')
const filtroTipo = ref('')
const pagina = ref(1)
const totalPaginas = ref(1)
const totalRegistros = ref(0)
const cargando = ref(false)
const error = ref('')
const expandidos = ref({})

const PAGE_SIZE = 25
let temporizador = null

const desde = computed(() => (totalRegistros.value ? (pagina.value - 1) * PAGE_SIZE + 1 : 0))
const hasta = computed(() => Math.min(pagina.value * PAGE_SIZE, totalRegistros.value))

function fechaCorta(valor) {
  if (!valor) return '—'
  const d = new Date(valor)
  if (Number.isNaN(d.getTime())) return valor
  return d.toLocaleString('es-PE', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    const { data } = await http.get('/armamento/movimientos/', {
      params: {
        page: pagina.value,
        page_size: PAGE_SIZE,
        search: busqueda.value.trim() || undefined,
        tipo: filtroTipo.value || undefined,
      },
    })
    movimientos.value = data.results || data
    totalRegistros.value = data.count ?? movimientos.value.length
    totalPaginas.value = Math.max(1, Math.ceil(totalRegistros.value / PAGE_SIZE))
  } catch (e) {
    error.value = e?.response?.data?.detail || 'No se pudo cargar el historial de movimientos.'
    movimientos.value = []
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

watch(filtroTipo, () => {
  pagina.value = 1
  cargar()
})

onMounted(cargar)
onBeforeUnmount(() => clearTimeout(temporizador))

function alternar(id) {
  expandidos.value = { ...expandidos.value, [id]: !expandidos.value[id] }
}

function volver() {
  router.push('/equipamiento')
}

function nuevo() {
  router.push('/equipamiento/movimientos/nuevo')
}
</script>
