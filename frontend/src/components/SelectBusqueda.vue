<template>
  <div class="relative" @keydown.esc="cerrar">
    <div class="relative">
      <input
        v-model="texto"
        type="search"
        :placeholder="placeholder"
        class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 pr-8 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 transition"
        @focus="abierto = true"
        @input="busqueda = texto"
        @keydown.down.prevent="mover(1)"
        @keydown.up.prevent="mover(-1)"
        @keydown.enter.prevent="elegirActiva"
      />
      <span class="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 text-xs">▼</span>
    </div>

    <div
      v-if="abierto"
      class="absolute z-40 mt-1 w-full max-h-64 overflow-auto rounded-lg border border-tact-700 bg-tact-900 shadow-glow"
    >
      <button
        v-for="(op, idx) in filtradas"
        :key="op.value"
        class="block w-full text-left px-3 py-2 text-sm hover:bg-tact-800 text-slate-200 transition"
        :class="{ 'bg-tact-800': idx === indiceActiva }"
        @mousedown.prevent="seleccionar(op)"
        @mouseenter="indiceActiva = idx"
      >
        <span v-html="resaltar(op.label)"></span>
      </button>
      <div v-if="!filtradas.length" class="px-3 py-2 text-xs text-slate-500">Sin coincidencias</div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  modelValue: { type: [String, Number, null], default: null },
  options: { type: Array, default: () => [] },
  placeholder: { type: String, default: 'Buscar…' },
})

const emit = defineEmits(['update:modelValue'])

const texto = ref('')
const busqueda = ref('')
const abierto = ref(false)
const indiceActiva = ref(0)

function seleccionar(op) {
  emit('update:modelValue', op.value)
  texto.value = op.label
  busqueda.value = op.label
  indiceActiva.value = 0
  abierto.value = false
}

function cerrar() {
  abierto.value = false
}

const filtradas = computed(() => {
  const q = (busqueda.value || '').toLowerCase()
  if (!q) return props.options
  const tokens = q.split(/\s+/).filter(Boolean)
  return props.options.filter((o) => {
    const label = (o.label || '').toLowerCase()
    return tokens.every((t) => label.includes(t))
  })
})

function mover(dir) {
  const n = filtradas.value.length
  if (!n) return
  indiceActiva.value = (indiceActiva.value + dir + n) % n
}

function elegirActiva() {
  const op = filtradas.value[indiceActiva.value]
  if (op) seleccionar(op)
}

watch(() => props.modelValue, (v) => {
  const op = props.options.find((o) => o.value === v)
  texto.value = op ? op.label : ''
})

function resaltar(label) {
  const q = (busqueda.value || '').trim()
  if (!q) return label
  const idx = (label || '').toLowerCase().indexOf(q.toLowerCase())
  if (idx === -1) return label
  const ini = label.slice(0, idx)
  const hit = label.slice(idx, idx + q.length)
  const fin = label.slice(idx + q.length)
  return `${ini}<span class="text-sigarm-400 font-semibold">${hit}</span>${fin}`
}
</script>