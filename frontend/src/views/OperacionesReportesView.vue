<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <div class="t-kicker mb-1">Módulo de Operaciones</div>
        <h2 class="t-head">Reportes</h2>
      </div>
    </div>

    <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
      <button
        class="font-display uppercase tracking-widest text-xs font-bold rounded-lg px-3 py-2 transition border"
        :class="tab === 'diario' ? 'bg-sigarm-600 border-sigarm-500 text-tact-950' : 'bg-tact-800 hover:bg-tact-700 border-tact-600 text-slate-200'"
        @click="tab = 'diario'"
      >
        Reporte Diario
      </button>
      <button
        class="font-display uppercase tracking-widest text-xs font-bold rounded-lg px-3 py-2 transition border"
        :class="tab === 'pendientes' ? 'bg-sigarm-600 border-sigarm-500 text-tact-950' : 'bg-tact-800 hover:bg-tact-700 border-tact-600 text-slate-200'"
        @click="tab = 'pendientes'; cargarPendientes()"
      >
        Pendientes
      </button>
      <button
        class="font-display uppercase tracking-widest text-xs font-bold rounded-lg px-3 py-2 transition border"
        :class="tab === 'historial' ? 'bg-sigarm-600 border-sigarm-500 text-tact-950' : 'bg-tact-800 hover:bg-tact-700 border-tact-600 text-slate-200'"
        @click="tab = 'historial'; cargarHistorial()"
      >
        Historial por Equipo
      </button>
    </div>

    <div v-if="errorTopo" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ errorTopo }}</div>

    <!-- Reporte Diario: servicios del día -->
    <template v-if="tab === 'diario'">
      <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
        <input v-model="fecha" type="date" class="rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 transition" />
        <select v-model="grupo" class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200">
          <option value="">Todos los grupos</option>
          <option>ALFA</option>
          <option>BRAVO</option>
        </select>
        <select v-model="turno" class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200">
          <option value="">Todos los turnos</option>
          <option value="DIA">Día</option>
          <option value="NOCHE">Noche</option>
        </select>
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-4 py-2 transition shadow-glow-sm"
          @click="cargarReporteDiario"
        >
          Generar
        </button>
        <div class="relative flex-1 min-w-[220px]">
          <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
          <input
            v-model="busqueda"
            type="search"
            placeholder="Buscar por tipo, superior, grupo…"
            class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
          />
        </div>
      </div>

      <div v-if="diario" class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-x-auto">
        <table class="w-full text-left">
          <thead>
            <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
              <th class="py-3 px-5">Fecha</th>
              <th class="py-3 px-5">Grupo / Turno</th>
              <th class="py-3 px-5">Tipo</th>
              <th class="py-3 px-5">Abierto por</th>
              <th class="py-3 px-5 text-center">Equipos</th>
              <th class="py-3 px-5">Estado</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="s in diarioFilt" :key="s.id" class="border-b border-tact-800 last:border-b-0 hover:bg-tact-800/40">
              <td class="py-3 px-5 text-sm font-mono text-slate-300">{{ s.fecha }}</td>
              <td class="py-3 px-5 text-sm text-slate-200">
                <span class="font-semibold">{{ s.grupo_nombre }}</span> · {{ s.turno === 'DIA' ? 'Día' : 'Noche' }}
              </td>
              <td class="py-3 px-5 text-sm text-slate-400">{{ s.tipo_servicio_nombre }}</td>
              <td class="py-3 px-5 text-sm text-slate-300">{{ s.abierto_por_nombre }}</td>
              <td class="py-3 px-5 text-sm text-center font-mono text-slate-300">{{ (s.movimientos || []).length }}</td>
              <td class="py-3 px-5">
                <span class="inline-block text-[10px] font-bold uppercase tracking-widest rounded px-2 py-1" :class="badgeClase(s.estado)">{{ s.estado.replace('_', ' ') }}</span>
              </td>
            </tr>
            <tr v-if="!diarioFilt.length">
              <td colspan="6" class="py-10 text-center text-slate-500 font-mono text-sm">SIN SERVICIOS PARA ESA FECHA</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="text-slate-500 text-sm">Seleccione fecha y genere el reporte diario.</div>
    </template>

    <!-- Pendientes: equipos sin retorno -->
    <template v-else-if="tab === 'pendientes'">
      <div v-if="pendientes" class="space-y-4">
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-3">Equipos por retornar</div>
            <div class="text-3xl font-bold font-display text-amber-400">{{ pendientes.total }}</div>
          </div>
          <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-3">Servicios en curso</div>
            <div class="text-3xl font-bold font-display text-emerald-400">{{ servAbiertos }}</div>
          </div>
          <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-3">Comisiones en curso</div>
            <div class="text-3xl font-bold font-display text-sigarm-400">{{ comAbiertas }}</div>
          </div>
        </div>

        <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
          <div class="relative flex-1 min-w-[240px]">
            <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
            <input
              v-model="busqueda"
              type="search"
              placeholder="Buscar por equipo, serie, portador, contexto…"
              class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
            />
          </div>
        </div>

        <div class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-x-auto">
          <table class="w-full text-left">
            <thead>
              <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
                <th class="py-3 px-5">#</th>
                <th class="py-3 px-5">Equipamiento</th>
                <th class="py-3 px-5">S/N</th>
                <th class="py-3 px-5">Portador</th>
                <th class="py-3 px-5">Contexto</th>
                <th class="py-3 px-5">Salida</th>
                <th class="py-3 px-5">Retorno previsto</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(m, idx) in pendientesFilt" :key="m.movimiento_id" class="border-b border-tact-800 last:border-b-0 hover:bg-tact-800/40">
                <td class="py-3 px-5 text-sm font-mono text-slate-500">{{ idx + 1 }}</td>
                <td class="py-3 px-5 text-sm text-slate-200">{{ m.equipamiento }}</td>
                <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ m.numero_serie || '—' }}</td>
                <td class="py-3 px-5 text-sm text-slate-300">{{ m.personal }}</td>
                <td class="py-3 px-5 text-sm text-slate-400">{{ m.contexto }}</td>
                <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ fc(m.hora_salida) }}</td>
                <td class="py-3 px-5 text-sm font-mono text-amber-400/90">{{ fc(m.hora_retorno_prevista) }}</td>
              </tr>
              <tr v-if="!pendientesFilt.length">
                <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">SIN EQUIPOS POR RETORNAR</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div v-else class="text-slate-500 text-sm">Generando reporte…</div>
    </template>

    <!-- Historial de un equipo -->
    <template v-else>
      <div class="flex flex-wrap gap-3 items-center bg-tact-900/90 border border-tact-700 rounded-xl p-3">
        <select v-model="histEquipo" class="rounded-lg bg-tact-950 border border-tact-700 px-4 py-2 text-sm text-slate-200">
          <option v-for="e in equipos" :key="e.id" :value="e.id">{{ e.tipo_nombre }} · {{ e.modelo }}<template v-if="e.numero_serie"> · S/N {{ e.numero_serie }}</template></option>
        </select>
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-4 py-2 transition shadow-glow-sm"
          @click="cargarHistorial"
        >
          Generar
        </button>
        <div class="relative flex-1 min-w-[220px]">
          <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 text-sm">⌕</span>
          <input
            v-model="busqueda"
            type="search"
            placeholder="Buscar por contexto, portador, estado…"
            class="w-full rounded-lg bg-tact-950 border border-tact-700 pl-9 pr-4 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
          />
        </div>
      </div>

      <div v-if="historial" class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-x-auto">
        <table class="w-full text-left">
          <thead>
            <tr class="border-b border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
              <th class="py-3 px-5">#</th>
              <th class="py-3 px-5">Fecha</th>
              <th class="py-3 px-5">Tipo</th>
              <th class="py-3 px-5">Contexto</th>
              <th class="py-3 px-5">Portador</th>
              <th class="py-3 px-5">Estado</th>
              <th class="py-3 px-5">Observaciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, idx) in historialFilt" :key="idx" class="border-b border-tact-800 last:border-b-0 hover:bg-tact-800/40">
              <td class="py-3 px-5 text-sm font-mono text-slate-500">{{ idx + 1 }}</td>
              <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ fc(r.fecha) }}</td>
              <td class="py-3 px-5 text-sm">
                <span class="inline-block text-[10px] font-bold uppercase tracking-widest rounded px-2 py-0.5 border" :class="tipoClase(r.tipo)">{{ r.tipo }}</span>
              </td>
              <td class="py-3 px-5 text-sm text-slate-300">{{ r.contexto }}</td>
              <td class="py-3 px-5 text-sm text-slate-200">{{ r.personal }}</td>
              <td class="py-3 px-5 text-sm text-slate-400">{{ r.estado_salida }}</td>
              <td class="py-3 px-5 text-sm text-slate-500 max-w-[220px] truncate" :title="r.obs">{{ r.obs || '—' }}</td>
            </tr>
            <tr v-if="!historialFilt.length">
              <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">SIN HISTORIAL PARA ESE EQUIPO</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="text-slate-500 text-sm">Seleccione un equipo y genere el historial.</div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import http, { cargarTodo } from '../api/http'
