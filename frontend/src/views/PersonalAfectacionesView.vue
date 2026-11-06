<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Personal
        </button>
        <div>
          <div class="t-kicker mb-1">Material afectado</div>
          <h2 class="t-head">
            {{ efectivo ? `${efectivo.apellidos}, ${efectivo.nombres}` : 'Ficha de afectaciones' }}
          </h2>
          <div v-if="efectivo" class="font-mono text-xs text-slate-500 mt-1">
            CIP {{ efectivo.cip }}<span v-if="efectivo.dni"> · DNI {{ efectivo.dni }}</span>
            <span v-if="efectivo.grado_nombre"> · {{ efectivo.grado_nombre }}</span>
          </div>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <button
          class="font-display uppercase tracking-widest text-[10px] font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-3 py-2 transition"
          title="Ficha de cargo / Acta (PDF)"
          @click="verActa"
        >
          Acta PDF
        </button>
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-3 py-2 transition"
          @click="agregarMaterial"
        >
          + Agregar material
        </button>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>
    <div v-if="aviso" class="border border-emerald-500/40 bg-emerald-500/10 text-emerald-300 text-sm rounded-lg px-4 py-3">{{ aviso }}</div>

    <!-- Filtros de estado -->
    <div class="flex flex-wrap items-center gap-2">
      <button
        v-for="f in filtros"
        :key="f.value"
        class="font-display uppercase tracking-widest text-[10px] font-bold rounded-lg px-3 py-2 border transition"
        :class="filtro === f.value
          ? 'bg-sigarm-600 border-sigarm-500 text-tact-950'
          : 'bg-tact-800 border-tact-600 text-slate-300 hover:bg-tact-700'"
        @click="cambiarFiltro(f.value)"
      >
        {{ f.label }}
        <span class="ml-1 font-mono opacity-70">{{ conteo(f.value) }}</span>
      </button>
    </div>

    <!-- Tabla de afectaciones -->
    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-tact-950/60 border-b border-tact-700 text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">
              <th class="py-3 px-5">Equipamiento</th>
              <th class="py-3 px-5">Cantidad</th>
              <th class="py-3 px-5">Estado</th>
              <th class="py-3 px-5">Afectado el</th>
              <th class="py-3 px-5">Responsables</th>
              <th class="py-3 px-5">Observaciones</th>
              <th class="py-3 px-5 text-right">Acciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in filtradas" :key="a.id" class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0">
              <td class="py-3 px-5">
                <div class="text-sm font-medium text-slate-100">{{ a.equipamiento_descripcion }}</div>
                <div class="font-mono text-xs text-slate-500">
                  <span v-if="a.equipamiento_tipo">{{ a.equipamiento_tipo }} · </span>
                  <span v-if="a.equipamiento_numero_serie">S/N {{ a.equipamiento_numero_serie }}</span>
                  <span v-else-if="a.lote_codigo">Lote {{ a.lote_codigo }}</span>
                  <span v-else>lote sin serie</span>
                </div>
              </td>
              <td class="py-3 px-5 text-sm font-mono text-slate-300">{{ a.cantidad }}</td>
              <td class="py-3 px-5">
                <span
                  class="text-[10px] font-bold uppercase tracking-widest rounded px-2 py-1"
                  :class="colorEstado(a.estado)"
                >
                  {{ a.estado_label || a.estado }}
                </span>
                <div v-if="a.estado === 'DEVUELTA' && a.estado_devolucion_label" class="text-[10px] text-slate-500 mt-1">
                  {{ a.estado_devolucion_label }}
                </div>
              </td>
              <td class="py-3 px-5 text-sm font-mono text-slate-400">{{ fecha(a.fecha_afectacion) }}</td>
              <td class="py-3 px-5 text-xs text-slate-400">
                <div v-if="a.autorizado_por_cip">Aut.: CIP {{ a.autorizado_por_cip }}</div>
                <div v-if="a.encargado_cip">Enc.: CIP {{ a.encargado_cip }}</div>
                <span v-if="!a.autorizado_por_cip && !a.encargado_cip">—</span>
              </td>
              <td class="py-3 px-5 text-xs text-slate-400 max-w-[220px]">{{ a.observaciones || '—' }}</td>
              <td class="py-3 px-5 text-right whitespace-nowrap">
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-sky-600/20 border border-sky-500/40 text-sky-400 hover:bg-sky-600 hover:text-white rounded px-3 py-1.5 mr-2 transition"
                  @click="abrirEditar(a)"
                >
                  Editar
                </button>
                <button
                  v-if="a.estado === 'ACTIVA'"
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-emerald-600/20 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-600 hover:text-white rounded px-3 py-1.5 mr-2 transition"
                  @click="abrirDevolver(a)"
                >
                  Devolver
                </button>
                <button
                  class="font-display uppercase tracking-widest text-[10px] font-bold bg-rose-600/20 border border-rose-500/40 text-rose-300 hover:bg-rose-600 hover:text-white rounded px-3 py-1.5 transition"
                  @click="abrirEliminar(a)"
                >
                  Eliminar
                </button>
              </td>
            </tr>
            <tr v-if="!filtradas.length && !cargando">
              <td colspan="7" class="py-10 text-center text-slate-500 font-mono text-sm">
                {{ filtro === 'TODOS' ? 'SIN AFECTACIONES REGISTRADAS' : 'SIN RESULTADOS PARA ESTE ESTADO' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Modal Editar -->
    <div v-if="editando" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-lg shadow-glow">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-sigarm-500 to-transparent"></div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">Editar afectación</h3>
          <button class="text-slate-500 hover:text-white" @click="editando = null">✕</button>
        </div>
        <div class="p-6 space-y-4">
          <div class="rounded-lg border border-tact-700 bg-tact-950/60 px-4 py-3 text-sm">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Equipamiento (inmutable)</div>
            <span class="text-sigarm-400 font-semibold">{{ editando.equipamiento_descripcion }}</span>
          </div>

          <div v-if="!esHistorica(editando)" class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Efectivo</label>
              <select-busqueda v-model="formEdit.personal_id" :options="opcionesPersonal" placeholder="Buscar efectivo…" />
            </div>
            <div v-if="!tieneSerie(editando)">
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">
                Cantidad
                <span v-if="editando.stock_disponible !== null" class="normal-case text-slate-500">(disponible: {{ editando.stock_disponible }})</span>
              </label>
              <input
                v-model.number="formEdit.cantidad"
                type="number"
                min="1"
                class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500"
              />
            </div>
          </div>
          <p v-else class="text-xs text-amber-300/80">
            Esta afectación ya fue devuelta o marcada como extraviada: solo se pueden ajustar las observaciones.
          </p>

          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
            <textarea v-model="formEdit.observaciones" rows="3" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500"></textarea>
          </div>

          <div class="flex justify-end gap-2 pt-1">
            <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-4 py-2.5" @click="editando = null">Cancelar</button>
            <button class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-6 py-2.5 transition" :disabled="cargando" @click="guardarEdicion">
              {{ cargando ? 'Guardando…' : 'Guardar' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Modal Devolver -->
    <div v-if="devolviendo" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-md shadow-glow">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-emerald-500 to-transparent"></div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">Devolver material</h3>
          <button class="text-slate-500 hover:text-white" @click="devolviendo = null">✕</button>
        </div>
        <div class="p-6 space-y-4">
          <div class="rounded-lg border border-tact-700 bg-tact-950/60 px-4 py-3 text-sm">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Equipamiento</div>
            <span class="text-sigarm-400 font-semibold">{{ devolviendo.equipamiento_descripcion }}</span>
            <span class="text-slate-400"> · {{ devolviendo.cantidad }} unidad(es)</span>
          </div>
          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Estado de devolución</label>
            <select v-model="formDevolver.estado_devolucion" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
              <option value="BUEN_ESTADO">Buen estado</option>
              <option value="DANADO">Dañado / Requiere mantenimiento</option>
              <option value="EXTRAVIADO">Extraviado</option>
            </select>
          </div>
          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
            <textarea v-model="formDevolver.observaciones" rows="2" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500"></textarea>
          </div>
          <div class="flex justify-end gap-2 pt-1">
            <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-4 py-2.5" @click="devolviendo = null">Cancelar</button>
            <button class="font-display uppercase tracking-widest text-sm font-bold bg-emerald-600 hover:bg-emerald-500 text-tact-950 rounded-lg px-6 py-2.5 transition" :disabled="cargando" @click="confirmarDevolver">
              {{ cargando ? 'Procesando…' : 'Devolver' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Modal Eliminar -->
    <div v-if="eliminando" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-md shadow-glow">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-rose-500 to-transparent"></div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">Eliminar afectación</h3>
          <button class="text-slate-500 hover:text-white" @click="eliminando = null">✕</button>
        </div>
        <div class="p-6 space-y-4">
          <p class="text-sm text-slate-300">
            Se eliminará la afectación de
            <span class="text-sigarm-400 font-semibold">{{ eliminando.equipamiento_descripcion }}</span>
            <span v-if="eliminando.estado === 'ACTIVA'" class="block mt-1 text-amber-300/90">
              Como está ACTIVA, el equipamiento volverá a quedar disponible.
            </span>
          </p>
          <div class="flex justify-end gap-2 pt-1">
            <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-4 py-2.5" @click="eliminando = null">Cancelar</button>
            <button class="font-display uppercase tracking-widest text-sm font-bold bg-rose-600 hover:bg-rose-500 text-white rounded-lg px-6 py-2.5 transition" :disabled="cargando" @click="confirmarEliminar">
              {{ cargando ? 'Eliminando…' : 'Eliminar' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'
import SelectBusqueda from '../components/SelectBusqueda.vue'

const route = useRoute()
const router = useRouter()

const efectivo = ref(null)
const afectaciones = ref([])
const personal = ref([])
const cargando = ref(false)
const error = ref('')
const aviso = ref('')

const filtro = ref('ACTIVA')
const editando = ref(null)
const devolviendo = ref(null)
const eliminando = ref(null)
const formEdit = ref({ personal_id: '', cantidad: 1, observaciones: '' })
const formDevolver = ref({ estado_devolucion: 'BUEN_ESTADO', observaciones: '' })

const filtros = [
  { value: 'ACTIVA', label: 'Activas' },
  { value: 'TODOS', label: 'Todas' },
  { value: 'DEVUELTA', label: 'Devueltas' },
  { value: 'EXTRAVIADA', label: 'Extraviadas' },
]

const opcionesPersonal = computed(() =>
  personal.value.map((p) => ({
    value: p.id,
    label: `${p.apellidos}, ${p.nombres} — CIP ${p.cip}${p.dni ? ` · DNI ${p.dni}` : ''}`,
  }))
)

const filtradas = computed(() => afectaciones.value)

function conteo(valor) {
  if (valor === 'TODOS') return afectaciones.value.length
  return afectaciones.value.filter((a) => a.estado === valor).length
}

function tieneSerie(a) {
  return Boolean(a && a.equipamiento_numero_serie)
}

function esHistorica(a) {
  return Boolean(a && a.estado !== 'ACTIVA')
}

function colorEstado(estado) {
  return {
    ACTIVA: 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40',
    DEVUELTA: 'bg-slate-500/15 text-slate-300 border border-slate-500/40',
    EXTRAVIADA: 'bg-rose-500/15 text-rose-300 border border-rose-500/40',
  }[estado] || 'bg-tact-800 text-slate-300 border border-tact-600'
}

function fecha(valor) {
  if (!valor) return '—'
  return new Date(valor).toLocaleDateString('es-PE', { year: 'numeric', month: '2-digit', day: '2-digit' })
}

function volver() {
  router.push('/personal')
}

function agregarMaterial() {
  router.push({ path: '/afectaciones/nueva', query: { personal_id: route.params.id } })
}

function verActa() {
  window.open(`/api/afectaciones/afectaciones/ficha-cargo/${route.params.id}/pdf/`, '_blank')
}

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    const params = filtro.value === 'TODOS' ? { estado: 'TODOS' } : { estado: filtro.value }
    const { data } = await http.get(`/afectaciones/afectaciones/por-personal/${route.params.id}/`, { params })
    afectaciones.value = data.results || data
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'No se pudieron cargar las afectaciones.'
    afectaciones.value = []
  } finally {
    cargando.value = false
  }
}

function cambiarFiltro(valor) {
  filtro.value = valor
  cargar()
}

function abrirEditar(a) {
  aviso.value = ''
  editando.value = a
  formEdit.value = {
    personal_id: a.personal || '',
    cantidad: a.cantidad || 1,
    observaciones: a.observaciones || '',
  }
}

async function guardarEdicion() {
  cargando.value = true
  error.value = ''
  try {
    const payload = { observaciones: formEdit.value.observaciones }
    if (!esHistorica(editando.value)) {
      payload.personal_id = formEdit.value.personal_id
      if (!tieneSerie(editando.value)) payload.cantidad = formEdit.value.cantidad
    }
    await http.patch(`/afectaciones/afectaciones/${editando.value.id}/actualizar/`, payload)
    editando.value = null
    aviso.value = 'Afectación actualizada.'
    await cargar()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al guardar.'
  } finally {
    cargando.value = false
  }
}

function abrirDevolver(a) {
  aviso.value = ''
  devolviendo.value = a
  formDevolver.value = { estado_devolucion: 'BUEN_ESTADO', observaciones: '' }
}

async function confirmarDevolver() {
  cargando.value = true
  error.value = ''
  try {
    await http.post(`/afectaciones/afectaciones/${devolviendo.value.id}/devolver/`, formDevolver.value)
    devolviendo.value = null
    aviso.value = 'Devolución procesada.'
    await cargar()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al procesar la devolución.'
  } finally {
    cargando.value = false
  }
}

function abrirEliminar(a) {
  aviso.value = ''
  eliminando.value = a
}

async function confirmarEliminar() {
  cargando.value = true
  error.value = ''
  try {
    await http.delete(`/afectaciones/afectaciones/${eliminando.value.id}/eliminar/`)
    eliminando.value = null
    aviso.value = 'Afectación eliminada.'
    await cargar()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al eliminar.'
  } finally {
    cargando.value = false
  }
}

onMounted(async () => {
  try {
    const [det, pe] = await Promise.all([
      http.get(`/personal/personal/${route.params.id}/`),
      cargarTodo('/personal/personal/'),
    ])
    efectivo.value = det.data
    personal.value = pe
  } catch (e) {
    // El detalle es opcional; la tabla igual puede mostrarse con el CIP.
    console.error(e)
  }
  await cargar()
})
</script>
