<template>
  <span
    class="inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-[10px] font-bold uppercase tracking-widest border"
    :class="clases"
  >
    <span class="inline-block w-1.5 h-1.5 rounded-full" :class="punto"></span>
    {{ etiqueta }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  estado: { type: String, default: '' },
  texto: { type: String, default: '' },
})

const e = computed(() => (props.estado || '').toUpperCase())
const etiqueta = computed(() => props.texto || props.estado || '—')

const clases = computed(() => {
  if (e.value === 'DISPONIBLE' || e.value === 'ACTIVA' || e.value === 'ACTIVO')
    return 'bg-emerald-500/10 border-emerald-500/40 text-emerald-400'
  if (e.value === 'DEVUELTA') return 'bg-sky-500/10 border-sky-500/40 text-sky-400'
  if (e.value === 'MANTENIMIENTO' || e.value === 'DISPONIBILIDAD')
    return 'bg-amber-500/10 border-amber-500/40 text-amber-400'
  if (e.value === 'BAJA' || e.value === 'EXTRAVIADA' || e.value === 'INACTIVO' || e.value === 'RETIRADO')
    return 'bg-rose-500/10 border-rose-500/40 text-rose-400'
  return 'bg-tact-700/50 border-tact-700 text-slate-400'
})

const punto = computed(() => {
  if (e.value === 'DISPONIBLE' || e.value === 'ACTIVA' || e.value === 'ACTIVO') return 'bg-emerald-400 animate-pulse'
  if (e.value === 'DEVUELTA') return 'bg-sky-400'
  if (e.value === 'MANTENIMIENTO' || e.value === 'DISPONIBILIDAD') return 'bg-amber-400'
  if (e.value === 'BAJA' || e.value === 'EXTRAVIADA' || e.value === 'INACTIVO' || e.value === 'RETIRADO') return 'bg-rose-400'
  return 'bg-slate-500'
})
</script>