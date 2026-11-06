<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Internamientos
        </button>
        <div>
          <div class="t-kicker mb-1">Módulo de Operaciones</div>
          <h2 class="t-head">Registrar Internamiento</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Datos del internamiento</div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <div class="xl:col-span-2">
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Equipamiento</label>
          <select v-model="form.equipamiento_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option v-for="e in equipos" :key="e.id" :value="e.id">{{ e.tipo_nombre }} · {{ e.modelo }}<template v-if="e.numero_serie"> · S/N {{ e.numero_serie }}</template></option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Tipo</label>
          <select v-model="form.tipo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option v-for="t in TIPOS_INTERNAMIENTO" :key="t.value" :value="t.value">{{ t.label }}</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Origen</label>
          <select v-model="form.origen_internamiento" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option value="SERVICIO_DIARIO">Servicio diario</option>
            <option value="COMISION">Comisión</option>
            <option value="NOVEDAD_ADMIN">Novedad administrativa</option>
            <option value="MANTENIMIENTO">Mantenimiento</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Responsable recepción</label>
          <select v-model="form.responsable_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option v-for="p in personal" :key="p.id" :value="p.id">{{ p.apellidos }}, {{ p.nombres }}</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Fecha ingreso</label>
          <input v-model="form.fecha_ingreso" type="date" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Egreso previsto</label>
          <input v-model="form.fecha_egreso_prevista" type="date" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Documento sustento</label>
          <input v-model="form.documento_sustento" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div class="xl:col-span-2">
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Motivo</label>
          <textarea v-model="form.motivo" rows="3" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500" />
        </div>
      </div>
    </div>

    <!-- ── Faltantes detectados en la revisión del equipo ── -->
    <div class="bg-tact-900/90 border rounded-2xl shadow-glow overflow-hidden" :class="conFaltantes ? 'border-amber-500/50' : 'border-tact-700'">
      <button
        type="button"
        class="w-full flex items-center justify-between gap-4 px-6 py-4 text-left hover:bg-tact-800/40 transition"
        @click="toggleFaltantes"
      >
        <div class="flex items-center gap-3">
          <span
            class="w-9 h-9 rounded-lg flex items-center justify-center border text-xs font-bold shrink-0"
            :class="conFaltantes ? 'bg-amber-500/15 border-amber-500/50 text-amber-300' : 'bg-tact-950 border-tact-700 text-slate-400'"
          >
            {{ conFaltantes ? faltantesValidos.length : '!' }}
          </span>
          <div>
            <div class="t-kicker mb-0.5">Revisión del equipo</div>
            <h3 class="text-sm font-bold text-slate-200">Faltantes detectados</h3>
          </div>
        </div>
        <span class="text-slate-500 text-xs shrink-0">{{ abiertoFaltantes ? 'Ocultar ▲' : 'Registrar ▼' }}</span>
      </button>

      <div v-if="abiertoFaltantes" class="border-t border-tact-700 p-6 space-y-4">
        <p class="text-xs text-slate-400 leading-relaxed">
          Registra lo que no corresponde al internar: munición que no se recibe, accesorios faltantes o
          un accesorio que <span class="text-slate-300">no es el establecido</span> para ese equipo.
        </p>

        <div
          v-if="conFaltantes && !portadorActual"
          class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-xs rounded-lg px-4 py-3"
        >
          El equipo seleccionado no tiene una afectación activa, así que no hay un efectivo responsable
          al cual cargarle el faltante. Elige otro equipo o registra el internamiento sin novedades.
        </div>

        <div
          v-else-if="conFaltantes && portadorActual"
          class="border border-sigarm-500/40 bg-sigarm-500/10 text-slate-300 text-xs rounded-lg px-4 py-3"
        >
          El faltante se le cargará a
          <span class="font-bold text-sigarm-300">{{ portadorActual.cip }} · {{ portadorActual.apellidos }}, {{ portadorActual.nombres }}</span>
          y se le inicia su plazo de regularización de 7 días.
        </div>

        <div v-for="(f, i) in form.novedades" :key="i" class="grid grid-cols-1 md:grid-cols-12 gap-3 items-start">
          <div class="md:col-span-4">
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Tipo de faltante</label>
            <select v-model="f.tipo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
              <option v-for="t in TIPOS_FALTANTE" :key="t.value" :value="t.value">{{ t.label }}</option>
            </select>
          </div>
          <div class="md:col-span-5">
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Descripción</label>
            <input
              v-model="f.descripcion"
              placeholder="Ej. 2 cargadores de cargador / Tapa de guardamano recibida que no corresponde"
              class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500"
            />
          </div>
          <div class="md:col-span-2">
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Cant.</label>
            <input
              v-model.number="f.cantidad"
              type="number"
              min="1"
              class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500"
            />
          </div>
          <div class="md:col-span-1 flex md:pt-6">
            <button
              type="button"
              title="Quitar este faltante"
              class="w-full rounded-lg border border-tact-600 bg-tact-950 hover:bg-rose-500/20 hover:border-rose-500/50 text-slate-400 hover:text-rose-300 px-2 py-2 text-sm transition"
              :disabled="form.novedades.length === 1"
              @click="quitarFaltante(i)"
            >
              ×
            </button>
          </div>
        </div>

        <button
          type="button"
          class="font-display uppercase tracking-widest text-[11px] font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-3 py-2 transition"
          @click="agregarFaltante"
        >
          + Agregar otro faltante
        </button>

        <p v-if="faltantesValidos.length" class="text-[11px] text-amber-300/90">
          Se registrarán {{ faltantesValidos.length }} novedad(es) al momento de confirmar el internamiento.
        </p>
      </div>
    </div>

    <div class="flex justify-end gap-2">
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
        {{ cargando ? 'Registrando…' : 'Registrar Internamiento' }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { cargarTodo } from '../api/http'
import operacionesApi from '../api/operaciones'

const router = useRouter()
const equipos = ref([])
const personal = ref([])
const cargando = ref(false)
const error = ref('')

// Aficción activa por equipo: de ahí sale a quién se le atribuye cada faltante.
const afectaciones = ref([])

// ── Catálogos (espejan las choices del backend) ──
const TIPOS_INTERNAMIENTO = [
  { value: 'DEVOLUCION_SERVICIO', label: 'Devolución de servicio' },
  { value: 'DEVOLUCION_COMISION', label: 'Devolución de comisión' },
  { value: 'INGRESO_TALLER', label: 'Ingreso a taller' },
  { value: 'MANTENIMIENTO', label: 'Mantenimiento' },
  { value: 'CUSTODIA_JUDICIAL', label: 'Custodia judicial' },
  { value: 'INCAUTACION', label: 'Incautación' },
  { value: 'BAJA_TEMPORAL', label: 'Baja temporal' },
]

const TIPOS_FALTANTE = [
  { value: 'MUNICION', label: 'Munición que no se recibe' },
  { value: 'ACCESORIO', label: 'Accesorio faltante' },
  { value: 'ACCESORIO_DISTINTO', label: 'Accesorio distinto al establecido' },
  { value: 'EQUIPO', label: 'Equipo incompleto' },
  { value: 'DOCUMENTACION', label: 'Documentación' },
  { value: 'ESTADO_MAL', label: 'Mal estado / defecto' },
  { value: 'OTRO', label: 'Otro' },
]

const abiertoFaltantes = ref(false)
const conFaltantes = ref(false)

const nuevoFaltante = () => ({ tipo: 'MUNICION', descripcion: '', cantidad: 1, observaciones: '' })

const form = ref({
  equipamiento_id: '', tipo: 'DEVOLUCION_SERVICIO', origen_internamiento: 'SERVICIO_DIARIO',
  motivo: '', responsable_id: '', fecha_ingreso: '', fecha_egreso_prevista: '',
  documento_sustento: '', novedades: [nuevoFaltante()],
})

const toggleFaltantes = () => {
  abiertoFaltantes.value = !abiertoFaltantes.value
  conFaltantes.value = abiertoFaltantes.value
}

const agregarFaltante = () => form.value.novedades.push(nuevoFaltante())
const quitarFaltante = (i) => form.value.novedades.splice(i, 1)

// Solo se envían las filas con descripción: las vacías son un hueco para agregar otra.
const faltantesValidos = computed(() =>
  form.value.novedades.filter((f) => (f.descripcion || '').trim())
)

// Persona a la que se le cargará el faltante del equipo elegido.
const portadorActual = computed(() => {
  const id = Number(form.value.equipamiento_id)
  if (!id) return null
  const af = afectaciones.value.find((a) => a.equipamiento === id && a.estado === 'ACTIVA')
  if (!af) return null
  return personal.value.find((p) => p.id === af.personal) || null
})

const hoyLocal = () => new Date().toISOString().slice(0, 10)

function volver() {
  router.push('/operaciones/internamientos')
}

onMounted(async () => {
  try {
    // `cargarTodo` recorre todas las páginas: pedir page_size=1000 dejaba fuera
    // del selector 961 de los 1961 equipos del inventario.
    const [eq, pe, af] = await Promise.all([
      cargarTodo('/armamento/equipamiento/'),
      cargarTodo('/personal/personal/'),
      cargarTodo('/afectaciones/afectaciones/'),
    ])
    equipos.value = eq
    personal.value = pe
    afectaciones.value = af
    form.value = {
      equipamiento_id: '', tipo: 'DEVOLUCION_SERVICIO', origen_internamiento: 'SERVICIO_DIARIO',
      motivo: '', responsable_id: personal.value[0]?.id || '', fecha_ingreso: hoyLocal(),
      fecha_egreso_prevista: '', documento_sustento: '',
      novedades: [nuevoFaltante()],
    }
  } catch (e) {
    error.value = (e.response?.data?.error || ['No se pudo cargar los datos del formulario.']).join(' · ')
  }
})

async function guardar() {
  cargando.value = true
  error.value = ''
  try {
    const payload = { ...form.value }
    payload.equipamiento_id = Number(payload.equipamiento_id)
    payload.responsable_id = Number(payload.responsable_id)
    if (!payload.fecha_ingreso) payload.fecha_ingreso = hoyLocal()
    // DRF no acepta '' en un DateField: las fechas sin usar van como null.
    if (!payload.fecha_egreso_prevista) payload.fecha_egreso_prevista = null
    // Solo las novedades realmente descritas.
    payload.novedades = faltantesValidos.value.map((f) => ({
      tipo: f.tipo,
      descripcion: (f.descripcion || '').trim(),
      cantidad: Math.max(1, Number(f.cantidad) || 1),
      observaciones: f.observaciones || '',
    }))
    await operacionesApi.registrarInternamiento(payload)
    volver()
  } catch (e) {
    const d = e.response?.data
    error.value = (d?.error ? d.error.join(' · ') : (d?.motivo || 'Error al registrar el internamiento.'))
  } finally {
    cargando.value = false
  }
}
</script>
