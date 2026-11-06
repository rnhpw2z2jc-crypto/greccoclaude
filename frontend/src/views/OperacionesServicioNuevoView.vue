<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Servicios
        </button>
        <div>
          <div class="t-kicker mb-1">Módulo de Operaciones</div>
          <h2 class="t-head">Abrir Servicio Diario</h2>
        </div>
      </div>
      <div class="text-xs font-mono text-slate-500">{{ hoyLocal() }}</div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Datos del servicio</div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Fecha</label>
          <input v-model="form.fecha" type="date" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Grupo</label>
          <select v-model="form.grupo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" @change="precargar">
            <option>ALFA</option>
            <option>BRAVO</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Turno</label>
          <select v-model="form.turno" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" @change="precargar">
            <option value="DIA">Día</option>
            <option value="NOCHE">Noche</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Tipo de Servicio</label>
          <select v-model="form.tipo_servicio_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200">
            <option v-for="t in tiposServicio" :key="t.id" :value="t.id">{{ t.nombre }}</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Abierto por</label>
          <select-busqueda
            v-model="form.abierto_por_id"
            :options="opcionesPersonal"
            placeholder="Buscar efectivo (nombre, CIP, grado)…"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Autorizado por</label>
          <select-busqueda
            v-model="form.autorizado_por_id"
            :options="opcionesPersonal"
            placeholder="Buscar efectivo (nombre, CIP, grado)…"
          />
        </div>
      </div>

      <div class="flex items-center justify-between border-b border-tact-700 pb-3">
        <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Equipos en servicio</div>
        <button
          class="font-display uppercase tracking-widest text-[10px] font-bold bg-tact-700 hover:bg-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="precargar"
        >
          ⟳ Precargar sugeridos
        </button>
      </div>

      <div class="bg-tact-950 border border-tact-700 rounded-xl overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead>
            <tr class="text-slate-500 uppercase tracking-widest text-[10px] border-b border-tact-700">
              <th class="py-3 px-4">Portador</th>
              <th class="py-3 px-4">Equipamiento</th>
              <th class="py-3 px-4">Origen</th>
              <th class="py-3 px-4">Motivo</th>
              <th class="py-3 px-4 text-right w-16"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(m, i) in form.movimientos" :key="i" class="border-b border-tact-800/60 last:border-b-0">
              <td class="py-3 px-4">
                <select-busqueda
                  v-model="m.personal_id"
                  :options="opcionesPersonal"
                  placeholder="Buscar portador…"
                  @update:modelValue="cargarFichaFila(m)"
                />
              </td>
              <td class="py-3 px-4">
                <select-busqueda-multiple
                  v-model="m.equipos"
                  :options="opcionesEquipoFila(m)"
                  placeholder="Seleccionar varios equipos de su afectación…"
                />
              </td>
              <td class="py-3 px-4">
                <select v-model="m.origen" class="rounded bg-tact-900 border border-tact-700 px-2 py-2 text-slate-200">
                  <option value="AFECTADO">Afectado</option>
                  <option value="NO_AFECTADO">No afectado</option>
                  <option value="EXCEPCION">Excepción</option>
                </select>
              </td>
              <td class="py-3 px-4">
                <input v-model="m.motivo_excepcion" placeholder="Motivo si ≠ Afectado" class="w-full rounded bg-tact-900 border border-tact-700 px-3 py-2 text-slate-200" />
              </td>
              <td class="py-3 px-4 text-right">
                <button class="text-rose-500 hover:text-rose-400 text-sm" @click="quitarMovimiento(i)">✕</button>
              </td>
            </tr>
            <tr v-if="!form.movimientos.length">
              <td colspan="5" class="py-6 text-center text-slate-500 font-mono text-xs">Sin equipos cargados — use Precargar sugeridos o agregue manualmente.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <button
        class="font-display uppercase tracking-widest text-xs font-bold bg-tact-700 hover:bg-tact-600 text-slate-200 rounded-lg px-4 py-2.5 transition"
        @click="form.movimientos.push({ personal_id: '', equipos: [], origen: 'AFECTADO', motivo_excepcion: '' })"
      >
        ＋ Agregar fila
      </button>

      <div>
        <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
        <textarea v-model="form.observaciones" rows="3" placeholder="Observaciones…" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500" />
      </div>

      <div class="flex justify-end gap-2 pt-2">
        <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-5 py-2.5" @click="volver">Cancelar</button>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-7 py-2.5 transition shadow-glow-sm"
          :disabled="cargando"
          @click="guardar"
        >
          {{ cargando ? 'Abriendo…' : 'Abrir Servicio' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'
import operacionesApi from '../api/operaciones'
import SelectBusqueda from '../components/SelectBusqueda.vue'
import SelectBusquedaMultiple from '../components/SelectBusquedaMultiple.vue'

const router = useRouter()

const tiposServicio = ref([])
const personal = ref([])
const disponibles = ref([])
const fichasPorPersonal = ref({})
const cargando = ref(false)
const error = ref('')

const form = ref({
  fecha: '', grupo: 'ALFA', turno: 'DIA', tipo_servicio_id: '',
  abierto_por_id: '', autorizado_por_id: '',
  observaciones: '', movimientos: [],
})

const hoyLocal = () => new Date().toISOString().slice(0, 10)

function volver() {
  router.push('/operaciones/servicios')
}

const opcionesPersonal = computed(() =>
  personal.value.map((p) => ({
    value: p.id,
    label: `${p.grado_nombre ? p.grado_nombre + ' ' : ''}${p.apellidos}, ${p.nombres} — CIP ${p.cip}`,
  }))
)

const etiquetaEquipo = (e) =>
  `${e.tipo_nombre} · ${e.modelo}` +
  (e.numero_serie ? ` · S/N ${e.numero_serie}` : e.lote_codigo ? ` · Lote ${e.lote_codigo}` : '')

const opcionesDisponibles = computed(() =>
  disponibles.value.map((e) => ({ value: e.id, label: etiquetaEquipo(e) }))
)

function opcionesEquipoFila(m) {
  const ficha = fichasPorPersonal.value[m.personal_id]
  if (ficha && ficha.length) return ficha
  return opcionesDisponibles.value
}

async function cargarFichaFila(m, conservarEquipo = false) {
  if (!conservarEquipo) m.equipos = []
  fichasPorPersonal.value[m.personal_id] = []
  if (!m.personal_id) return
  try {
    const { data } = await http.get(`/afectaciones/afectaciones/por-personal/${m.personal_id}/`)
    fichasPorPersonal.value[m.personal_id] = (data || []).map((a) => ({
      value: a.equipamiento,
      label: `${a.equipamiento_descripcion}`,
    }))
  } catch (e) {
    fichasPorPersonal.value[m.personal_id] = []
  }
}

onMounted(async () => {
  try {
    const [tp, pe, eq] = await Promise.all([
      http.get('/operaciones/tipos/'),
      cargarTodo('/personal/personal/'),
      http.get('/armamento/equipamiento/disponibles/'),
    ])
    tiposServicio.value = tp.data.results || tp.data
    personal.value = pe
    disponibles.value = eq.data.results || eq.data
    if (tiposServicio.value.length) form.value.tipo_servicio_id = tiposServicio.value[0].id
    if (personal.value.length) {
      form.value.abierto_por_id = personal.value[0].id
      form.value.autorizado_por_id = personal.value[0].id
    }
    await precargar()
  } catch (e) {
    console.error(e)
  }
})

async function precargar() {
  try {
    const { data } = await operacionesApi.precargar(form.value.grupo, form.value.turno)
    if (Array.isArray(data)) {
      form.value.movimientos = data.map((r) => ({
        personal_id: r.personal_id ?? '',
        equipos: r.equipamiento_id ? [r.equipamiento_id] : [],
        origen: r.origen || 'AFECTADO',
        motivo_excepcion: r.motivo_excepcion || '',
      }))
      form.value.movimientos.forEach((m) => cargarFichaFila(m, true))
    }
  } catch (e) {
    console.error(e)
  }
}

function quitarMovimiento(i) {
  form.value.movimientos.splice(i, 1)
}

async function guardar() {
  if (!form.value.abierto_por_id || !form.value.autorizado_por_id) {
    error.value = 'Seleccione quien abre y quien autoriza.'
    return
  }
  const movimientos = []
  for (const m of form.value.movimientos) {
    if (!Array.isArray(m.equipos) || !m.equipos.length) continue
    if (!m.personal_id) {
      error.value = 'Cada fila con equipos debe tener un portador.'
      return
    }
    for (const eid of m.equipos) {
      movimientos.push({
        personal_id: m.personal_id,
        equipamiento_id: eid,
        origen: m.origen,
        motivo_excepcion: m.motivo_excepcion || '',
      })
    }
  }
  if (!movimientos.length) {
    error.value = 'Agregue al menos un portador con equipos.'
    return
  }
  cargando.value = true
  error.value = ''
  try {
    const payload = { ...form.value, movimientos }
    if (!payload.fecha) payload.fecha = hoyLocal()
    await operacionesApi.abrirServicio(payload)
    volver()
  } catch (e) {
    error.value = (e.response?.data?.error || ['Error al abrir el servicio.']).join(' · ')
  } finally {
    cargando.value = false
  }
}
</script>