import operacionesApi from '../api/operaciones'

const tab = ref('diario')
const errorTopo = ref('')

const fecha = ref(new Date().toISOString().slice(0, 10))
const grupo = ref('')
const turno = ref('')
const diario = ref(null)

const pendientes = ref(null)
const servAbiertos = ref(0)
const comAbiertas = ref(0)

const equipos = ref([])
const histEquipo = ref('')
const historial = ref(null)

const busqueda = ref('')

const en = (v) => (v || '').toString().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
const debe = (v, q) => en(v).includes(q)

const diarioFilt = computed(() => {
  const q = en(busqueda.value)
  if (!q || !diario.value) return diario.value || []
  return (diario.value || []).filter(
    (s) =>
      debe(s.fecha, q) || debe(s.grupo_nombre, q) ||
      debe(s.turno === 'DIA' ? 'Dia' : 'Noche', q) || debe(s.tipo_servicio_nombre, q) ||
      debe(s.abierto_por_nombre, q) || debe(s.estado, q)
  )
})

const pendientesFilt = computed(() => {
  const q = en(busqueda.value)
  const list = pendientes.value?.pendientes || []
  if (!q) return list
  return list.filter(
    (m) => debe(m.equipamiento, q) || debe(m.numero_serie, q) || debe(m.personal, q) || debe(m.contexto, q)
  )
})

