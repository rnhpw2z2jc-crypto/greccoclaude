<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Bajas
        </button>
        <div>
          <div class="t-kicker mb-1">Control de bajas</div>
          <h2 class="t-head">Nueva Baja de Personal</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3 whitespace-pre-line">{{ error }}</div>

    <!-- Motivo y documento sustentatorio -->
    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-5">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">
        Motivo y documento sustentatorio
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Motivo de la baja *</label>
          <select v-model="form.motivo_tipo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option value="CAMBIO_UNIDAD">Cambio de unidad</option>
            <option value="PASE">Pase a otra unidad</option>
            <option value="CESE">Cese institucional</option>
            <option value="JUBILACION">Jubilación / Retiro</option>
            <option value="FALLECIMIENTO">Fallecimiento</option>
            <option value="OTRO">Otro motivo</option>
          </select>
        </div>
        <div v-if="requiereUnidad">
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Unidad destino *</label>
          <input v-model="form.unidad_destino" placeholder="Ej: UNIDAD X" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Tipo de documento *</label>
          <select v-model="form.documento_tipo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option value="ACTA">Acta</option>
            <option value="RESOLUCION">Resolución</option>
            <option value="ORDEN">Orden</option>
            <option value="OFICIO">Oficio</option>
            <option value="GUIA">Guía de remisión</option>
            <option value="OTRO">Otro</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">N° de documento *</label>
          <input v-model="form.documento_numero" placeholder="Ej: ACTA-2026-0004" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 font-mono placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Fecha del documento *</label>
          <input v-model="form.documento_fecha" type="date" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Referencia / ubicación</label>
          <input v-model="form.documento_referencia" placeholder="Carpeta, folio o enlace" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
        </div>
      </div>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Motivo *</label>
          <textarea
            v-model="form.motivo"
            rows="3"
            placeholder="Ej: Cambio de unidad del efectivo por orden superior."
            class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500"
          ></textarea>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
          <textarea
            v-model="form.observaciones"
            rows="3"
            placeholder="Detalle adicional del retiro (opcional)."
            class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500"
          ></textarea>
        </div>
      </div>
    </div>

    <!-- Selección de personal -->
    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-4">
      <div class="flex items-center justify-between gap-3 flex-wrap border-b border-tact-700 pb-3">
        <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Efectivos que salen del sistema</div>
        <span class="text-xs font-mono text-slate-500">{{ seleccionados.length }} seleccionado(s)</span>
      </div>

      <p class="text-xs text-slate-500">
        Solo se pueden retirar efectivos sin equipos en custodia ni en servicio: si tienen
        afectaciones activas deben devolverse primero al almacén. Los efectivos con
        novedad pendiente se pueden retirar, pero la novedad queda registrada en el historial.
      </p>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <!-- Buscador -->
        <div class="space-y-2">
          <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500">Buscar efectivo</label>
          <input
            v-model="busqueda"
            type="search"
            placeholder="CIP, DNI, nombres, apellidos…"
            class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500"
          />
          <div class="max-h-72 overflow-y-auto rounded-lg border border-tact-700 divide-y divide-tact-800">
            <div v-if="cargandoPersonal" class="p-4 text-center text-xs font-mono text-slate-500">CARGANDO PERSONAL…</div>
            <div v-else-if="!disponibles.length" class="p-4 text-center text-xs font-mono text-slate-500">SIN EFECTIVOS DISPONIBLES PARA BAJA</div>
            <button
              v-for="p in disponibles"
              :key="p.id"
              class="w-full text-left px-3 py-2 hover:bg-tact-800/60 transition flex items-center justify-between gap-3"
              :class="p.puede_retirarse ? '' : 'opacity-50 cursor-not-allowed'"
              :disabled="!p.puede_retirarse"
              @click="agregar(p)"
            >
              <span class="min-w-0">
                <span class="block text-xs font-semibold uppercase tracking-wider text-sigarm-400">{{ p.cip }}</span>
                <span class="block text-sm text-slate-200 truncate">{{ p.apellidos }}, {{ p.nombres }}</span>
                <span class="block text-[11px] font-mono text-slate-500">
                  {{ p.grado_nombre }} · {{ p.categoria_nombre }}
                  <template v-if="p.tiene_novedad_pendiente"> · <span class="text-amber-400">novedad pendiente</span></template>
                  <template v-if="p.afectaciones_activas"> · <span class="text-rose-400">{{ p.afectaciones_activas }} afectación(es)</span></template>
                  <template v-if="p.equipo_en_servicio"> · <span class="text-rose-400">en servicio</span></template>
                </span>
              </span>
              <span class="text-emerald-400 text-xs font-bold shrink-0" v-if="p.puede_retirarse">＋</span>
            </button>
          </div>
        </div>

        <!-- Seleccionados -->
        <div class="space-y-2">
          <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500">Efectivos seleccionados</label>
          <div class="rounded-lg border border-tact-700 overflow-x-auto">
            <table class="w-full text-left">
              <thead>
                <tr class="border-b border-tact-700 text-[10px] uppercase tracking-widest text-slate-500">
                  <th class="py-2 px-3">Efectivo</th>
                  <th class="py-2 px-3">Observación</th>
                  <th class="py-2 px-3"></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in seleccionados" :key="s.id" class="border-b border-tact-800 last:border-b-0">
                  <td class="py-2 px-3">
                    <div class="text-xs font-semibold text-sigarm-400">{{ s.cip }}</div>
                    <div class="text-xs text-slate-200">{{ s.apellidos }}, {{ s.nombres }}</div>
                    <div class="text-[10px] font-mono text-slate-500">{{ s.grado_nombre }}</div>
                  </td>
                  <td class="py-2 px-3">
                    <input v-model="s.observacion" placeholder="Obs. (opcional)" class="w-full rounded bg-tact-950 border border-tact-700 px-2 py-1 text-xs text-slate-100 focus:outline-none focus:border-sigarm-500" />
                  </td>
                  <td class="py-2 px-3 text-right">
                    <button class="text-rose-400 hover:text-rose-300 text-xs font-bold" @click="quitar(s.id)">✕</button>
                  </td>
                </tr>
                <tr v-if="!seleccionados.length">
                  <td colspan="3" class="py-6 text-center text-xs font-mono text-slate-500">AGREGUE EFECTIVOS DESDE EL BUSCADOR</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Acciones -->
    <div class="flex justify-end gap-2">
      <button
        class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-4 py-2.5"
        @click="volver"
      >
        Cancelar
      </button>
      <button
        class="font-display uppercase tracking-widest text-sm font-bold rounded-lg px-6 py-2.5 transition shadow-glow-sm disabled:opacity-50 bg-rose-600 hover:bg-rose-500 text-white"
        :disabled="guardando"
        @click="guardar"
      >
        {{ guardando ? 'Registrando…' : 'Registrar Baja' }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'

const router = useRouter()
const route = useRoute()

const personal = ref([])
const cargandoPersonal = ref(false)
const busqueda = ref('')
const guardando = ref(false)
const error = ref('')

const form = ref({
  motivo_tipo: 'CAMBIO_UNIDAD',
  unidad_destino: '',
  documento_tipo: 'ACTA',
  documento_numero: '',
  documento_fecha: hoyLocal(),
  documento_referencia: '',
  motivo: '',
  observaciones: '',
})

function hoyLocal() {
  const d = new Date()
  const offset = d.getTimezoneOffset()
  return new Date(d.getTime() - offset * 60000).toISOString().slice(0, 10)
}

const seleccionados = ref([])

const requiereUnidad = computed(() =>
  ['CAMBIO_UNIDAD', 'PASE'].includes(form.value.motivo_tipo)
)

const disponibles = computed(() => {
  const texto = busqueda.value.trim().toLowerCase()
  const ya = new Set(seleccionados.value.map((s) => s.id))
  return personal.value
    .filter((p) => !ya.has(p.id))
    .filter((p) => {
      if (!texto) return true
      return [
        p.cip, p.dni, p.nombres, p.apellidos, p.grado_nombre, p.categoria_nombre,
      ].some((v) => (v || '').toLowerCase().includes(texto))
    })
    .slice(0, 100)
})

function agregar(p) {
  if (!p.puede_retirarse) return
  seleccionados.value.push({
    id: p.id,
    cip: p.cip,
    nombres: p.nombres,
    apellidos: p.apellidos,
    grado_nombre: p.grado_nombre,
    observacion: '',
  })
}

function quitar(id) {
  seleccionados.value = seleccionados.value.filter((s) => s.id !== id)
}

function mensajeError(e) {
  const data = e?.response?.data
  if (!data) return 'No se pudo registrar la baja.'
  if (typeof data === 'string') return data
  if (data.error) return Array.isArray(data.error) ? data.error.join('\n') : String(data.error)
  if (data.detail) return data.detail
  const partes = []
  for (const [campo, valor] of Object.entries(data)) {
    const texto = Array.isArray(valor) ? valor.join(' ') : String(valor)
    partes.push(`${campo}: ${texto}`)
  }
  return partes.join('\n') || 'No se pudo registrar la baja.'
}

async function guardar() {
  guardando.value = true
  error.value = ''
  try {
    if (!form.value.motivo.trim()) throw new Error('El motivo de la baja es obligatorio.')
    if (!form.value.documento_numero.trim()) throw new Error('El número del documento es obligatorio.')
    if (!form.value.documento_fecha) throw new Error('La fecha del documento es obligatoria.')
    if (requiereUnidad.value && !form.value.unidad_destino.trim()) throw new Error('Indique la unidad destino.')
    if (!seleccionados.value.length) throw new Error('Seleccione al menos un efectivo para dar de baja.')

    const payload = {
      motivo_tipo: form.value.motivo_tipo,
      unidad_destino: form.value.unidad_destino.trim(),
      documento_tipo: form.value.documento_tipo,
      documento_numero: form.value.documento_numero.trim(),
      documento_fecha: form.value.documento_fecha,
      documento_referencia: form.value.documento_referencia.trim(),
      motivo: form.value.motivo.trim(),
      observaciones: form.value.observaciones.trim(),
      items: seleccionados.value.map((s) => ({
        personal_id: s.id,
        observacion: s.observacion.trim(),
      })),
    }

    await http.post('/personal/retiros/', payload)
    router.push('/personal/bajas')
  } catch (e) {
    error.value = e?.response ? mensajeError(e) : (e?.message || mensajeError(e))
  } finally {
    guardando.value = false
  }
}

function volver() {
  router.push('/personal/bajas')
}

async function cargarPersonal() {
  cargandoPersonal.value = true
  try {
    const todos = await cargarTodo('/personal/personal/', { params: { estado: 'ACTIVO' } })
    personal.value = todos
    prefills()
  } catch (e) {
    error.value = mensajeError(e)
  } finally {
    cargandoPersonal.value = false
  }
}

function prefills() {
  const ids = String(route.query.personal || '')
    .split(',')
    .map((v) => Number(v.trim()))
    .filter((v) => Number.isInteger(v) && v > 0)
  for (const id of ids) {
    const p = personal.value.find((e) => e.id === id)
    if (p && p.puede_retirarse && !seleccionados.value.some((s) => s.id === id)) agregar(p)
  }
}

onMounted(async () => {
  await cargarPersonal()
})
</script>
