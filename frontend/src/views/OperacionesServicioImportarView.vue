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
          <h2 class="t-head">Importar Servicio Diario</h2>
        </div>
      </div>
      <div class="text-xs font-mono text-slate-500">{{ hoyLocal() }}</div>
    </div>

    <div v-if="importError" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">
      {{ importError }}
      <div class="mt-1 text-xs font-mono">
        <div v-for="(e, i) in importData?.errores || []" :key="i">Fila {{ e.fila }} · {{ e.campo }}: {{ e.msg }}</div>
      </div>
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="rounded-xl border-2 border-dashed border-tact-600 bg-tact-950/60 p-10 text-center">
        <input ref="fileInput" type="file" accept=".xlsx" class="hidden" @change="seleccionarArchivo" />
        <div class="text-3xl mb-3">⬆</div>
        <p class="text-sm text-slate-400 mb-4">Seleccione una plantilla Excel .xlsx del Servicio Diario para previsualizar e insertar.</p>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-6 py-2.5 transition shadow-glow-sm"
          :disabled="procesando"
          @click="fileInput.click()"
        >
          {{ procesando ? 'Procesando…' : 'Seleccionar archivo' }}
        </button>
        <button
          class="ml-3 font-display uppercase tracking-widest text-xs font-bold bg-tact-700 hover:bg-tact-600 text-slate-200 rounded-lg px-4 py-2.5 transition"
          @click="window.open('/api' + operacionesApi.plantillaServicio(), '_blank')"
        >
          ⬇ Descargar plantilla
        </button>
      </div>

      <template v-if="importData">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Fecha</div>
            <div class="text-slate-200 font-mono mt-1">{{ importData.cabecera.fecha }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Grupo / Turno</div>
            <div class="text-slate-200 mt-1">{{ importData.cabecera.grupo }} · {{ importData.cabecera.turno }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Tipo</div>
            <div class="text-slate-200 mt-1">{{ importData.cabecera.tipo_servicio }}</div>
          </div>
        </div>
        <div class="text-sm text-slate-300">
          <span class="text-slate-500">Abierto por:</span> <span class="font-mono">{{ importData.cabecera.abierto_por_cip }}</span>
          · <span class="text-slate-500">Autorizado por:</span> <span class="font-mono">{{ importData.cabecera.autorizado_por_cip }}</span>
        </div>

        <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 border-b border-tact-700 pb-3">Movimientos detectados</div>

        <div class="bg-tact-950 border border-tact-700 rounded-xl overflow-x-auto">
          <table class="w-full text-left text-sm">
            <thead>
              <tr class="text-slate-500 uppercase tracking-widest text-[10px] border-b border-tact-700">
                <th class="py-3 px-4">#</th>
                <th class="py-3 px-4">CIP</th>
                <th class="py-3 px-4">Nombre</th>
                <th class="py-3 px-4">Tipo equipo</th>
                <th class="py-3 px-4">N° serie</th>
                <th class="py-3 px-4">Origen</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in importData.detalle" :key="d.fila_excel" class="border-b border-tact-800/60 last:border-b-0">
                <td class="py-3 px-4 text-slate-500">{{ d.nro }}</td>
                <td class="py-3 px-4 font-mono text-slate-300">{{ d.cip }}</td>
                <td class="py-3 px-4 text-slate-300">{{ d.nombres }}</td>
                <td class="py-3 px-4 text-slate-300">{{ d.tipo_equipo }}</td>
                <td class="py-3 px-4 font-mono text-slate-300">{{ d.numero_serie }}</td>
                <td class="py-3 px-4 text-slate-300">{{ d.origen }}</td>
              </tr>
              <tr v-if="!importData.detalle.length">
                <td colspan="6" class="py-6 text-center text-slate-500 font-mono text-xs">Sin movimientos.</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="flex justify-end gap-2 pt-2">
          <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-5 py-2.5" @click="reset">Cancelar</button>
          <button
            class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-7 py-2.5 transition shadow-glow-sm"
            :disabled="cargando || !importData || importData.errores.length"
            :title="importData?.errores.length ? 'Corrija los errores del documento' : ''"
            @click="aceptarImport"
          >
            {{ cargando ? 'Insertando…' : 'Aceptar e insertar' }}
          </button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import http, { cargarTodo } from '../api/http'
import operacionesApi from '../api/operaciones'

const router = useRouter()
const window = globalThis

const fileInput = ref(null)
const importData = ref(null)
const importError = ref('')
const cargando = ref(false)
const procesando = ref(false)

const tiposServicio = ref([])
const personal = ref([])
const inventario = ref([])

const hoyLocal = () => new Date().toISOString().slice(0, 10)

function volver() {
  router.push('/operaciones/servicios')
}

function reset() {
  importData.value = null
  importError.value = ''
}

async function cargarCatalogo() {
  try {
    // `cargarTodo` trae el inventario completo: con page_size=1000 quedaban
    // fuera 961 equipos y el importador no los reconocía.
    const [tp, pe, inv] = await Promise.all([
      http.get('/operaciones/tipos/'),
      cargarTodo('/personal/personal/'),
      cargarTodo('/armamento/equipamiento/'),
    ])
    tiposServicio.value = tp.data.results || tp.data
    personal.value = pe
    inventario.value = inv
  } catch (e) {
    console.error(e)
  }
}

cargarCatalogo()

async function seleccionarArchivo(ev) {
  const archivo = ev.target.files?.[0]
  ev.target.value = ''
  if (!archivo) return
  importError.value = ''
  importData.value = null
  procesando.value = true
  try {
    const { data } = await operacionesApi.importarServicio(archivo)
    importData.value = data
    if (data.errores?.length) {
      importError.value = 'El documento presenta errores de validación. Corríjalos e intente de nuevo.'
    }
  } catch (e) {
    importError.value = e.response?.data?.error?.join(' · ') || 'No se pudo procesar el documento.'
  } finally {
    procesando.value = false
  }
}

async function aceptarImport() {
  if (!importData.value || importData.value.errores?.length) return
  cargando.value = true
  importError.value = ''
  const cab = importData.value.cabecera
  try {
    const tipo = tiposServicio.value.find(
      (t) => t.nombre.toUpperCase() === (cab.tipo_servicio || '').toUpperCase()
    )
    const porCip = (cip) => personal.value.find((p) => String(p.cip) === String(cip))?.id
    if (!porCip(cab.abierto_por_cip) || !porCip(cab.autorizado_por_cip)) {
      importError.value = 'No se pudo ubicar al superior (CIP) para abrir/autorizar el servicio.'
      return
    }
    const payload = {
      fecha: cab.fecha || hoyLocal(),
      grupo: cab.grupo,
      turno: cab.turno,
      tipo_servicio_id: tipo?.id ?? tiposServicio.value[0]?.id,
      abierto_por_id: porCip(cab.abierto_por_cip),
      autorizado_por_id: porCip(cab.autorizado_por_cip),
      observaciones: cab.observaciones || '',
      movimientos: importData.value.detalle.map((d) => ({
        personal_id: porCip(d.cip),
        equipamiento_id: inventario.value.find(
          (e) => String(e.numero_serie) === String(d.numero_serie)
        )?.id,
        origen: d.origen || 'AFECTADO',
        motivo_excepcion: d.motivo || '',
      })),
    }
    if (payload.movimientos.some((m) => !m.personal_id || !m.equipamiento_id)) {
      importError.value = 'Algunos CIP o números de serie no pudieron resolverse en el inventario.'
      return
    }
    await operacionesApi.abrirServicio(payload)
    volver()
  } catch (e) {
    importError.value = e.response?.data?.error?.join(' · ') || 'Error al insertar el servicio.'
  } finally {
    cargando.value = false
  }
}
</script>