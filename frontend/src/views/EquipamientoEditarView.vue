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
          <h2 class="t-head">Editar Equipamiento</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">{{ error }}</div>

    <template v-if="listo">
      <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
        <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Datos del equipamiento</div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          <div>
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Tipo</label>
            <div class="rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 font-mono">{{ tipoNombre(equipo) }}</div>
          </div>
          <div>
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Modelo</label>
            <input v-model="formEdit.modelo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
          </div>
          <div>
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Marca</label>
            <input v-model="formEdit.marca" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
          </div>
          <div>
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">N° Serie</label>
            <input v-model="formEdit.numero_serie" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500" />
          </div>
          <div>
            <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Estado</label>
            <select v-model="formEdit.estado" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
              <option value="DISPONIBLE">DISPONIBLE</option>
              <option value="ASIGNADO">ASIGNADO</option>
              <option value="MANTENIMIENTO">MANTENIMIENTO</option>
              <option value="BAJA">BAJA</option>
            </select>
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
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'

const route = useRoute()
const router = useRouter()
const equipo = ref(null)
const cargando = ref(false)
const error = ref('')

const formEdit = ref({ modelo: '', marca: '', numero_serie: '', estado: '' })

const listo = () => Boolean(equipo.value)

function volver() {
  router.push('/equipamiento')
}

function tipoNombre(e) {
  return e.tipo_nombre || (e.tipo && e.tipo.nombre) || e.tipo || '—'
}

onMounted(async () => {
  try {
    const { data } = await http.get(`/armamento/equipamiento/${route.params.id}/`)
    equipo.value = data
    formEdit.value = {
      modelo: data.modelo || '',
      marca: data.marca || '',
      numero_serie: data.numero_serie || '',
      estado: data.estado || '',
    }
  } catch (e) {
    error.value = e.response?.data?.error?.[0] || 'No se pudo cargar el equipamiento.'
  }
})

async function guardar() {
  cargando.value = true
  error.value = ''
  try {
    const payload = {}
    if (formEdit.value.modelo !== equipo.value.modelo) payload.modelo = formEdit.value.modelo
    if (formEdit.value.marca !== (equipo.value.marca || '')) payload.marca = formEdit.value.marca
    let serie = formEdit.value.numero_serie.trim() || null
    if (serie !== (equipo.value.numero_serie || null)) payload.numero_serie = serie
    if (formEdit.value.estado !== equipo.value.estado) payload.estado = formEdit.value.estado
    await http.patch(`/armamento/equipamiento/${equipo.value.id}/actualizar/`, payload)
    volver()
  } catch (e) {
    error.value = e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'Error al guardar.'
  } finally {
    cargando.value = false
  }
}
</script>