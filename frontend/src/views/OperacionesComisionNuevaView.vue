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
          <h2 class="t-head">Nueva Comisión</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Datos de la comisión</div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Código</label>
          <input v-model="form.codigo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Destino</label>
          <input v-model="form.destino" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Departamento</label>
          <input v-model="form.departamento" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Provincia</label>
          <input v-model="form.provincia" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Fecha inicio</label>
          <input v-model="form.fecha_inicio" type="datetime-local" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Fin previsto</label>
          <input v-model="form.fecha_fin_prevista" type="datetime-local" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Responsable</label>
          <select-busqueda
            v-model="form.responsable"
            :options="opcionesPersonal"
            placeholder="Buscar efectivo (nombre, CIP, grado)…"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Autorizado por</label>
          <select-busqueda
            v-model="form.autorizado_por"
            :options="opcionesPersonal"
            placeholder="Buscar efectivo (nombre, CIP, grado)…"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Doc. autorización</label>
          <input v-model="form.documento_autorizacion" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
        <div class="col-span-1 md:col-span-2 xl:col-span-3">
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Motivo</label>
          <textarea v-model="form.motivo" rows="3" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
        </div>
      </div>

      <div class="flex justify-end gap-2 pt-2">
        <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-5 py-2.5" @click="volver">Cancelar</button>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-7 py-2.5 transition shadow-glow-sm"
          :disabled="cargando"
          @click="guardar"
        >
          {{ cargando ? 'Guardando…' : 'Guardar Comisión' }}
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

const router = useRouter()

const personal = ref([])
const cargando = ref(false)
const error = ref('')

const form = ref({ codigo: '', destino: '', departamento: '', provincia: '', fecha_inicio: '', fecha_fin_prevista: '', motivo: '', responsable: '', autorizado_por: '', documento_autorizacion: '' })

function volver() {
  router.push('/operaciones/comisiones')
}

const opcionesPersonal = computed(() =>
  personal.value.map((p) => ({
    value: p.id,
    label: `${p.grado_nombre ? p.grado_nombre + ' ' : ''}${p.apellidos}, ${p.nombres} — CIP ${p.cip}`,
  }))
)

onMounted(async () => {
  try {
    personal.value = await cargarTodo('/personal/personal/')
    if (personal.value.length) {
      form.value.responsable = personal.value[0].id
      form.value.autorizado_por = personal.value[0].id
    }
  } catch (e) {
    console.error(e)
  }
})

async function guardar() {
  cargando.value = true
  error.value = ''
  try {
    const payload = { ...form.value }
    if (payload.fecha_inicio) payload.fecha_inicio = new Date(payload.fecha_inicio).toISOString()
    if (payload.fecha_fin_prevista) payload.fecha_fin_prevista = new Date(payload.fecha_fin_prevista).toISOString()
    payload.responsable = Number(payload.responsable)
    payload.autorizado_por = Number(payload.autorizado_por)
    await operacionesApi.crearComision(payload)
    volver()
  } catch (e) {
    const d = e.response?.data
    error.value = (d?.error ? d.error.join(' · ') : (d?.motivo || 'Error al guardar la comisión.'))
  } finally {
    cargando.value = false
  }
}
</script>