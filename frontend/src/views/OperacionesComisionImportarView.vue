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
          <h2 class="t-head">Importar Comisión</h2>
        </div>
      </div>
    </div>

    <div v-if="importError" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">
      {{ importError }}
      <div class="mt-1 text-xs font-mono">
        <div v-for="(e, i) in importData?.errores || []" :key="i">Fila {{ e.fila }} · {{ e.campo }}: {{ e.msg }}</div>
      </div>
    </div>

    <div class="bg-tact-900/90 border border-tact-700 rounded-2xl shadow-glow p-6 space-y-6">
      <div class="rounded-xl border-2 border-dashed border-tact-600 bg-tact-950/60 p-10 text-center">
        <input ref="fileInput" type="file" accept=".xlsx,.docx,.pdf" class="hidden" @change="seleccionarArchivo" />
        <div class="text-3xl mb-3">⬆</div>
        <p class="text-sm text-slate-400 mb-4">Seleccione un documento (xlsx/docx/pdf) de la Comisión para previsualizar e insertar.</p>
        <button
          class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-6 py-2.5 transition shadow-glow-sm"
          :disabled="procesando"
          @click="fileInput.click()"
        >
          {{ procesando ? 'Procesando…' : 'Seleccionar archivo' }}
        </button>
        <button
          class="ml-3 font-display uppercase tracking-widest text-xs font-bold bg-tact-700 hover:bg-tact-600 text-slate-200 rounded-lg px-4 py-2.5 transition"
          @click="window.open('/api' + operacionesApi.plantillaComision(), '_blank')"
        >
          ⬇ Descargar plantilla
        </button>
      </div>

      <template v-if="importData">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Código</div>
            <div class="text-slate-200 font-mono mt-1">{{ importData.cabecera.codigo }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Destino</div>
            <div class="text-slate-200 mt-1">{{ importData.cabecera.destino }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Departamento / Provincia</div>
            <div class="text-slate-200 mt-1">{{ importData.cabecera.departamento }} / {{ importData.cabecera.provincia }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Inicio</div>
            <div class="text-slate-200 font-mono mt-1">{{ importData.cabecera.fecha_inicio }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Fin previsto</div>
            <div class="text-slate-200 font-mono mt-1">{{ importData.cabecera.fecha_fin_prevista || '—' }}</div>
          </div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl p-4">
            <div class="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Doc. autorización</div>
            <div class="text-slate-200 mt-1">{{ importData.cabecera.documento_autorizacion || '—' }}</div>
          </div>
        </div>
        <div class="text-sm text-slate-300">
          <span class="text-slate-500">Responsable:</span> <span class="font-mono">{{ importData.cabecera.responsable_cip }}</span>
          · <span class="text-slate-500">Autorizado:</span> <span class="font-mono">{{ importData.cabecera.autorizado_por_cip }}</span>
          · <span class="text-slate-500">Nómina:</span> <span class="text-slate-200">{{ (importData.nomina || []).length }}</span>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 pb-3">Nómina</div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead>
                <tr class="text-slate-500 uppercase tracking-widest text-[10px] border-b border-tact-700">
                  <th class="py-3 px-4">#</th>
                  <th class="py-3 px-4">CIP</th>
                  <th class="py-3 px-4">Nombre</th>
                  <th class="py-3 px-4">Rol</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in importData.nomina" :key="p.fila_excel" class="border-b border-tact-800/60 last:border-b-0">
                  <td class="py-3 px-4 text-slate-500">{{ p.nro }}</td>
                  <td class="py-3 px-4 font-mono text-slate-300">{{ p.cip }}</td>
                  <td class="py-3 px-4 text-slate-300">{{ p.nombres }}</td>
                  <td class="py-3 px-4 text-slate-300">{{ p.rol }}</td>
                </tr>
                <tr v-if="!(importData.nomina || []).length">
                  <td colspan="4" class="py-6 text-center text-slate-500 font-mono text-xs">Sin nómina.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-widest text-slate-400 pb-3">Equipos</div>
          <div class="bg-tact-950 border border-tact-700 rounded-xl overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead>
                <tr class="text-slate-500 uppercase tracking-widest text-[10px] border-b border-tact-700">
                  <th class="py-3 px-4">#</th>
                  <th class="py-3 px-4">Portador</th>
                  <th class="py-3 px-4">Tipo</th>
                  <th class="py-3 px-4">N° serie</th>
                  <th class="py-3 px-4">Origen</th>
                  <th class="py-3 px-4">Salida</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="e in importData.equipos" :key="e.fila_excel" class="border-b border-tact-800/60 last:border-b-0">
                  <td class="py-3 px-4 text-slate-500">{{ e.nro }}</td>
                  <td class="py-3 px-4 font-mono text-slate-300">{{ e.cip_portador }}</td>
                  <td class="py-3 px-4 text-slate-300">{{ e.tipo_equipo }}</td>
                  <td class="py-3 px-4 font-mono text-slate-300">{{ e.numero_serie }}</td>
                  <td class="py-3 px-4 text-slate-300">{{ e.origen }}</td>
                  <td class="py-3 px-4 font-mono text-slate-400">{{ e.hora_salida }}</td>
                </tr>
                <tr v-if="!(importData.equipos || []).length">
                  <td colspan="6" class="py-6 text-center text-slate-500 font-mono text-xs">Sin equipos.</td>
                </tr>
              </tbody>
            </table>
          </div>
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

const personal = ref([])
const inventario = ref([])

function volver() {
  router.push('/operaciones/comisiones')
}

function reset() {
  importData.value = null
  importError.value = ''
}

async function cargarCatalogo() {
  try {
    // Sin `cargarTodo` el catálogo de importación solo resolvía los primeros
    // 1000 equipos y las nóminas con CIP de personal faltante fallaban.
    const [pe, inv] = await Promise.all([
      cargarTodo('/personal/personal/'),
      cargarTodo('/armamento/equipamiento/'),
    ])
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
    const { data } = await operacionesApi.importarComision(archivo)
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
    const porCip = (cip) => personal.value.find((p) => String(p.cip) === String(cip))?.id
    const responsableId = porCip(cab.responsable_cip)
    const autorizadoId = porCip(cab.autorizado_por_cip)
    if (!responsableId || !autorizadoId) {
      importError.value = 'No se pudieron ubicar los CIP de responsable/autorizado.'
      return
    }

    const comision = (await operacionesApi.crearComision({
      codigo: cab.codigo,
      destino: cab.destino,
      departamento: cab.departamento,
      provincia: cab.provincia,
      fecha_inicio: cab.fecha_inicio,
      fecha_fin_prevista: cab.fecha_fin_prevista || null,
      motivo: cab.motivo || '',
      responsable: Number(responsableId),
      autorizado_por: Number(autorizadoId),
      documento_autorizacion: cab.documento_autorizacion || '',
      observaciones: cab.observaciones || '',
    })).data
    if ((importData.value.equipos || []).length) {
      const movimientos = importData.value.equipos.map((e) => ({
        personal_id: porCip(e.cip_portador),
        equipamiento_id: inventario.value.find(
          (eq) => String(eq.numero_serie) === String(e.numero_serie)
        )?.id,
        origen: e.origen || 'AFECTADO',
        motivo_excepcion: e.motivo || '',
      }))
      if (movimientos.some((m) => !m.personal_id || !m.equipamiento_id)) {
        importError.value = 'Algunos CIP portadores o números de serie no pudieron resolverse.'
        return
      }
      await operacionesApi.iniciarComision(comision.id, {
        autorizado_por_id: Number(autorizadoId),
        movimientos,
      })
    }
    volver()
  } catch (e) {
    importError.value = e.response?.data?.error?.join(' · ') || e.response?.data?.motivo || 'Error al insertar la comisión.'
  } finally {
    cargando.value = false
  }
}
</script>