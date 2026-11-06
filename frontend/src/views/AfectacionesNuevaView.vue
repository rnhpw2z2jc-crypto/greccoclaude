<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Afectaciones
        </button>
        <div>
          <div class="t-kicker mb-1">Asignación de material</div>
          <h2 class="t-head">Nueva Afectación</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Datos de la afectación</div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <div class="xl:col-span-2">
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Efectivo</label>
          <select-busqueda
            v-model="form.personal_id"
            :options="opcionesPersonal"
            placeholder="Buscar efectivo (nombre, CIP, DNI)…"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Encargado de entrega</label>
          <select-busqueda
            v-model="form.encargado_id"
            :options="opcionesEncargados"
            placeholder="Seleccionar encargado…"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Autorizado por</label>
          <select-busqueda
            v-model="form.autorizado_por_id"
            :options="opcionesAutorizado"
            placeholder="Buscar autorizador…"
          />
        </div>
      </div>

      <div class="rounded-lg border border-tact-700 bg-tact-950/60 p-5 space-y-4">
        <div class="flex items-center justify-between">
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400">Equipamiento (disponible)</label>
          <span class="text-[11px] font-mono text-slate-500">{{ itemsActivos }} ítem(s)</span>
        </div>

        <div v-for="(item, idx) in form.items" :key="idx" class="space-y-3 rounded-lg border border-tact-800 bg-tact-950/80 p-4">
          <div>
            <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Ítem {{ idx + 1 }}</label>
            <select-busqueda
              v-model="item.equipamiento_id"
              :options="opcionesEquipos"
              placeholder="Buscar equipo (serie, modelo, marca)…"
            />
          </div>
          <div v-if="esPlaca(item.equipamiento_id)" class="space-y-3">
            <label class="block text-[10px] font-semibold uppercase tracking-widest text-sigarm-400 mb-1">Placa Balística — par (2/2)</label>
            <select-busqueda
              v-model="item.placa2_id"
              :options="opcionesPlacas"
              placeholder="Seleccionar la segunda placa del par…"
            />
          </div>
          <div class="flex items-center justify-end">
            <button
              v-if="form.items.length > 1"
              class="font-display uppercase tracking-widest text-[10px] font-bold text-rose-400 hover:text-rose-300 transition"
              @click="quitarItem(idx)"
            >
              Quitar ítem
            </button>
          </div>
        </div>

        <button
          class="w-full font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-dashed border-tact-600 text-sigarm-300 rounded-lg py-3 transition"
          @click="agregarItem"
        >
          ＋ AGREGAR OTRO EQUIPAMIENTO
        </button>
      </div>

      <div>
        <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
        <textarea v-model="form.observaciones" rows="3" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" placeholder="Ej.: falta tapa protectora de guardamano de fusil."></textarea>
      </div>

      <!-- Faltante / novedad: activa el control de regularización de 7 días -->
      <label
        class="flex items-start gap-3 rounded-lg border px-4 py-3 cursor-pointer transition"
        :class="form.registrar_novedad
          ? 'border-amber-500/50 bg-amber-500/10'
          : 'border-tact-700 bg-tact-950/40 hover:border-tact-600'"
      >
        <input
          v-model="form.registrar_novedad"
          type="checkbox"
          class="mt-0.5 w-4 h-4 accent-amber-500"
        />
        <span>
          <span class="block text-xs font-bold uppercase tracking-widest text-amber-300">
            Registrar como novedad / accesorio faltante
          </span>
          <span class="block text-[11px] text-slate-400 mt-0.5">
            Marca al efectivo en Novedades, inicia el cronómetro de regularización
            de 7 días y lo convoca al acta de compromiso.
          </span>
        </span>
      </label>

      <div class="flex justify-end gap-2 pt-2">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-4 py-2.5"
          @click="volver"
        >
          Cancelar
        </button>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-6 py-2.5 transition shadow-glow-sm"
          :disabled="cargando"
          @click="guardar"
        >
          {{ cargando ? 'Guardando…' : 'Guardar' }}
        </button>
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
const personal = ref([])
const disponibles = ref([])
const cargando = ref(false)
const error = ref('')

const form = ref({
  personal_id: '',
  autorizado_por_id: null,
  encargado_id: null,
  observaciones: '',
  registrar_novedad: false,
  items: [],
})

