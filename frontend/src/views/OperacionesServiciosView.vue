<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Módulo de Operaciones</div>
        <h2 class="t-head">Servicios Diarios</h2>
      </div>
      <div class="flex items-center gap-2">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-700/60 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-4 py-2.5 transition"
          title="Importar desde plantilla Excel"
          @click="goImportar"
        >
          ⬆ Importar
        </button>
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-700/60 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-4 py-2.5 transition"
          title="Descargar plantilla Excel"
          @click="window.open('/api' + operacionesApi.plantillaServicio(), '_blank')"
        >
          ⬇ Plantilla
        </button>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-5 py-2.5 transition shadow-glow-sm"
          @click="goNuevo"
        >
          ＋ Abrir Servicio
        </button>
      </div>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <div class="relative flex-1 min-w-[240px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
        <input
          v-model="busqueda"
          type="search"
          placeholder="Buscar por fecha, grupo, turno, tipo, superior, CIP, portador, serie…"
          class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
        />
      </div>
      <input
        v-model="fechaFiltro"
        type="date"
        class="rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 transition"
        @change="cargar"
      />
      <select
        v-model="grupoFiltro"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none transition"
        @change="cargar"
      >
        <option value="">Todos los grupos</option>
        <option>ALFA</option>
        <option>BRAVO</option>
      </select>
      <select
        v-model="turnoFiltro"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none transition"
        @change="cargar"
      >
        <option value="">Todos los turnos</option>
        <option value="DIA">Día</option>
        <option value="NOCHE">Noche</option>
      </select>
      <select
        v-model="estadoFiltro"
        class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200 focus:outline-none transition"
        @change="cargar"
      >
        <option value="">Todos los estados</option>
        <option value="ABIERTO">Abierto</option>
        <option value="EN_CURSO">En curso</option>
        <option value="CERRADO">Cerrado</option>
        <option value="CERRADO_OBSERVADO">Cerrado con observaciones</option>
      </select>
      <div class="text-xs font-mono text-slate-500 px-2">{{ filtradas.length }} registro(s)</div>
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
            <th class="py-3 px-5">Fecha</th>
            <th class="py-3 px-5">Grupo / Turno</th>
            <th class="py-3 px-5">Tipo</th>
            <th class="py-3 px-5">Abierto por</th>
            <th class="py-3 px-5 text-center">Equipos</th>
            <th class="py-3 px-5">Estado</th>
            <th class="py-3 px-5 text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="s in filtradas"
            :key="s.id"
            class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0"
          >
            <td class="py-3 px-5 text-sm text-slate-200 font-mono">{{ s.fecha }}</td>
            <td class="py-3 px-5 text-sm text-slate-300">
              <span class="font-semibold">{{ s.grupo_nombre }}</span> · {{ turno(s.turno) }}
            </td>
            <td class="py-3 px-5 text-sm text-slate-300">{{ s.tipo_servicio_nombre }}</td>
            <td class="py-3 px-5 text-sm text-slate-300">
              <div>{{ s.abierto_por_nombre }}</div>
              <div class="text-[11px] font-mono text-slate-500">CIP {{ s.abierto_por_cip }}</div>
            </td>
            <td class="py-3 px-5 text-center text-sm text-slate-300 font-mono">{{ (s.movimientos || []).length }}</td>
            <td class="py-3 px-5">
              <span
                class="inline-block text-[10px] font-bold uppercase tracking-widest rounded px-2 py-1"
                :class="badgeClase(s.estado)"
              >
                {{ etiqueta(s.estado) }}
              </span>
            </td>
            <td class="py-3 px-5 text-right whitespace-nowrap">
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600/20 border border-sigarm-500/40 text-sigarm-400 hover:bg-sigarm-600 hover:text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                title="Relación PDF"
                @click="window.open('/api' + operacionesApi.pdfServicio(s.id), '_blank')"
              >
                PDF
              </button>
              <button
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-sigarm-600/20 border border-sigarm-500/40 text-sigarm-400 hover:bg-sigarm-600 hover:text-tact-950 rounded px-3 py-1.5 mr-1 transition"
                title="Relación Excel"
                @click="window.open('/api' + operacionesApi.excelServicio(s.id), '_blank')"
              >
                XLS
              </button>
              <button
                v-if="esCerrable(s)"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-amber-600/20 border border-amber-500/40 text-amber-400 hover:bg-amber-600 hover:text-white rounded px-3 py-1.5 mr-1 transition"
                @click="goCierre(s)"
              >
                Cerrar
              </button>
              <button
                v-if="esCerrable(s)"
                class="font-display uppercase tracking-widest text-[10px] font-bold bg-tact-700 hover:bg-tact-600 text-slate-200 rounded px-3 py-1.5 transition"
                @click="s.detalleAbierto = !s.detalleAbierto"
              >
                {{ s.detalleAbierto ? 'Ocultar' : 'Ver' }}
              </button>
            </td>
          </tr>
          <template v-for="s in filtradas" :key="'d' + s.id">
            <tr v-if="s.detalleAbierto" class="bg-tact-950/40">
              <td colspan="7" class="py-2 px-6">
                <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">Movimientos</div>
                <div v-if="!(s.movimientos || []).length" class="text-sm text-slate-500">Sin movimientos registrados.</div>
                <table v-else class="w-full text-left text-xs">
                  <thead>
                    <tr class="text-slate-500 uppercase tracking-widest text-[9px] border-b border-tact-700">
                      <th class="py-1 pr-4">Portador</th>
                      <th class="py-1 pr-4">Equipamiento</th>
                      <th class="py-1 pr-4">Estado</th>
                      <th class="py-1 pr-4">Salida</th>
                      <th class="py-1 pr-4">Retorno</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="m in s.movimientos" :key="m.id" class="border-b border-tact-800/60 last:border-b-0">
                      <td class="py-1.5 pr-4 text-slate-300">{{ m.personal_nombre }} <span class="font-mono text-slate-500">{{ m.personal_cip }}</span></td>
                      <td class="py-1.5 pr-4 text-slate-300">{{ m.equipamiento_descripcion }}</td>
                      <td class="py-1.5 pr-4"><span class="text-amber-400/80">{{ m.estado_salida_label }}</span></td>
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

