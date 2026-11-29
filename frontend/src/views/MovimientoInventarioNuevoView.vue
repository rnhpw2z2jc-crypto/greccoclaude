<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-4">
        <button
          class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-200 rounded-lg px-3 py-2 transition"
          @click="volver"
        >
          ← Altas / Bajas
        </button>
        <div>
          <div class="t-kicker mb-1">Control patrimonial</div>
          <h2 class="t-head">Nuevo Movimiento de Inventario</h2>
        </div>
      </div>
    </div>

    <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3 whitespace-pre-line">{{ error }}</div>

    <!-- Tipo de movimiento -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
      <button
        class="text-left rounded-2xl border p-4 transition"
        :class="tipoMovimiento === 'ALTA'
          ? 'bg-emerald-500/10 border-emerald-500/60 shadow-glow-sm'
          : 'bg-tact-900/90 border-tact-700 hover:border-tact-600'"
        @click="cambiarTipo('ALTA')"
      >
        <div class="flex items-center gap-2">
          <span class="text-xl">＋</span>
          <span class="font-display uppercase tracking-widest font-bold text-sm" :class="tipoMovimiento === 'ALTA' ? 'text-emerald-400' : 'text-slate-300'">Alta de material</span>
        </div>
        <p class="text-xs text-slate-500 mt-1">Ingreso de equipos nuevos o reingreso de material dado de baja.</p>
      </button>
      <button
        class="text-left rounded-2xl border p-4 transition"
        :class="tipoMovimiento === 'BAJA'
          ? 'bg-rose-500/10 border-rose-500/60 shadow-glow-sm'
          : 'bg-tact-900/90 border-tact-700 hover:border-tact-600'"
        @click="cambiarTipo('BAJA')"
      >
        <div class="flex items-center gap-2">
          <span class="text-xl">－</span>
          <span class="font-display uppercase tracking-widest font-bold text-sm" :class="tipoMovimiento === 'BAJA' ? 'text-rose-400' : 'text-slate-300'">Baja de material</span>
        </div>
        <p class="text-xs text-slate-500 mt-1">Egreso definitivo de armas o equipo del inventario.</p>
      </button>
    </div>

    <!-- Documento sustentatorio -->
    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-5">
      <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">
        Motivo y documento sustentatorio
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Tipo de documento *</label>
          <select v-model="form.documento_tipo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
            <option v-for="d in documentos" :key="d.valor" :value="d.valor">{{ d.etiqueta }}</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">N° de documento *</label>
          <input v-model="form.documento_numero" placeholder="Ej: ACTA-2026-0003" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 font-mono placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Fecha del documento *</label>
          <input v-model="form.documento_fecha" type="date" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Referencia / ubicación</label>
          <input v-model="form.documento_referencia" placeholder="Carpeta, folio o enlace" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
        </div>
      </div>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Motivo *</label>
          <textarea
            v-model="form.motivo"
            rows="3"
            placeholder="Ej: Adquisición de 20 placas balísticas según Orden de Compra 045-2026."
            class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500"
          ></textarea>
        </div>
        <div>
          <label class="block text-xs font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
          <textarea
            v-model="form.observaciones"
            rows="3"
            placeholder="Detalle adicional del movimiento (opcional)."
            class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500"
          ></textarea>
        </div>
      </div>
    </div>

    <!-- ALTA: ítems nuevos -->
    <div v-if="tipoMovimiento === 'ALTA'" class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-4">
      <div class="flex items-center justify-between gap-3 flex-wrap border-b border-tact-700 pb-3">
        <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Material que ingresa</div>
        <button
          class="font-display uppercase tracking-widest text-[10px] font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded px-3 py-1.5 transition"
          @click="agregarFilaAlta"
        >
          ＋ Agregar ítem
        </button>
      </div>

      <p class="text-xs text-slate-500">
        Para equipos con número de serie puede pegar varios números separados por coma o salto de línea:
        cada uno se registra como una unidad. Para lotes (sin serie) indique la cantidad.
      </p>

      <div v-for="(fila, idx) in altas" :key="idx" class="rounded-xl border border-tact-700 bg-tact-950/50 p-4 space-y-3">
        <div class="flex items-center justify-between">
          <span class="text-[10px] font-mono uppercase tracking-widest text-slate-500">Ítem {{ idx + 1 }}</span>
          <button
            v-if="altas.length > 1"
            class="text-rose-400 hover:text-rose-300 text-xs font-bold"
            @click="quitarFilaAlta(idx)"
          >
            ✕ Quitar
          </button>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
          <div>
            <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Tipo *</label>
            <select v-model="fila.tipo_equipamiento_id" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500">
              <option value="" disabled>Seleccione…</option>
              <option v-for="t in tipos" :key="t.id" :value="t.id">{{ t.nombre }}</option>
            </select>
          </div>
          <div>
            <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Modelo *</label>
            <input v-model="fila.modelo" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
          </div>
          <div>
            <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Marca</label>
            <input v-model="fila.marca" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
          </div>
          <div v-if="requiereSerie(fila.tipo_equipamiento_id)">
            <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-1">N° de serie * (uno por línea o separados por coma)</label>
            <textarea v-model="fila.series" rows="2" placeholder="A12345, A12346…" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500"></textarea>
          </div>
          <div v-else class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Cantidad *</label>
              <input v-model.number="fila.cantidad" type="number" min="1" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500" />
            </div>
            <div>
              <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500 mb-1">Lote</label>
              <input v-model="fila.lote_codigo" placeholder="Ej: LOTE-2026" class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 font-mono placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500" />
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- BAJA: selección de equipos existentes -->
    <div v-else class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-4">
      <div class="flex items-center justify-between gap-3 flex-wrap border-b border-tact-700 pb-3">
        <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Material que sale del inventario</div>
        <span class="text-xs font-mono text-slate-500">{{ seleccionados.length }} seleccionado(s)</span>
      </div>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <!-- Buscador -->
        <div class="space-y-2">
          <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500">Buscar equipo</label>
          <input
            v-model="busquedaBaja"
            type="search"
            placeholder="Serie, modelo, marca, tipo, lote…"
            class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500"
          />
          <div class="max-h-72 overflow-y-auto rounded-lg border border-tact-700 divide-y divide-tact-800">
            <div v-if="cargandoEquipos" class="p-4 text-center text-xs font-mono text-slate-500">CARGANDO INVENTARIO…</div>
            <div v-else-if="!equiposDisponibles.length" class="p-4 text-center text-xs font-mono text-slate-500">SIN EQUIPOS DISPONIBLES PARA BAJA</div>
            <button
              v-for="eq in equiposDisponibles"
              :key="eq.id"
              class="w-full text-left px-3 py-2 hover:bg-tact-800/60 transition flex items-center justify-between gap-3"
              @click="agregarBaja(eq)"
            >
              <span class="min-w-0">
                <span class="block text-xs font-semibold uppercase tracking-wider text-sigarm-400">{{ eq.tipo_nombre }}</span>
                <span class="block text-sm text-slate-200 truncate">{{ eq.modelo }} · {{ eq.marca || 's/marca' }}</span>
                <span class="block text-[11px] font-mono text-slate-500">
                  {{ eq.numero_serie || ('Lote ' + (eq.lote_codigo || 's/lote')) }}
                  <template v-if="!eq.numero_serie"> · stock {{ eq.stock_disponible ?? 0 }}</template>
                </span>
              </span>
              <span class="text-emerald-400 text-xs font-bold shrink-0">＋</span>
            </button>
          </div>
        </div>

        <!-- Seleccionados -->
        <div class="space-y-2">
          <label class="block text-[10px] font-semibold uppercase tracking-widest text-slate-500">Equipos seleccionados</label>
          <div class="rounded-lg border border-tact-700 overflow-x-auto">
            <table class="w-full text-left">
              <thead>
                <tr class="border-b border-tact-700 text-[10px] uppercase tracking-widest text-slate-500">
                  <th class="py-2 px-3">Equipo</th>
                  <th class="py-2 px-3 text-right">Cant.</th>
                  <th class="py-2 px-3"></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in seleccionados" :key="s.id" class="border-b border-tact-800 last:border-b-0">
                  <td class="py-2 px-3">
                    <div class="text-xs font-semibold uppercase tracking-wider text-sigarm-400">{{ s.tipo_nombre }}</div>
                    <div class="text-xs text-slate-200">{{ s.modelo }}</div>
                    <div class="text-[10px] font-mono text-slate-500">{{ s.numero_serie || ('Lote ' + (s.lote_codigo || 's/lote')) }}</div>
                  </td>
                  <td class="py-2 px-3 text-right">
                    <input
                      v-if="s.esLote"
                      v-model.number="s.cantidad"
                      type="number"
                      min="1"
                      :max="s.stock"
                      class="w-20 rounded bg-tact-950 border border-tact-700 px-2 py-1 text-xs text-slate-100 text-right focus:outline-none focus:border-sigarm-500"
                    />
                    <span v-else class="text-xs font-mono text-slate-400">1</span>
                  </td>
                  <td class="py-2 px-3 text-right">
                    <button class="text-rose-400 hover:text-rose-300 text-xs font-bold" @click="quitarBaja(s.id)">✕</button>
                  </td>
                </tr>
                <tr v-if="!seleccionados.length">
                  <td colspan="3" class="py-6 text-center text-xs font-mono text-slate-500">AGREGUE EQUIPOS DESDE EL BUSCADOR</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="text-[11px] text-slate-500">
            No se pueden dar de baja equipos ASIGNADOS o INTERNADOS: primero deben ser devueltos al almacén.
          </p>
        </div>
      </div>
    </div>

    <!-- Acciones -->
    <div class="flex justify-end gap-2">
      <button
        class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-4 py-2.5"
        @click="volver"
      >
        Cancelar
      </button>
      <button
        class="font-display uppercase tracking-widest text-sm font-bold rounded-lg px-6 py-2.5 transition shadow-glow-sm disabled:opacity-50"
        :class="tipoMovimiento === 'ALTA'
          ? 'bg-emerald-600 hover:bg-emerald-500 text-tact-950'
          : 'bg-rose-600 hover:bg-rose-500 text-white'"
        :disabled="guardando"
        @click="guardar"
      >
        {{ guardando ? 'Registrando…' : `Registrar ${tipoMovimiento === 'ALTA' ? 'Alta' : 'Baja'}` }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'

const router = useRouter()
const route = useRoute()

const tipos = ref([])
const tipoMovimiento = ref(route.query.tipo === 'BAJA' ? 'BAJA' : 'ALTA')
const guardando = ref(false)
const error = ref('')

const documentos = [
  { valor: 'ACTA', etiqueta: 'Acta' },
  { valor: 'RESOLUCION', etiqueta: 'Resolución' },
  { valor: 'ORDEN', etiqueta: 'Orden' },
  { valor: 'OFICIO', etiqueta: 'Oficio' },
  { valor: 'GUIA', etiqueta: 'Guía de remisión' },
  { valor: 'OTRO', etiqueta: 'Otro' },
]

const form = ref({
  motivo: '',
  documento_tipo: 'ACTA',
  documento_numero: '',
  documento_fecha: hoyLocal(),
  documento_referencia: '',
  observaciones: '',
})

function hoyLocal() {
  const d = new Date()
  const offset = d.getTimezoneOffset()
  return new Date(d.getTime() - offset * 60000).toISOString().slice(0, 10)
}

function nuevaFilaAlta() {
  return {
    tipo_equipamiento_id: '',
    modelo: '',
    marca: '',
    series: '',
    cantidad: 1,
    lote_codigo: '',
  }
}

const altas = ref([nuevaFilaAlta()])

const equipos = ref([])
const cargandoEquipos = ref(false)
const busquedaBaja = ref('')
const seleccionados = ref([])

const equiposDisponibles = computed(() => {
  const texto = busquedaBaja.value.trim().toLowerCase()
  const yaSeleccionados = new Set(seleccionados.value.map((s) => s.id))
  return equipos.value
    .filter((eq) => !yaSeleccionados.has(eq.id))
    .filter((eq) => {
      if (!texto) return true
      return [
        eq.tipo_nombre, eq.modelo, eq.marca, eq.numero_serie, eq.lote_codigo,
      ].some((v) => (v || '').toLowerCase().includes(texto))
    })
    .slice(0, 100)
})

function tipoDe(id) {
  return tipos.value.find((t) => t.id === Number(id))
}

function requiereSerie(id) {
  return !!tipoDe(id)?.requiere_numero_serie
}

async function cambiarTipo(tipo) {
  tipoMovimiento.value = tipo
  error.value = ''
  if (tipo === 'BAJA' && !equipos.value.length && !cargandoEquipos.value) {
    await cargarEquipos()
  }
}

function agregarFilaAlta() {
  altas.value.push(nuevaFilaAlta())
}

function quitarFilaAlta(idx) {
  altas.value.splice(idx, 1)
}

function agregarBaja(eq) {
  seleccionados.value.push({
    id: eq.id,
    tipo_nombre: eq.tipo_nombre,
    modelo: eq.modelo,
    numero_serie: eq.numero_serie,
    lote_codigo: eq.lote_codigo,
    esLote: !eq.numero_serie,
    stock: eq.stock_disponible ?? 0,
    cantidad: eq.numero_serie ? 1 : Math.max(1, eq.stock_disponible ?? 1),
  })
}

function quitarBaja(id) {
  seleccionados.value = seleccionados.value.filter((s) => s.id !== id)
}

function construirItemsAlta() {
  const items = []
  for (const fila of altas.value) {
    const tipo = tipoDe(fila.tipo_equipamiento_id)
    if (!tipo) throw new Error('Seleccione el tipo de equipamiento en todas las filas de alta.')
    if (!fila.modelo.trim()) throw new Error(`Indique el modelo para ${tipo.nombre}.`)

    if (tipo.requiere_numero_serie) {
      const series = (fila.series || '')
        .split(/[\n,;]+/)
        .map((s) => s.trim())
        .filter(Boolean)
      if (!series.length) {
        throw new Error(`Ingrese al menos un número de serie para ${tipo.nombre}.`)
      }
      for (const serie of series) {
        items.push({
          tipo_equipamiento_id: tipo.id,
          modelo: fila.modelo.trim(),
          marca: fila.marca.trim(),
          numero_serie: serie,
          cantidad: 1,
        })
      }
    } else {
      const cantidad = Number(fila.cantidad)
      if (!Number.isInteger(cantidad) || cantidad <= 0) {
        throw new Error(`Indique una cantidad válida para ${tipo.nombre}.`)
      }
      items.push({
        tipo_equipamiento_id: tipo.id,
        modelo: fila.modelo.trim(),
        marca: fila.marca.trim(),
        cantidad,
        lote_codigo: fila.lote_codigo.trim() || null,
      })
    }
  }
  return items
}

function construirItemsBaja() {
  if (!seleccionados.value.length) {
    throw new Error('Seleccione al menos un equipo para dar de baja.')
  }
  return seleccionados.value.map((s) => {
    const cantidad = s.esLote ? Number(s.cantidad) : 1
    if (!Number.isInteger(cantidad) || cantidad <= 0) {
      throw new Error(`Cantidad inválida para ${s.modelo}.`)
    }
    if (s.esLote && cantidad > s.stock) {
      throw new Error(`No puede dar de baja ${cantidad} de ${s.modelo}: stock ${s.stock}.`)
    }
    return { equipamiento_id: s.id, cantidad }
  })
}

function mensajeError(e) {
  const data = e?.response?.data
  if (!data) return 'No se pudo registrar el movimiento.'
  if (typeof data === 'string') return data
  if (data.error) return Array.isArray(data.error) ? data.error.join('\n') : String(data.error)
  if (data.detail) return data.detail
  const partes = []
  for (const [campo, valor] of Object.entries(data)) {
    const texto = Array.isArray(valor) ? valor.join(' ') : String(valor)
    partes.push(`${campo}: ${texto}`)
  }
  return partes.join('\n') || 'No se pudo registrar el movimiento.'
}

async function guardar() {
  guardando.value = true
  error.value = ''
  try {
    if (!form.value.motivo.trim()) throw new Error('El motivo del movimiento es obligatorio.')
    if (!form.value.documento_numero.trim()) throw new Error('El número del documento es obligatorio.')
    if (!form.value.documento_fecha) throw new Error('La fecha del documento es obligatoria.')

    const items = tipoMovimiento.value === 'ALTA'
      ? construirItemsAlta()
      : construirItemsBaja()

    const payload = {
      ...form.value,
      motivo: form.value.motivo.trim(),
      documento_numero: form.value.documento_numero.trim(),
      items,
    }

    const url = tipoMovimiento.value === 'ALTA'
      ? '/armamento/movimientos/altas/'
      : '/armamento/movimientos/bajas/'

    await http.post(url, payload)
    router.push('/equipamiento/movimientos')
  } catch (e) {
    error.value = e?.response ? mensajeError(e) : (e?.message || mensajeError(e))
  } finally {
    guardando.value = false
  }
}

function volver() {
  router.push('/equipamiento/movimientos')
}

async function cargarEquipos() {
  cargandoEquipos.value = true
  try {
    const todos = await cargarTodo('/armamento/equipamiento/')
    // Solo se pueden dar de baja equipos que están físicamente en el almacén.
    equipos.value = todos.filter(
      (eq) =>
        !['BAJA', 'ASIGNADO', 'INTERNADO'].includes(eq.estado) &&
        (eq.numero_serie || (eq.stock_disponible ?? 0) > 0)
    )
    prefills()
  } catch (e) {
    error.value = mensajeError(e)
  } finally {
    cargandoEquipos.value = false
  }
}

function prefills() {
  const ids = String(route.query.equipamiento || '')
    .split(',')
    .map((v) => Number(v.trim()))
    .filter((v) => Number.isInteger(v) && v > 0)
  for (const id of ids) {
    const eq = equipos.value.find((e) => e.id === id)
    if (eq && !seleccionados.value.some((s) => s.id === id)) agregarBaja(eq)
  }
}

onMounted(async () => {
  try {
    const { data } = await http.get('/armamento/tipos/')
    tipos.value = data.results || data
  } catch (e) {
    error.value = mensajeError(e)
  }
  if (tipoMovimiento.value === 'BAJA') await cargarEquipos()
})
</script>
