<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Comisiones
        </button>
        <div>
          <div class="t-kicker mb-1">Módulo de Operaciones</div>
          <h2 class="t-head">Iniciar Comisión</h2>
        </div>
      </div>
      <div v-if="comision" class="text-xs font-mono text-sigarm-400">{{ comision.codigo }}</div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div v-if="cargando && !comision" class="py-10 text-center text-slate-500 font-mono text-sm">CARGANDO COMISIÓN…</div>
      <div v-else-if="!comision" class="py-10 text-center text-slate-500 font-mono text-sm">NO SE ENCONTRÓ LA COMISIÓN</div>

      <template v-else>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Destino</div>
            <div class="text-slate-200 mt-1">{{ comision.destino }} · {{ comision.departamento }} / {{ comision.provincia }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Responsable</div>
            <div class="text-slate-200 mt-1">{{ comision.responsable_nombre }} <span class="font-mono text-slate-500">CIP {{ comision.responsable_cip }}</span></div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Inicio</div>
            <div class="text-slate-200 font-mono mt-1">{{ fc(comision.fecha_inicio) }}</div>
          </div>
        </div>

        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Autorizado por</label>
          <div class="max-w-xl">
            <select-busqueda
              v-model="iniciarForm.autorizado_por_id"
              :options="opcionesPersonal"
              placeholder="Buscar efectivo (nombre, CIP, grado)…"
            />
          </div>
        </div>

        <div class="flex items-center justify-between border-b border-tact-700 pb-3">
          <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Equipos en comisión</div>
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
              <tr v-for="(m, i) in iniciarForm.movimientos" :key="i" class="border-b border-tact-800/60 last:border-b-0">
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
                  <button class="text-rose-500 hover:text-rose-400 text-sm" @click="iniciarForm.movimientos.splice(i, 1)">✕</button>
                </td>
              </tr>
              <tr v-if="!iniciarForm.movimientos.length">
                <td colspan="5" class="py-6 text-center text-slate-500 font-mono text-xs">Sin equipos — agregue filas para salir con equipo.</td>
              </tr>
            </tbody>
          </table>
        </div>
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-700 hover:bg-tact-600 text-slate-200 rounded-lg px-4 py-2.5 transition"
          @click="iniciarForm.movimientos.push({ personal_id: '', equipos: [], origen: 'AFECTADO', motivo_excepcion: '' })"
        >
          ＋ Agregar fila
        </button>

        <div class="flex justify-end gap-2 pt-2">
          <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-5 py-2.5" @click="volver">Cancelar</button>
          <button
            class="font-display uppercase tracking-widest text-sm font-bold bg-emerald-600 hover:bg-emerald-500 text-tact-950 rounded-lg px-7 py-2.5 transition shadow-glow-sm"
            :disabled="cargando"
            @click="confirmarIniciar"
          >
            {{ cargando ? 'Iniciando…' : 'Iniciar Comisión' }}
          </button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'
import operacionesApi from '../api/operaciones'
import SelectBusqueda from '../components/SelectBusqueda.vue'
import SelectBusquedaMultiple from '../components/SelectBusquedaMultiple.vue'

const route = useRoute()
const router = useRouter()

const comision = ref(null)
const personal = ref([])
const disponibles = ref([])
const fichasPorPersonal = ref({})
const cargando = ref(false)
const error = ref('')

const iniciarForm = ref({ autorizado_por_id: '', movimientos: [] })

function volver() {
  router.push('/operaciones/comisiones')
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

function fc(dt) {
  if (!dt) return '—'
  return new Date(dt).toLocaleString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

onMounted(async () => {
  try {
    const [c, pe, eq] = await Promise.all([
      http.get(`/operaciones/comisiones/${route.params.id}/`),
      cargarTodo('/personal/personal/'),
      http.get('/armamento/equipamiento/disponibles/'),
    ])
    comision.value = c.data
    personal.value = pe
    disponibles.value = eq.data.results || eq.data
    iniciarForm.value = { autorizado_por_id: personal.value[0]?.id || '', movimientos: [] }
  } catch (e) {
    error.value = (e.response?.data?.error || ['Error al cargar la comisión.']).join(' · ')
  }
})

async function confirmarIniciar() {
  cargando.value = true
  error.value = ''
  try {
    const movimientos = []
    for (const m of iniciarForm.value.movimientos) {
      if (!Array.isArray(m.equipos) || !m.equipos.length) continue
      if (!m.personal_id) {
        error.value = 'Cada fila con equipos debe tener un portador.'
        return
      }
      for (const eid of m.equipos) {
        movimientos.push({
          personal_id: Number(m.personal_id),
          equipamiento_id: Number(eid),
          origen: m.origen,
          motivo_excepcion: m.motivo_excepcion || '',
        })
      }
    }
    if (!movimientos.length) {
      error.value = 'Agregue al menos un portador con equipos.'
      return
    }
    await operacionesApi.iniciarComision(comision.value.id, {
      autorizado_por_id: iniciarForm.value.autorizado_por_id,
      movimientos,
    })
    volver()
  } catch (e) {
    error.value = (e.response?.data?.error || ['Error al iniciar la comisión.']).join(' · ')
  } finally {
    cargando.value = false
  }
}
</script>