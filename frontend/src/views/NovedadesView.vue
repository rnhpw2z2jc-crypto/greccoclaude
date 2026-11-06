<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <div class="t-kicker mb-1">Control de regularización</div>
        <h2 class="t-head">Novedades</h2>
        <p class="mt-1 text-sm text-slate-400 max-w-2xl">
          Accesorios y elementos faltantes reportados en las afectaciones, con el
          cronómetro de regularización de 7 días y el acta de compromiso para
          hacerlos firmar.
        </p>
      </div>
      <div class="flex items-center gap-2">
        <button
          class="px-3 py-2 rounded-lg bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 text-xs font-bold uppercase tracking-widest transition"
          @click="cargar"
        >
          ↻ Recargar
        </button>
        <button
          class="px-4 py-2 rounded-lg bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 text-xs font-bold uppercase tracking-widest transition shadow-glow-sm"
          @click="abrirNovedad"
        >
          + Registrar novedad
        </button>
      </div>
    </div>

    <!-- Tarjetas de resumen -->
    <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
      <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
        <div class="t-kicker mb-1.5">Novedades abiertas</div>
        <div class="font-display text-4xl font-bold text-white">{{ novedades.length }}</div>
      </div>
      <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
        <div class="t-kicker mb-1.5">Vencidas (&gt; {{ plazoDias }}d)</div>
        <div class="font-display text-4xl font-bold text-rose-400">{{ vencidas }}</div>
      </div>
      <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
        <div class="t-kicker mb-1.5">En plazo</div>
        <div class="font-display text-4xl font-bold text-emerald-400">{{ enPlazo }}</div>
      </div>
    </div>

    <!-- ══════════════ ACTA DE COMPROMISO ══════════════ -->
    <section class="bg-tact-900/90 border border-sigarm-500/30 rounded-xl overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-3 px-5 py-4 border-b border-tact-700">
        <div>
          <div class="t-kicker mb-1">Respaldo digital + firma física</div>
          <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">
            Acta de Compromiso
          </h3>
          <p class="text-xs text-slate-400 mt-1 max-w-2xl">
            Genera el acta con las novedades y devuelve el PDF para imprimir y
            recoger la firma de cada efectivo. Queda guardada en el sistema con
            {{ plazoDias }} días de plazo.
          </p>
        </div>
        <button
          class="px-4 py-2.5 rounded-lg bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 text-xs font-bold uppercase tracking-widest transition shadow-glow-sm disabled:opacity-50 disabled:cursor-not-allowed"
          :disabled="!convocatoria.length || emitiendo"
          @click="emitirActa"
        >
          {{ emitiendo ? 'Emitiendo…' : `Emitir acta (${seleccionados.length || convocatoria.length})` }}
        </button>
      </div>

      <div class="p-5 pt-0">
        <label class="block">
          <span class="t-kicker mb-1.5 !text-[10px] block">
            Encargado que constata la falta y concede el plazo
          </span>
          <select
            v-model="encargadoId"
            class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500 transition"
          >
            <option :value="''">
              Automático (encargado de la afectación más reciente)
            </option>
            <option v-for="e in encargados" :key="e.id" :value="e.id">
              {{ e.grado }} {{ e.apellidos }}, {{ e.nombres }} — CIP {{ e.cip }}
            </option>
          </select>
        </label>
        <p class="mt-1.5 text-[11px] text-slate-500">
          Figurará en el campo «Emitida por» del acta y suscribirá el documento.
        </p>
      </div>

      <div class="p-5 space-y-4">
        <!-- Convocados -->
        <div>
          <div class="t-kicker mb-2 !text-[10px]">Convocados a firmar</div>
          <div v-if="!convocatoria.length" class="text-sm text-slate-500 italic">
            Nadie tiene novedades abiertas ni devoluciones vencidas.
          </div>
          <div v-else class="space-y-2">
            <label
              v-for="e in convocatoria"
              :key="e.personal_id"
              class="flex items-start gap-3 rounded-lg border px-4 py-2.5 cursor-pointer transition"
              :class="estaSeleccionado(e.personal_id)
                ? 'border-sigarm-500/50 bg-sigarm-500/5'
                : 'border-tact-700 bg-tact-950/40 hover:border-tact-600'"
            >
              <input
                v-model="seleccionados"
                type="checkbox"
                :value="e.personal_id"
                class="mt-0.5 w-4 h-4 accent-sigarm-500"
              />
              <span class="min-w-0">
                <span class="block text-sm text-slate-200">
                  {{ e.apellidos }}, {{ e.nombres }}
                  <span class="text-slate-500 font-mono text-xs">· CIP {{ e.cip }}</span>
                </span>
                <span class="block text-[11px] text-slate-500 mt-0.5">
                  {{ e.grado }} · {{ e.equipos_pendientes }} equipo(s) ·
                  <span v-if="e.dias_pendientes_max">{{ e.dias_pendientes_max }} día(s) sin regularizar</span>
                  <span v-if="e.devolucion_vencida" class="text-rose-400"> · devolución vencida</span>
                </span>
                <span v-if="e.observacion" class="block text-[11px] text-amber-300/90 mt-1">
                  {{ e.observacion }}
                </span>
              </span>
            </label>
            <button
              class="text-[10px] font-bold uppercase tracking-widest text-slate-500 hover:text-sigarm-400 transition"
              @click="seleccionados = seleccionados.length === convocatoria.length ? [] : convocatoria.map((e) => e.personal_id)"
            >
              {{ seleccionados.length === convocatoria.length ? 'Deseleccionar todos' : 'Seleccionar todos' }}
            </button>
          </div>
        </div>

        <!-- Actas emitidas -->
        <div v-if="actas.length" class="border-t border-tact-700/60 pt-4">
          <div class="t-kicker mb-2 !text-[10px]">Actas emitidas</div>
          <div class="space-y-2">
            <div
              v-for="a in actas"
              :key="a.id"
              class="rounded-lg border border-tact-700 bg-tact-950/40"
            >
              <div class="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                <div class="min-w-0">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="font-display text-sm font-bold text-white">{{ a.codigo }}</span>
                    <span
                      class="inline-flex px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-widest border"
                      :class="a.estado === 'CERRADA'
                        ? 'bg-emerald-500/10 border-emerald-500/40 text-emerald-400'
                        : 'bg-amber-500/10 border-amber-500/40 text-amber-300'"
                    >
                      {{ a.estado_label }}
                    </span>
                  </div>
                  <div class="text-[11px] text-slate-500 font-mono mt-1">
                    Emitida {{ fecha(a.fecha_emision) }} · límite {{ fecha(a.fecha_limite) }}
                    · {{ a.total_firmados }}/{{ a.total_participantes }} firmadas
                  </div>
                  <div v-if="a.encargado_texto" class="text-[11px] text-slate-400 mt-1">
                    Encargado: {{ a.encargado_texto }}
                  </div>
                </div>
                <div class="flex items-center gap-2">
                  <button
                    class="px-3 py-2 rounded-lg bg-sigarm-500/15 border border-sigarm-500/40 text-sigarm-400 text-[10px] font-bold uppercase tracking-widest hover:bg-sigarm-500/25 transition"
                    @click="descargarPdf(a)"
                  >
                    ⭳ PDF
                  </button>
                  <button
                    class="px-3 py-2 rounded-lg bg-tact-800 border border-tact-600 text-slate-300 text-[10px] font-bold uppercase tracking-widest hover:bg-tact-700 transition"
                    @click="toggleDetalle(a.id)"
                  >
                    {{ abierto === a.id ? 'Ocultar' : 'Firmas' }}
                  </button>
                </div>
              </div>

              <!-- Firmantes -->
              <div v-if="abierto === a.id" class="border-t border-tact-700/60 px-4 py-3 space-y-2">
                <div
                  v-for="p in a.participantes"
                  :key="p.personal_id"
                  class="flex flex-wrap items-center justify-between gap-3 rounded-lg border px-3 py-2"
                  :class="p.firmado
                    ? 'border-emerald-500/30 bg-emerald-500/5'
                    : 'border-tact-700 bg-tact-950/40'"
                >
                  <div class="min-w-0">
                    <div class="text-sm text-slate-200">
                      {{ p.apellidos }}, {{ p.nombres }}
                      <span class="text-slate-500 font-mono text-xs">· {{ p.cip }}</span>
                    </div>
                    <div class="text-[11px] text-slate-500 mt-0.5">
                      <template v-if="p.firmado">
                        ✓ Firmada el {{ fecha(p.firmado_en) }}
                      </template>
                      <template v-else>
                        {{ p.equipos.length }} equipo(s) · pendiente de firma
                      </template>
                    </div>
                  </div>
                  <button
                    v-if="!p.firmado"
                    class="px-3 py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/40 text-emerald-400 text-[10px] font-bold uppercase tracking-widest hover:bg-emerald-500/20 transition disabled:opacity-50"
                    :disabled="firmando === `${a.id}-${p.personal_id}`"
                    @click="registrarFirma(a, p)"
                  >
                    {{ firmando === `${a.id}-${p.personal_id}` ? 'Registrando…' : 'Registrar firma' }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <div v-if="cargando" class="text-center py-16 text-sm text-slate-500">Cargando novedades…</div>

    <div v-else-if="!novedades.length" class="bg-tact-900/90 border border-tact-700 rounded-xl p-8 text-center">
      <div class="t-kicker mb-1.5 text-emerald-300">Sin novedades</div>
      <p class="text-sm text-slate-300">No hay accesorios ni elementos faltantes pendientes de regularizar.</p>
    </div>

    <div v-else class="space-y-4">
      <article
        v-for="n in novedades"
        :key="n.id"
        class="bg-tact-900/90 border rounded-xl p-5"
        :class="n.vencido ? 'border-rose-500/40' : 'border-tact-700'"
      >
        <div class="flex flex-wrap items-start justify-between gap-4">
          <!-- Efectivo -->
          <div class="min-w-[240px]">
            <div class="flex items-center gap-3">
              <span class="t-kicker">{{ n.cip }}</span>
              <span
                class="inline-flex px-2.5 py-1 rounded text-[10px] font-bold uppercase tracking-widest border"
                :class="n.vencido
                  ? 'bg-rose-500/10 border-rose-500/40 text-rose-400'
                  : 'bg-emerald-500/10 border-emerald-500/40 text-emerald-400'"
              >
                {{ n.vencido ? 'Vencido' : 'En plazo' }}
              </span>
            </div>
            <div class="mt-1 font-display text-lg font-bold text-white">
              {{ n.apellidos }}, {{ n.nombres }}
            </div>
            <div class="text-xs text-slate-500 font-mono mt-0.5">{{ n.grado_nombre }}</div>
          </div>

          <!-- Cronómetro 7 días -->
          <div class="text-right">
            <div class="t-kicker mb-1">Regularización {{ n.plazo_dias }}d</div>
            <div
              class="font-display text-2xl font-bold tabular-nums"
              :class="n.vencido ? 'text-rose-400' : 'text-sigarm-400'"
            >
              {{ n.tiempo_restante_legible }}
            </div>
            <div class="text-[10px] text-slate-500 font-mono mt-0.5">
              límite {{ fecha(n.fecha_limite_regularizacion) }}
            </div>
          </div>
        </div>

        <!-- Cronómetro barra de progreso -->
        <div class="mt-4">
          <div class="h-1.5 rounded-full bg-tact-800 overflow-hidden">
            <div
              class="h-full rounded-full transition-all"
              :class="n.vencido ? 'bg-rose-500' : 'bg-sigarm-500'"
              :style="{ width: `${progreso(n)}%` }"
            ></div>
          </div>
          <div class="mt-1.5 flex justify-between text-[10px] font-mono text-slate-500">
            <span>Inicio: {{ fecha(n.fecha_inicio_novedad) }}</span>
            <span>{{ n.dias_restantes >= 0 ? `faltan ${n.dias_restantes}d` : `+${Math.abs(n.dias_restantes)}d vencida` }} de {{ n.plazo_dias }}d</span>
          </div>
        </div>

        <!-- Faltante reportado -->
        <div class="mt-4 border-t border-tact-700/60 pt-3">
          <div class="t-kicker mb-1.5 !text-[10px]">Faltante reportado</div>

          <!-- Faltantes detectados al internar: uno por uno, con su tipo y cantidad -->
          <ul v-if="n.faltantes?.length" class="space-y-1.5 mb-2">
            <li
              v-for="f in n.faltantes"
              :key="f.id"
              class="flex flex-wrap items-baseline gap-x-2 text-sm text-slate-200"
            >
              <span
                class="border border-amber-500/40 bg-amber-500/10 rounded px-1.5 py-0.5 text-[10px] uppercase tracking-widest font-semibold text-amber-300 shrink-0"
              >{{ f.tipo_label }}</span>
              <span v-if="f.cantidad > 1" class="font-mono text-amber-300">{{ f.cantidad }} ×</span>
              <span>{{ f.descripcion }}</span>
            </li>
          </ul>

          <!-- Texto libre escrito en las afectaciones (sin doble conteo) -->
          <ul v-if="n.observaciones_afectaciones?.length" class="space-y-1">
            <li
              v-for="(o, k) in n.observaciones_afectaciones"
              :key="`obs-${k}`"
              class="text-sm text-slate-200 leading-relaxed"
            >{{ o }}</li>
          </ul>

          <p v-else-if="!n.faltantes?.length && n.observacion" class="text-sm text-slate-200 leading-relaxed">
            {{ n.observacion }}
          </p>
          <p v-else-if="!n.faltantes?.length" class="text-sm text-slate-500 italic">
            Sin observación en la afectación activa.
          </p>
          <p v-if="n.equipamiento" class="mt-1.5 text-xs text-slate-500 font-mono">
            Equipo: {{ n.equipamiento }}
          </p>
        </div>

        <!-- Acción -->
        <div class="mt-4 border-t border-tact-700/60 pt-3 flex justify-end">
          <button
            class="px-4 py-2 rounded-lg bg-sigarm-500/15 border border-sigarm-500/40 text-sigarm-400 text-xs font-bold uppercase tracking-widest hover:bg-sigarm-500/25 transition"
            :disabled="procesando === n.id"
            @click="regularizar(n)"
          >
            {{ procesando === n.id ? 'Regularizando…' : 'Marcar como regularizado' }}
          </button>
        </div>
      </article>
    </div>

    <!-- Modal: Registrar novedad manual -->
    <div v-if="modalNovedad" class="fixed inset-0 bg-black/70 backdrop-blur-sm grid place-items-center p-4 z-50 overflow-y-auto">
      <div class="bg-tact-900 border border-tact-700 rounded-2xl w-full max-w-xl shadow-glow my-8">
        <div class="relative border-b border-tact-700 px-6 py-4 flex items-center justify-between">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-sigarm-500 to-transparent"></div>
          <div>
            <h3 class="font-display text-lg font-bold uppercase tracking-widest text-white">Registrar novedad</h3>
            <p class="text-[11px] text-slate-500 mt-0.5">Faltante detectado en el control diario (sin internamiento).</p>
          </div>
          <button class="text-slate-500 hover:text-white" @click="cerrarNovedad">✕</button>
        </div>
        <div class="p-6 space-y-4">
          <div v-if="errorNovedad" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">
            {{ errorNovedad }}
          </div>

          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Efectivo *</label>
            <select-busqueda
              v-model="formNovedad.personal_id"
              :options="opcionesPersonal"
              placeholder="Buscar efectivo (nombre, CIP, DNI)…"
            />
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div class="sm:col-span-2">
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Tipo de novedad *</label>
              <select
                v-model="formNovedad.tipo"
                class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500"
              >
                <option v-for="t in tiposNovedad" :key="t.value" :value="t.value">{{ t.label }}</option>
              </select>
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Cantidad</label>
              <input
                v-model.number="formNovedad.cantidad"
                type="number"
                min="1"
                class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 font-mono focus:outline-none focus:border-sigarm-500"
              />
            </div>
          </div>

          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">¿Qué falta? *</label>
            <input
              v-model="formNovedad.descripcion"
              maxlength="200"
              placeholder="Ej: falta correa portafusil, falta cargador, etc."
              class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500"
            />
          </div>

          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">
              Equipo específico <span class="normal-case text-slate-500">(opcional)</span>
            </label>
            <select
              v-model="formNovedad.equipamiento_id"
              class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:border-sigarm-500 disabled:opacity-50"
              :disabled="!formNovedad.personal_id || cargandoEquipos"
            >
              <option :value="null">
                {{ cargandoEquipos ? 'Cargando equipos…' : 'Sin equipo específico' }}
              </option>
              <option v-for="e in equiposEfectivo" :key="e.id" :value="e.equipamiento">
                {{ e.equipamiento_descripcion }}
              </option>
            </select>
            <p v-if="formNovedad.personal_id && !equiposEfectivo.length && !cargandoEquipos" class="mt-1.5 text-[11px] text-slate-500">
              El efectivo no tiene equipamiento en afectación activa.
            </p>
          </div>

          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Observaciones</label>
            <textarea
              v-model="formNovedad.observaciones"
              rows="2"
              class="w-full rounded-lg bg-tact-950 border border-tact-700 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-sigarm-500"
            ></textarea>
          </div>

          <div class="flex justify-end gap-2 pt-1">
            <button class="font-display uppercase tracking-widest text-xs font-bold bg-tact-800 hover:bg-tact-700 border border-tact-600 text-slate-300 rounded-lg px-4 py-2.5" @click="cerrarNovedad">Cancelar</button>
            <button
              class="font-display uppercase tracking-widest text-sm font-bold bg-sigarm-600 hover:bg-sigarm-500 text-tact-950 rounded-lg px-6 py-2.5 transition disabled:opacity-50 disabled:cursor-not-allowed"
              :disabled="guardandoNovedad || !formNovedad.personal_id || !formNovedad.descripcion.trim()"
              @click="guardarNovedad"
            >
              {{ guardandoNovedad ? 'Registrando…' : 'Registrar novedad' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import http, { cargarTodo } from '../api/http'
import SelectBusqueda from '../components/SelectBusqueda.vue'

const novedades = ref([])
const convocatoria = ref([])
const actas = ref([])
const encargados = ref([])
const seleccionados = ref([])
const encargadoId = ref('')

const cargando = ref(false)
const procesando = ref(null)
const emitiendo = ref(false)
const firmando = ref(null)
const abierto = ref(null)

// ── Registro manual de novedad (control diario) ──
const modalNovedad = ref(false)
const guardandoNovedad = ref(false)
const errorNovedad = ref('')
const personal = ref([])
const equiposEfectivo = ref([])
const cargandoEquipos = ref(false)

const tiposNovedad = [
  { value: 'MUNICION', label: 'Munición' },
  { value: 'ACCESORIO', label: 'Accesorio faltante' },
  { value: 'ACCESORIO_DISTINTO', label: 'Accesorio distinto al establecido' },
  { value: 'EQUIPO', label: 'Equipo incompleto' },
  { value: 'DOCUMENTACION', label: 'Documentación' },
  { value: 'ESTADO_MAL', label: 'Mal estado / defecto' },
  { value: 'OTRO', label: 'Otro' },
]

const formNovedad = ref({
  personal_id: '',
  tipo: 'ACCESORIO',
  cantidad: 1,
  descripcion: '',
  equipamiento_id: null,
  observaciones: '',
})

const opcionesPersonal = computed(() =>
  personal.value.map((p) => ({
    value: p.id,
    label: `${p.apellidos}, ${p.nombres} — CIP ${p.cip}${p.dni ? ` · DNI ${p.dni}` : ''}`,
  }))
)

const plazoDias = computed(() => novedades.value[0]?.plazo_dias ?? 7)
const vencidas = computed(() => novedades.value.filter((n) => n.vencido).length)
const enPlazo = computed(() => novedades.value.filter((n) => !n.vencido).length)

watch(
  () => formNovedad.value.personal_id,
  async (id) => {
    formNovedad.value.equipamiento_id = null
    equiposEfectivo.value = []
    if (!id) return
    cargandoEquipos.value = true
    try {
      const { data } = await http.get(`/afectaciones/afectaciones/por-personal/${id}/`)
      equiposEfectivo.value = (data.results || data).filter((a) => a.equipamiento)
    } catch (e) {
      equiposEfectivo.value = []
    } finally {
      cargandoEquipos.value = false
    }
  }
)

async function abrirNovedad() {
  errorNovedad.value = ''
  equiposEfectivo.value = []
  formNovedad.value = {
    personal_id: '',
    tipo: 'ACCESORIO',
    cantidad: 1,
    descripcion: '',
    equipamiento_id: null,
    observaciones: '',
  }
  modalNovedad.value = true
  if (!personal.value.length) {
    try {
      personal.value = await cargarTodo('/personal/personal/')
    } catch (e) {
      console.error(e)
    }
  }
}

function cerrarNovedad() {
  modalNovedad.value = false
}

async function guardarNovedad() {
  errorNovedad.value = ''
  const d = formNovedad.value
  if (!d.personal_id) {
    errorNovedad.value = 'Seleccione el efectivo al que se le constata el faltante.'
    return
  }
  if (!d.descripcion.trim()) {
    errorNovedad.value = 'Describa qué falta.'
    return
  }

  guardandoNovedad.value = true
  try {
    await http.post('/personal/personal/registrar-novedad/', {
      personal_id: d.personal_id,
      tipo: d.tipo,
      descripcion: d.descripcion.trim(),
      cantidad: d.cantidad || 1,
      ...(d.equipamiento_id ? { equipamiento_id: d.equipamiento_id } : {}),
      observaciones: d.observaciones,
    })
    modalNovedad.value = false
    await cargar()
  } catch (e) {
    errorNovedad.value =
      e.response?.data?.error?.join?.(', ') ||
      e.response?.data?.error ||
      'No se pudo registrar la novedad.'
  } finally {
    guardandoNovedad.value = false
  }
}

function progreso(n) {
  const plazo = n.plazo_horas || (n.plazo_dias || 7) * 24
  return Math.min(100, Math.max(2, (n.horas_transcurridas / plazo) * 100))
}

function estaSeleccionado(id) {
  return seleccionados.value.includes(id)
}

async function cargar() {
  cargando.value = true
  try {
    const [nov, conv, acts, enc] = await Promise.all([
      http.get('/personal/personal/novedades/'),
      http.get('/personal/personal/acta-compromiso/convocatoria/'),
      http.get('/personal/personal/actas-compromiso/'),
      http.get('/personal/personal/encargados/'),
    ])
    novedades.value = nov.data || []
    convocatoria.value = conv.data || []
    actas.value = acts.data || []
    encargados.value = enc.data || []
    // Por defecto se convoca a todos los elegibles.
    seleccionados.value = convocatoria.value.map((e) => e.personal_id)
  } catch (e) {
    console.error(e)
  } finally {
    cargando.value = false
  }
}

async function emitirActa() {
  if (!seleccionados.value.length) {
    alert('Seleccione al menos un efectivo para convocar.')
    return
  }
  const texto =
    `¿Emitir el acta de compromiso con ${seleccionados.value.length} efectivo(s)?\n\n` +
    `Se generará con ${plazoDias.value} días de plazo y quedará registrada en el sistema.`
  if (!confirm(texto)) return

  emitiendo.value = true
  try {
    const { data } = await http.post('/personal/personal/emitir-acta-compromiso/', {
      personal_ids: seleccionados.value,
      plazo_dias: plazoDias.value,
      ...(encargadoId.value ? { encargado_id: Number(encargadoId.value) } : {}),
    })
    // Abre el detalle de la acta recién emitida.
    abierto.value = data.id
    await cargar()
  } catch (e) {
    alert(e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'No se pudo emitir el acta.')
  } finally {
    emitiendo.value = false
  }
}

async function registrarFirma(acta, participante) {
  if (!confirm(
    `¿Registrar la firma de ${participante.apellidos}, ${participante.nombres} (CIP ${participante.cip})?\n\n` +
    'El acta se cerrará automáticamente cuando todos hayan firmado.'
  )) return

  const clave = `${acta.id}-${participante.personal_id}`
  firmando.value = clave
  try {
    await http.post(`/personal/personal/${acta.id}/acta-compromiso/firmar/`, {
      personal_id: participante.personal_id,
    })
    await cargar()
  } catch (e) {
    alert(e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'No se pudo registrar la firma.')
  } finally {
    firmando.value = null
  }
}

function descargarPdf(acta) {
  // El navegador abre/guarda el PDF con el token de sesión ya establecido.
  window.open(`/api/personal/personal/${acta.id}/acta-compromiso/pdf/`, '_blank')
}

function toggleDetalle(actaId) {
  abierto.value = abierto.value === actaId ? null : actaId
}

async function regularizar(n) {
  if (!confirm(
    `¿Confirmar la regularización de ${n.apellidos}, ${n.nombres} (CIP ${n.cip})?\n\n` +
    `Se cerrará el cronómetro de ${n.plazo_dias} días. La observación en la afectación ` +
    'se conserva como historial.'
  )) return

  procesando.value = n.id
  try {
    await http.post(`/personal/personal/${n.id}/regularizar/`)
    // Refresca la lista (el servidor ordena vencidas primero)
    await cargar()
  } catch (e) {
    alert(e.response?.data?.error?.join?.(', ') || e.response?.data?.error || 'No se pudo regularizar.')
  } finally {
    procesando.value = null
  }
}

function fecha(f) {
  if (!f) return '—'
  const d = new Date(f)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString('es-PE', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

onMounted(cargar)
</script>
