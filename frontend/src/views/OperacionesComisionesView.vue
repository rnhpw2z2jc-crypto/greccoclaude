<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Módulo de Operaciones</div>
        <h2 class="t-head">Comisiones</h2>
      </div>
      <div class="flex items-center gap-2">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-700/60 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="goImportar"
          title="Importar desde documento (xlsx/docx/pdf)"
        >
          ⬆ Importar
        </button>
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-700/60 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="window.open('/api' + operacionesApi.plantillaComision(), '_blank')"
        >
          ⬇ Plantilla
        </button>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
          @click="goNueva"
        >
          ＋ Nueva Comisión
        </button>
      </div>
    </div>

    <div v-if="errorTopo" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ errorTopo }}</div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <select
        v-model="estadoFiltro"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none transition"
      >
        <option value="">Todos los estados</option>
        <option value="PLANIFICADA">Planificada</option>
        <option value="EN_CURSO">En curso</option>
        <option value="FINALIZADA">Finalizada</option>
        <option value="CANCELADA">Cancelada</option>
      </select>
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por código, destino, responsable, CIP, motivo…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <div class="text-xs font-mono text-slate-500 px-2">{{ filtradas.length }} comisión(es)</div>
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
            <th class="py-3 px-5">Código</th>
            <th class="py-3 px-5">Destino</th>
            <th class="py-3 px-5">Responsable</th>
            <th class="py-3 px-5">Inicio</th>
            <th class="py-3 px-5 text-center">Equipos</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="c in filtradas"
            :key="c.id"
            class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0"
          >
            <td class="py-3 px-5 text-sm font-mono text-sigarm-400">{{ c.codigo }}</td>
            <td class="py-3 px-5 text-sm text-slate-200">
              {{ c.destino }}<span class="text-slate-500"> · {{ c.departamento }} / {{ c.provincia }}</span>
            </td>
            <td class="py-3 px-5 text-sm text-slate-300">
              <div>{{ c.responsable_nombre }}</div>
              <div class="text-[11px] font-mono text-slate-500">CIP {{ c.responsable_cip }}</div>
            </td>
            <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ fc(c.fecha_inicio_real || c.fecha_inicio) }}</td>
            <td class="py-3 px-5 text-center text-sm text-slate-300 font-mono">{{ (c.movimientos || []).length }}</td>
            <td class="py-3 px-5">
              <span
                class="inline-block text-[10px] font-bold uppercase tracking-widest rounded px-2 py-1"
                :class="badgeClase(c.estado)"
              >
                {{ etiqueta(c.estado) }}
              </span>
            </td>
            <td class="py-3 px-5 text-right whitespace-nowrap">
              <button
                v-if="c.estado === 'PLANIFICADA'"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-emerald-600/20 border border-emerald-500/40 text-emerald-400 hover:bg-emerald-600 hover:text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                @click="goIniciar(c)"
              >
                Iniciar
              </button>
              <button
                v-if="c.estado === 'EN_CURSO'"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-amber-600/20 border border-amber-500/40 text-amber-400 hover:bg-amber-600 hover:text-white rounded px-3 py-1.5 mr-1 transition"
                @click="goFinalizar(c)"
              >
                Finalizar
              </button>
              <button
                v-if="c.estado === 'PLANIFICADA' || c.estado === 'EN_CURSO'"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-rose-600/20 border border-rose-500/40 text-rose-400 hover:bg-rose-600 hover:text-white rounded px-3 py-1.5 mr-1 transition"
                @click="cancelar(c)"
              >
                Cancelar
              </button>
              <template v-if="c.estado !== 'CANCELADA'">
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600/20 border border-sigarm-500/40 text-sigarm-400 hover:bg-sigarm-600 hover:text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                  @click="window.open('/api' + operacionesApi.pdfComision(c.id, 'inicio'), '_blank')"
                  title="Acta de inicio"
                >
                  PDF-INI
                </button>
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600/20 border border-sigarm-500/40 text-sigarm-400 hover:bg-sigarm-600 hover:text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                  @click="window.open('/api' + operacionesApi.pdfComision(c.id, 'seguimiento'), '_blank')"
                  title="Acta de seguimiento"
                >
                  PDF-SEG
                </button>
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600/20 border border-sigarm-500/40 text-sigarm-400 hover:bg-sigarm-600 hover:text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                  @click="window.open('/api' + operacionesApi.pdfComision(c.id, 'cierre'), '_blank')"
                  title="Acta de cierre"
                >
                  PDF-CIE
                </button>
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-tact-700 hover:bg-tact-600 text-slate-200 rounded px-3 py-1.5 transition"
                  @click="c.detalleAbierto = !c.detalleAbierto"
                >
                  {{ c.detalleAbierto ? 'Ocultar' : 'Ver' }}
                </button>
              </template>
            </td>
          </tr>
          <template v-for="c in filtradas" :key="'d' + c.id">
            <tr v-if="c.detalleAbierto" class="bg-tact-950/40">
            <td colspan="7" class="py-2 px-6">
              <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">Movimientos</div>
              <div v-if="!(c.movimientos || []).length" class="text-sm text-slate-500">Sin movimientos registrados.</div>
              <table v-else class="w-full text-left text-xs">
                <thead>
                  <tr class="text-slate-500 uppercase tracking-widest text-[9px] border-b border-tact-700">
                    <th class="py-1 pr-4">Portador</th>
                    <th class="py-1 pr-4">Equipamiento</th>
                    <th class="py-1 pr-4">Salida</th>
                    <th class="py-1 pr-4">Retorno</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="m in c.movimientos" :key="m.id" class="border-b border-tact-800/60 last:border-b-0">
                    <td class="py-1.5 pr-4 text-slate-300">{{ m.personal_nombre }} <span class="font-mono text-slate-500">{{ m.personal_cip }}</span></td>
                    <td class="py-1.5 pr-4 text-slate-300">{{ m.equipamiento_descripcion }}</td>
                    <td class="py-1.5 pr-4 font-mono text-slate-400">{{ fc(m.hora_salida) }}</td>
                    <td class="py-1.5 pr-4 font-mono text-slate-400">{{ fc(m.hora_retorno_real || m.hora_retorno_prevista) }}</td>
                  </tr>
                </tbody>
              </table>
            </td>
          </tr>
          </template>
          <tr v-if="!filtradas.length">
            <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">SIN RESULTADOS</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import operacionesApi from '../api/operaciones'