const servicios = ref([])

const fechaFiltro = ref('')
const grupoFiltro = ref('')
const turnoFiltro = ref('')
const estadoFiltro = ref('')
const busqueda = ref('')

const en = (v) => (v || '').toString().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

const filtradas = computed(() => {
  const q = en(busqueda.value)
  if (!q) return servicios.value
  return servicios.value.filter((s) => {
    const campos = [
      s.fecha, s.grupo_nombre, turno(s.turno), s.tipo_servicio_nombre,
      s.abierto_por_nombre, s.abierto_por_cip, s.autorizado_por_nombre,
      etiqueta(s.estado), s.observaciones,
    ]
    for (const m of s.movimientos || []) {
      campos.push(m.personal_nombre, m.personal_cip, m.equipamiento_descripcion, m.estado_salida_label)
    }
    return campos.some((c) => en(c).includes(q))
  })
})

function turno(t) {
  return t === 'DIA' ? 'Día' : 'Noche'
}

function etiqueta(e) {
  return {
    ABIERTO: 'Abierto', EN_CURSO: 'En curso', CERRADO: 'Cerrado',
    CERRADO_OBSERVADO: 'Cerrado obs.',
  }[e] || e
}

function badgeClase(e) {
  return {
    ABIERTO: 'bg-sky-500/10 text-sky-400 border border-sky-500/30',
    EN_CURSO: 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30',
    CERRADO: 'bg-slate-500/10 text-slate-300 border border-slate-500/30',
    CERRADO_OBSERVADO: 'bg-amber-500/10 text-amber-400 border border-amber-500/30',
  }[e] || 'bg-slate-500/10 text-slate-300'
}

function esCerrable(s) {
  return s.estado === 'ABIERTO' || s.estado === 'EN_CURSO'
}

function fc(dt) {
  if (!dt) return '—'
  return new Date(dt).toLocaleString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

onMounted(() => {
  cargar()
})

async function cargar() {
  try {
    const params = {}
    if (fechaFiltro.value) params.fecha = fechaFiltro.value
    if (grupoFiltro.value) params.grupo = grupoFiltro.value
    if (turnoFiltro.value) params.turno = turnoFiltro.value
    if (estadoFiltro.value) params.estado = estadoFiltro.value
    const { data } = await operacionesApi.listarServicios(params)
    servicios.value = (data.results || data).map((s) => ({ ...s, detalleAbierto: false }))
  } catch (e) {
    console.error(e)
  }
}

function goNuevo() {
  router.push('/operaciones/servicios/nuevo')
}

function goImportar() {
  router.push('/operaciones/servicios/importar')
}

function goCierre(s) {
  router.push(`/operaciones/servicios/${s.id}/cerrar`)
}
</script>