const AUTORIZADOR_CIP = '30890285'
const ENCARGADOS_CIP = ['31478548', '31457730', '31444673']

const opcionesPersonal = computed(() =>
  personal.value.map((p) => ({
    value: p.id,
    label: `${p.apellidos}, ${p.nombres} — CIP ${p.cip}${p.dni ? ` · DNI ${p.dni}` : ''}`,
  }))
)

const opcionesAutorizado = computed(() =>
  personal.value
    .filter((p) => p.cip === AUTORIZADOR_CIP)
    .map((p) => ({
      value: p.id,
      label: `${p.apellidos}, ${p.nombres} — CIP ${p.cip}`,
    }))
)

const opcionesEncargados = computed(() =>
  personal.value
    .filter((p) => ENCARGADOS_CIP.includes(p.cip))
    .map((p) => ({
      value: p.id,
      label: `${p.apellidos}, ${p.nombres} — CIP ${p.cip}`,
    }))
)

const opcionesEquipos = computed(() =>
  disponibles.value.map((e) => ({
    value: e.id,
    label: `${e.tipo_nombre || ''} · ${e.modelo || ''}${e.marca ? ` · Marca ${e.marca}` : ''}${e.numero_serie ? ` · S/N ${e.numero_serie}` : ''}`,
  }))
)

const opcionesPlacas = computed(() =>
  disponibles.value
    .filter((e) => (e.tipo_nombre || '').toUpperCase().includes('PLACA'))
    .map((e) => ({
      value: e.id,
      label: `${e.modelo || ''}${e.marca ? ` · Marca ${e.marca}` : ''}${e.numero_serie ? ` · S/N ${e.numero_serie}` : ''}`,
    }))
)

const itemsActivos = computed(() => {
  let n = 0
  for (const item of form.value.items) {
    if (item.equipamiento_id) n += 1
    if (esPlaca(item.equipamiento_id) && item.placa2_id) n += 1
  }
  return n
})

function esPlaca(equipamientoId) {
  const e = disponibles.value.find((x) => x.id === equipamientoId)
  return Boolean(e && (e.tipo_nombre || '').toUpperCase().includes('PLACA'))
}

function agregarItem() {
  form.value.items.push({ equipamiento_id: '', placa2_id: null })
}

function quitarItem(idx) {
  form.value.items.splice(idx, 1)
}

function volver() {
  router.push('/afectaciones')
}

onMounted(async () => {
  try {
    const [pe, dis] = await Promise.all([
      cargarTodo('/personal/personal/'),
      http.get('/armamento/equipamiento/disponibles/'),
    ])
    personal.value = pe
    disponibles.value = dis.data.results || dis.data
    // Si venimos de la ficha de un efectivo (`?personal_id=`), lo preseleccionamos.
    const preseleccionado = Number(route.query.personal_id) || null
    const existe = preseleccionado && personal.value.some((p) => p.id === preseleccionado)
    form.value = {
      personal_id: existe ? preseleccionado : personal.value[0]?.id || '',
      autorizado_por_id: opcionesAutorizado.value[0]?.value || null,
      encargado_id: opcionesEncargados.value[0]?.value || null,
      observaciones: '',
      items: [{ equipamiento_id: '', placa2_id: null }],
    }
  } catch (e) {
    error.value = 'No se pudo cargar los datos del formulario.'
  }
})

async function guardar() {
  cargando.value = true
  error.value = ''
  const items = []
  for (const item of form.value.items) {
    if (item.equipamiento_id) items.push({ equipamiento_id: item.equipamiento_id, cantidad: 1 })
    if (esPlaca(item.equipamiento_id) && item.placa2_id) items.push({ equipamiento_id: item.placa2_id, cantidad: 1 })
  }
  if (!items.length) {
    error.value = 'Seleccione al menos un equipamiento.'
    cargando.value = false
    return
  }
  const payload = {
    personal_id: form.value.personal_id,
    autorizado_por_id: form.value.autorizado_por_id,
    encargado_id: form.value.encargado_id,
    observaciones: form.value.observaciones,
    registrar_novedad: form.value.registrar_novedad,
    items,
  }
  try {
    await http.post('/afectaciones/afectaciones/afectar-kit/', payload)
    volver()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al guardar.'
  } finally {
    cargando.value = false
  }
}
</script>