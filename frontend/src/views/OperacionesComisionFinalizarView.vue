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
          <h2 class="t-head">Finalizar Comisión</h2>
        </div>
      </div>
      <div v-if="comision" class="text-xs font-mono text-sigarm-400">{{ comision.codigo }}</div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">
        Registro de retorno de equipos
      </div>

      <div v-if="cargando && !comision" class="py-10 text-center text-slate-500 font-mono text-sm">CARGANDO COMISIÓN…</div>
      <div v-else-if="!comision" class="py-10 text-center text-slate-500 font-mono text-sm">NO SE ENCONTRÓ LA COMISIÓN</div>

      <template v-else>
        <div v-if="!(comision.movimientos || []).length" class="py-6 text-center text-slate-500 font-mono text-sm">Sin movimientos por devolver.</div>

        <div v-for="m in comision.movimientos" :key="m.id" class="bg-tact-950 border border-tact-700 rounded-xl p-5 space-y-4" :class="{ 'opacity-40': estadosLimpios[m.id] }">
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
            <div v-if="!estadosLimpios[m.id]">
              <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
              <input v-model="estados[m.id].obs" class="w-full rounded-lg bg-tact-900 border border-tact-700 px-3 py-2.5 text-sm text-slate-200" />
            </div>
          </div>
          <label class="flex items-center gap-2 text-sm text-slate-400">
            <input v-model="estadosLimpios[m.id]" type="checkbox" class="accent-sigarm-500 w-4 h-4" @change="if (estadosLimpios[m.id]) { estados[m.id].estado = 'NO_RETORNO'; estados[m.id].estado_bien = 'INCOMPLETO'; } else { estados[m.id] = { estado: 'RETORNADO_OK', estado_bien: 'BUENO', obs: '' }; }" />
            Equipo no retornado / pendiente de entrega
          </label>
        </div>

        <div class="flex justify-end gap-2 pt-2">
          <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-5 py-2.5" @click="volver">Cancelar</button>
          <button
            class="font-display uppercase tracking-widest text-sm font-bold bg-amber-600 hover:bg-amber-500 text-tact-950 rounded-lg px-7 py-2.5 transition shadow-glow-sm"
            :disabled="cargando"
            @click="confirmarFinalizar"
          >
            {{ cargando ? 'Finalizando…' : 'Confirmar Finalización' }}
          </button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'
import operacionesApi from '../api/operaciones'

const route = useRoute()
const router = useRouter()

const comision = ref(null)
const personal = ref([])
const estados = ref({})
const estadosLimpios = ref({})
const cargando = ref(false)
const error = ref('')

function volver() {
  router.push('/operaciones/comisiones')
}

onMounted(async () => {
  try {
    const [c, pe] = await Promise.all([
      http.get(`/operaciones/comisiones/${route.params.id}/`),
      cargarTodo('/personal/personal/'),
    ])
    comision.value = c.data
    personal.value = pe
    estados.value = {}
    estadosLimpios.value = {}
    for (const m of c.data.movimientos || []) {
      estados.value[m.id] = { estado: 'RETORNADO_OK', estado_bien: 'BUENO', obs: '' }
    }
  } catch (e) {
    error.value = (e.response?.data?.error || ['Error al cargar la comisión.']).join(' · ')
  }
})

async function confirmarFinalizar() {
  cargando.value = true
  error.value = ''
  try {
    const payload = { usuario_id: personal.value[0]?.id || null, estados_retorno: estados.value }
    await operacionesApi.finalizarComision(comision.value.id, payload)
    volver()
  } catch (e) {
    error.value = (e.response?.data?.error || ['Error al finalizar la comisión.']).join(' · ')
  } finally {
    cargando.value = false
  }
}
</script>