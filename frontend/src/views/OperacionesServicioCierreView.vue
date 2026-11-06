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
          <h2 class="t-head">Cerrar Servicio</h2>
        </div>
      </div>
      <div v-if="servicio" class="text-xs font-mono text-slate-500">
        {{ servicio.fecha }} · {{ servicio.grupo_nombre }} · {{ turno(servicio.turno) }}
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">
        Registro de retorno de equipos
      </div>

      <div v-if="cargando && !servicio" class="py-10 text-center text-slate-500 font-mono text-sm">CARGANDO SERVICIO…</div>
      <div v-else-if="!servicio" class="py-10 text-center text-slate-500 font-mono text-sm">NO SE ENCONTRÓ EL SERVICIO</div>

      <template v-else>
        <div class="text-sm text-slate-400">
          Servicio del <span class="text-slate-200 font-semibold">{{ servicio.fecha }}</span> · Grupo <span class="text-slate-200 font-semibold">{{ servicio.grupo_nombre }}</span> — registre el estado de retorno de cada equipo.
        </div>

        <div v-if="!(servicio.movimientos || []).length" class="py-6 text-center text-slate-500 font-mono text-sm">Sin movimientos por devolver.</div>

        <div v-for="m in servicio.movimientos" :key="m.id" class="bg-tact-950 border border-tact-700 rounded-xl p-5 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-tact-800 pb-3">
            <div class="text-sm font-medium text-slate-100">{{ m.equipamiento_descripcion }}</div>
            <div class="text-xs font-mono text-slate-500">{{ m.personal_nombre }} · CIP {{ m.personal_cip }}</div>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Estado retorno</label>
              <select v-model="estados[m.id].estado" class="w-full rounded-lg bg-tact-900 border border-tact-700 px-3 py-2.5 text-sm text-slate-200">
                <option value="RETORNADO_OK">Retornado OK</option>
                <option value="RETORNADO_OBSERVADO">Retornado con observaciones</option>
                <option value="NO_RETORNO">No retornó</option>
                <option value="EXTRAVIADO">Extraviado</option>
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Estado del bien</label>
              <select v-model="estados[m.id].estado_bien" class="w-full rounded-lg bg-tact-900 border border-tact-700 px-3 py-2.5 text-sm text-slate-200">
                <option value="">—</option>
                <option value="BUENO">Bueno</option>
                <option value="REGULAR">Regular</option>
                <option value="DANADO">Dañado</option>
                <option value="INCOMPLETO">Incompleto</option>
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
              <input v-model="estados[m.id].obs" class="w-full rounded-lg bg-tact-900 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
            </div>
          </div>
        </div>

        <div class="flex justify-end gap-2 pt-2">
          <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-5 py-2.5" @click="volver">Cancelar</button>
          <button
            class="font-display uppercase tracking-widest text-sm font-bold bg-amber-600 hover:bg-amber-500 text-tact-950 rounded-lg px-7 py-2.5 transition shadow-glow-sm"
            :disabled="cargando"
            @click="confirmarCierre"
          >
            {{ cargando ? 'Cerrando…' : 'Confirmar Cierre' }}
          </button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import operacionesApi from '../api/operaciones'

const route = useRoute()
const router = useRouter()

const servicio = ref(null)
const estados = ref({})
const cargando = ref(false)
const error = ref('')

function volver() {
  router.push('/operaciones/servicios')
}

function turno(t) {
  return t === 'DIA' ? 'Día' : 'Noche'
}

onMounted(async () => {
  try {
    const { data } = await operacionesApi.detalleServicio(route.params.id)
    servicio.value = data
    estados.value = {}
    for (const m of data.movimientos || []) {
      estados.value[m.id] = { estado: 'RETORNADO_OK', estado_bien: '', obs: '' }
    }
  } catch (e) {
    error.value = (e.response?.data?.error || ['Error al cargar el servicio.']).join(' · ')
  }
})

async function confirmarCierre() {
  const cerrado_por_id = servicio.value?.abierto_por
  if (!cerrado_por_id) {
    error.value = 'No se pudo determinar quién cierra el servicio.'
    return
  }
  cargando.value = true
  error.value = ''
  try {
    const payload = { cerrado_por_id, estados_retorno: estados.value }
    await operacionesApi.cerrarServicio(servicio.value.id, payload)
    volver()
  } catch (e) {
    error.value = (e.response?.data?.error || ['Error al cerrar el servicio.']).join(' · ')
  } finally {
    cargando.value = false
  }
}
</script>