const historialFilt = computed(() => {
  const q = en(busqueda.value)
  if (!q || !historial.value) return historial.value || []
  return historial.value.filter(
    (r) =>
      debe(r.tipo, q) || debe(r.contexto, q) || debe(r.personal, q) ||
      debe(r.estado_salida, q) || debe(r.obs, q)
  )
})

function fc(dt) {
  if (!dt) return '—'
  return new Date(dt).toLocaleString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function badgeClase(e) {
  return {
    ABIERTO: 'bg-sky-500/10 text-sky-400 border border-sky-500/30',
    EN_CURSO: 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30',
    CERRADO: 'bg-slate-500/10 text-slate-300 border border-slate-500/30',
    CERRADO_OBSERVADO: 'bg-amber-500/10 text-amber-400 border border-amber-500/30',
  }[e] || 'bg-slate-500/10 text-slate-300'
}

function tipoClase(t) {
  return {
    SERVICIO: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
    COMISION: 'bg-sky-500/10 text-sky-400 border-sky-500/30',
    AFECTACION: 'bg-sigarm-500/10 text-sigarm-400 border-sigarm-500/30',
  }[t] || 'bg-slate-500/10 text-slate-300'
}

onMounted(async () => {
  try {
    // El histórico se calculaba sobre los primeros 1000 equipos, así que los
    // porcentajes y totales salían mal con el inventario completo (1961).
    equipos.value = await cargarTodo('/armamento/equipamiento/')
    if (equipos.value.length) histEquipo.value = equipos.value[0].id
  } catch (e) {
    console.error(e)
  }
})

async function cargarReporteDiario() {
  errorTopo.value = ''
  try {
    const params = { fecha: fecha.value }
    if (grupo.value) params.grupo = grupo.value
    if (turno.value) params.turno = turno.value
    const { data } = await operacionesApi.reporteDiario(params)
    diario.value = Array.isArray(data) ? data : (data.results || [])
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['No se pudo generar el reporte diario.']).join(' · ')
    console.error(e)
  }
}

async function cargarPendientes() {
  errorTopo.value = ''
  pendientes.value = null
  try {
    const [p, s, c] = await Promise.all([
      operacionesApi.reportePendientes(),
      operacionesApi.listarServicios({ estado: 'EN_CURSO', page_size: 1 }),
      operacionesApi.listarComisiones({ estado: 'EN_CURSO', page_size: 1 }),
    ])
    pendientes.value = p.data
    servAbiertos.value = s.data.count ?? (s.data.results || s.data).length
    comAbiertas.value = c.data.count ?? (c.data.results || c.data).length
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['No se pudo generar el reporte de pendientes.']).join(' · ')
    console.error(e)
  }
}

async function cargarHistorial() {
  errorTopo.value = ''
  try {
    const { data } = await operacionesApi.historialEquipo(histEquipo.value)
    historial.value = (data && data.eventos) || []
  } catch (e) {
    errorTopo.value = (e.response?.data?.error || ['No se pudo generar el historial.']).join(' · ')
    console.error(e)
  }
}
</script>