const window = globalThis
const router = useRouter()

const comisiones = ref([])
const errorTopo = ref('')
const estadoFiltro = ref('')
const busqueda = ref('')

const en = (v) => (v || '').toString().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

const filtradas = computed(() =>
  comisiones.value.filter((c) => {
    if (estadoFiltro.value && c.estado !== estadoFiltro.value) return false
    const q = en(busqueda.value)
    if (!q) return true
    return [
      c.codigo, c.destino, c.departamento, c.provincia,
      c.responsable_nombre, c.responsable_cip, c.motivo,
      c.documento_autorizacion, etiqueta(c.estado),
    ].some((v) => en(v).includes(q))
  })
)

function etiqueta(e) {
  return { PLANIFICADA: 'Planificada', EN_CURSO: 'En curso', FINALIZADA: 'Finalizada', CANCELADA: 'Cancelada' }[e] || e
}

function badgeClase(e) {
  return {
    PLANIFICADA: 'bg-sky-500/10 text-sky-400 border border-sky-500/30',
    EN_CURSO: 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30',
    FINALIZADA: 'bg-slate-500/10 text-slate-300 border border-slate-500/30',
    CANCELADA: 'bg-rose-500/10 text-rose-400 border border-rose-500/30',
  }[e] || 'bg-slate-500/10 text-slate-300'
}

function fc(dt) {
  if (!dt) return '—'
  return new Date(dt).toLocaleString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

onMounted(cargar)

async function cargar() {
  try {
    const { data } = await operacionesApi.listarComisiones({ ordering: '-fecha_creacion' })
    comisiones.value = (data.results || data).map((x) => ({ ...x, detalleAbierto: false }))
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['No se pudo cargar las comisiones.']).join(' · ')
    console.error(e)
  }
}

function goNueva() {
  router.push('/operaciones/comisiones/nueva')
}

function goImportar() {
  router.push('/operaciones/comisiones/importar')
}

function goIniciar(c) {
  router.push(`/operaciones/comisiones/${c.id}/iniciar`)
}

function goFinalizar(c) {
  router.push(`/operaciones/comisiones/${c.id}/finalizar`)
}

async function cancelar(c) {
  try {
    const { data } = await operacionesApi.cancelarComision(c.id, { usuario_id: Number(c.responsable), motivo: 'Cancelada por el usuario' })
    const idx = comisiones.value.findIndex((x) => x.id === data.id)
    if (idx >= 0) comisiones.value[idx] = { ...data, detalleAbierto: false }
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['Error al cancelar la comisión.']).join(' · ')
  }
}
</script>