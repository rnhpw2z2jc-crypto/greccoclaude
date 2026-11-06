<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Inventario
        </button>
        <div>
          <div class="t-kicker mb-1">Registro de material</div>
          <h2 class="t-head">Nuevo Equipamiento</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Datos del equipamiento</div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Tipo</label>
          <select v-model="form.tipo_equipamiento_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option v-for="t in tipos" :key="t.id" :value="t.id">{{ t.nombre }}</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Modelo</label>
          <input v-model="form.modelo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Marca</label>
          <input v-model="form.marca" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">N° Serie (vacío = lote)</label>
          <input v-model="form.numero_serie" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500" />
        </div>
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
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import http from '../api/http'

const router = useRouter()
const tipos = ref([])
const cargando = ref(false)
const error = ref('')

const form = ref({ tipo_equipamiento_id: '', modelo: '', marca: '', numero_serie: '' })

function volver() {
  router.push('/equipamiento')
}

onMounted(async () => {
  try {
    const { data } = await http.get('/armamento/tipos/')
    tipos.value = data.results || data
    form.value.tipo_equipamiento_id = tipos.value[0]?.id || ''
  } catch (e) {
    error.value = e.response?.data?.error?.[0] || 'Error al cargar los tipos de equipamiento.'
  }
})

async function guardar() {
  cargando.value = true
  error.value = ''
  try {
    const payload = { ...form.value }
    if (!payload.numero_serie.trim()) payload.numero_serie = null
    await http.post('/armamento/equipamiento/ingreso/', payload)
    volver()
  } catch (e) {
    error.value = e.response?.data?.error?.[0] || e.response?.data?.error || 'Error al guardar.'
  } finally {
    cargando.value = false
  }
}
</script>