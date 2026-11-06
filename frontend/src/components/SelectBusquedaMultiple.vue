<template>
  <div class="relative" @keydown.esc="abierto = false">
    <div
      class="flex flex-wrap items-center gap-1 rounded-lg bg-tact-950 border border-tact-700 px-2 py-1 min-h-[38px] cursor-text transition focus-within:border-sigarm-500"
      @click="inputRef?.focus()"
    >
      <span
        v-for="op in elegidas"
        :key="op.value"
        class="inline-flex items-center gap-1 rounded-md bg-sigarm-900/60 border border-sigarm-600/40 px-2 py-0.5 text-xs text-sigarm-100"
      >
        {{ op.label }}
        <button type="button" class="text-sigarm-400 hover:text-slate-100 ml-0.5" @mousedown.prevent="quitar(op.value)">✕</button>
      </span>
      <div v-if="!elegidas.length" class="px-1 py-0.5 text-xs text-slate-600">{{ placeholder }}</div>
      <input
        ref="inputRef"
        v-model="texto"
        type="text"
        class="flex-1 min-w-[100px] bg-transparent px-1 py-0.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none"
        placeholder="Escribir y Enter / clic…"
        @focus="abierto = true"
        @input="busqueda = texto"
        @keydown.down.prevent="mover(1)"
        @keydown.up.prevent="mover(-1)"
        @keydown.enter.prevent="elegirActiva"
        @keydown.backspace="backspace"
      />
    </div>

    <div
      v-if="abierto"
      class="absolute z-40 mt-1 w-full max-h-64 overflow-auto rounded-lg border border-tact-700 bg-tact-900 shadow-glow"
    >
      <button
        v-for="(op, idx) in filtradas"
        :key="op.value"
        type="button"
        class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-tact-800 text-slate-200 transition"
        :class="{ 'bg-tact-800': idx === indiceActiva }"
        @mousedown.prevent="alternar(op)"
        @mouseenter="indiceActiva = idx"
      >
        <span v-html="resaltar(op.label)"></span>
        <span v-if="seleccionado(op.value)" class="text-sigarm-400">✓</span>
      </button>
      <div v-if="!filtradas.length" class="px-3 py-2 text-xs text-slate-500">Sin coincidencias</div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  options: { type: Array, default: () => [] },
  placeholder: { type: String, default: 'Seleccionar equipos…' },
})

const emit = defineEmits(['update:modelValue'])

const texto = ref('')
const busqueda = ref('')
const abierto = ref(false)
const indiceActiva = ref(0)
const inputRef = ref(null)

const elegidas = computed(() =>
  props.modelValue
    .map((v) => props.options.find((o) => o.value === v))
    .filter(Boolean)
    .map((o) => ({ value: o.value, label: o.label }))
)

function seleccionado(v) {
  return props.modelValue.includes(v)
}

function alternar(op) {
  if (seleccionado(op.value)) {
    quitar(op.value)
  } else {
    emit('update:modelValue', [...props.modelValue, op.value])
  }
  texto.value = ''
  busqueda.value = ''
  indiceActiva.value = 0
}

function quitar(v) {
  emit('update:modelValue', props.modelValue.filter((x) => x !== v))
}

function backspace() {
  if (texto.value) return
  if (!props.modelValue.length) return
  const v = props.modelValue[props.modelValue.length - 1]
  const op = props.options.find((o) => o.value === v)
  quitar(op?.value ?? v)
}

const filtradas = computed(() => {
  const q = (busqueda.value || '').toLowerCase()
  const base = props.options.filter((o) => !seleccionado(o.value))
  if (!q) return base
  return base.filter((o) => (o.label || '').toLowerCase().includes(q))
})

function mover(dir) {
  const n = filtradas.value.length
  if (!n) return
  indiceActiva.value = (indiceActiva.value + dir + n) % n
}

function elegirActiva() {
  const op = filtradas.value[indiceActiva.value]
  if (op) alternar(op)
}

watch(() => props.options, () => {
  const validos = new Set(props.options.map((o) => o.value))
  const nuevos = props.modelValue.filter((v) => validos.has(v))
  if (nuevos.length !== props.modelValue.length) {
    emit('update:modelValue', nuevos)
  }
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