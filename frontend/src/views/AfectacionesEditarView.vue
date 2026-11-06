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
          <h2 class="t-head">Editar Afectación #{{ afectacion?.id || '' }}</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <template v-if="afectacion">
      <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
        <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Datos de la afectación</div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          <div>
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Efectivo</label>
            <select-busqueda
              v-model="formEdit.personal_id"
              :options="opcionesPersonal"
              placeholder="Buscar efectivo (nombre, CIP, DNI)…"
            />
          </div>
          <div v-if="!tieneSerie(afectacion)">
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Cantidad</label>
            <input v-model.number="formEdit.cantidad" type="number" min="1" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500" />
          </div>
          <div>
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Estado</label>
            <div class="rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm font-mono uppercase tracking-widest text-slate-300">{{ afectacion.estado }}</div>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div class="rounded-lg border border-tact-700 bg-tact-950/60 px-4 py-3 text-sm text-slate-300">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Equipamiento (inmutable)</div>
            <span class="text-sigarm-400 font-semibold">{{ afectacion.equipamiento_descripcion }}</span>
            <div class="font-mono text-xs text-slate-500">{{ afectacion.equipamiento_numero_serie || '' }}</div>
          </div>
          <div class="rounded-lg border border-tact-700 bg-tact-950/60 px-4 py-3 text-sm text-slate-300">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Encargado de entrega (inmutable)</div>
            <span class="text-slate-200" v-if="afectacion.encargado_cip">CIP {{ afectacion.encargado_cip }}</span>
            <span class="text-slate-500" v-else>—</span>
          </div>
        </div>

        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
          <textarea v-model="formEdit.observaciones" rows="3" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500"></textarea>
        </div>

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
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'
import SelectBusqueda from '../components/SelectBusqueda.vue'

const route = useRoute()
const router = useRouter()
const afectacion = ref(null)
const personal = ref([])
const cargando = ref(false)
const error = ref('')

const formEdit = ref({ personal_id: '', cantidad: 1, observaciones: '' })

const opcionesPersonal = computed(() =>
  personal.value.map((p) => ({
    value: p.id,
    label: `${p.apellidos}, ${p.nombres} — CIP ${p.cip}${p.dni ? ` · DNI ${p.dni}` : ''}`,
  }))
)

function tieneSerie(a) {
  return Boolean(a && a.equipamiento_numero_serie)
}

function volver() {
  router.push('/afectaciones')
}

onMounted(async () => {
  try {
    const [det, pe] = await Promise.all([
      http.get(`/afectaciones/afectaciones/${route.params.id}/`),
      cargarTodo('/personal/personal/'),
    ])
    afectacion.value = det.data
    personal.value = pe
    formEdit.value = {
      personal_id: det.data.personal || '',
      cantidad: det.data.cantidad || 1,
      observaciones: det.data.observaciones || '',
    }
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || 'No se pudo cargar la afectación.'
  }
})

async function guardar() {
  cargando.value = true
  error.value = ''
  try {
    await http.patch(`/afectaciones/afectaciones/${afectacion.value.id}/actualizar/`, formEdit.value)
    volver()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al guardar.'
  } finally {
    cargando.value = false
  }
}
</script>