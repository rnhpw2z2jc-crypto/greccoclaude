<template>
  <div class="space-y-6">
    <!-- Encabezado -->
    <div>
      <div class="t-kicker mb-1">Fichas técnicas</div>
      <h2 class="t-head">Área Técnica</h2>
      <p class="mt-1 text-sm text-slate-400 max-w-2xl">
        Cartilla técnica del equipamiento a nuestro cargo, organizada por tipo de
        material con sus características de fábrica y estado operativo actual.
      </p>
    </div>

    <!-- Barra de herramientas -->
    <div class="flex flex-wrap gap-3">
      <input
        v-model="busqueda"
        type="search"
        placeholder="Buscar por tipo, fabricante o modelo…"
        class="flex-1 min-w-[260px] rounded-lg bg-tact-900/90 border border-tact-700 px-4 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 transition"
      />
      <select
        v-model="filtroEstado"
        class="rounded-lg bg-tact-900/90 border border-tact-700 px-4 py-2.5 text-sm text-slate-300 focus:outline-none focus:border-sigarm-500"
      >
        <option value="">Todos los estados</option>
        <option value="DISPONIBLE">Disponibles</option>
        <option value="ASIGNADO">Asignados</option>
        <option value="MANTENIMIENTO">Mantenimiento</option>
        <option value="INTERNADO">Internado</option>
        <option value="BAJA">Baja</option>
      </select>
      <button class="btn-sec" @click="cargar">↻ Recargar</button>
    </div>

    <!-- Carga / error / vacío -->
    <div v-if="cargando" class="text-center py-16 text-sm text-slate-500">Cargando cartillas técnicas…</div>
    <div v-else-if="error" class="border border-rose-500/30 bg-rose-500/5 rounded-xl p-6 text-center">
      <p class="t-kicker !text-rose-300">No se pudo cargar</p>
      <p class="mt-1 text-sm text-slate-300">{{ error }}</p>
      <button class="btn-sec mt-4" @click="cargar">Reintentar</button>
    </div>
    <div v-else-if="!cartillas.length" class="text-center py-16 text-sm text-slate-500">
      Sin cartillas para los criterios seleccionados.
    </div>

    <!-- Grilla de cartillas por TIPO -->
    <div v-else class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
      <article
        v-for="c in cartillas"
        :key="c.id"
        class="bg-tact-900/95 border border-tact-700 rounded-2xl p-5 flex flex-col gap-4 hover:border-sigarm-500/40 transition group"
      >
        <!-- Cabecera: ilustración + nombre + total -->
        <div class="flex items-center gap-4">
          <div v-html="ilustracion(c)" class="w-24 h-24 shrink-0"></div>
          <div class="min-w-0">
            <h3 class="font-display font-bold uppercase tracking-wide text-slate-100 leading-snug">
              {{ c.nombre }}
            </h3>
            <span class="mt-1 inline-block rounded-md text-[10px] font-mono font-bold px-2 py-0.5 bg-tact-800 border border-tact-700 text-slate-400">
              {{ c.total }} {{ c.total === 1 ? 'unidad' : 'unidades' }}
            </span>
          </div>
        </div>

        <!-- Ficha técnica de fábrica -->
        <dl class="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
          <template v-for="(v, k) in c.especificaciones">
            <dt class="text-slate-500 uppercase tracking-wider flex items-center gap-1">
              {{ k }}
            </dt>
            <dd class="text-slate-200 font-medium text-right">{{ v }}</dd>
          </template>
        </dl>

        <!-- Descripción técnica completa -->
        <div class="border-t border-tact-700/60 pt-3">
          <div class="t-kicker mb-1.5 !text-[10px]">Descripción técnica</div>
          <p class="text-xs text-slate-300 leading-relaxed max-h-28 overflow-y-auto pr-1">
            {{ c.descripcion || 'Sin descripción técnica registrada para este tipo.' }}
          </p>
          <p v-if="c.marcas.length || c.modelos.length" class="mt-2 text-[11px] text-slate-500">
            <span v-if="c.fabricante" class="font-medium text-slate-300">{{ c.fabricante }}</span>
            <span v-if="c.marcas.length"> · {{ c.marcas.join(', ') }}</span>
            <span v-if="c.modelos.length"> · {{ c.modelos.join(', ') }}</span>
          </p>
        </div>

        <!-- Resumen por estado -->
        <div class="mt-auto grid grid-cols-2 gap-2 border-t border-tact-700/60 pt-3 text-center text-xs">
          <div class="rounded-lg bg-tact-800/80 border border-tact-700 py-2">
            <span class="font-mono font-bold text-slate-100">{{ c.estados['DISPONIBLE'] || 0 }}</span>
            <span class="block text-[9px] uppercase tracking-wider text-slate-500 mt-0.5">Disponibles</span>
          </div>
          <div class="rounded-lg bg-tact-800/80 border border-tact-700 py-2">
            <span class="font-mono font-bold text-slate-100">{{ c.estados['ASIGNADO'] || 0 }}</span>
            <span class="block text-[9px] uppercase tracking-wider text-slate-500 mt-0.5">Asignados</span>
          </div>
        </div>
      </article>
    </div>

    <!-- Contador global -->
    <div class="text-center text-xs font-mono text-slate-500">
      {{ cartillas.length }} fichas técnicas · {{ totalUnidades }} unidades en inventario
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '../api/http'

const resumen = ref([])
const tipos = ref([])
const busqueda = ref('')
const filtroEstado = ref('')
const cargando = ref(true)
const error = ref('')

function ilustracion(c) {
  const paleta = ['#10b981', '#38bdf8', '#a78bfa']
  const col = paleta[Number(c.id) % paleta.length]
  const S = `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg" class="w-full h-full" aria-hidden="true">
    <defs>
      <linearGradient id="g${c.id}" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="${col}" stop-opacity="0.9"/>
        <stop offset="1" stop-color="#0f172a" stop-opacity="0.9"/>
      </linearGradient>
    </defs>
    <rect x="2" y="2" width="96" height="96" rx="18" fill="url(#g${c.id})" opacity="0.18"/>
    ${c.svg}
  </svg>`
  return S
}

// Dibujo técnico SVG por tipo (según id y nombre del catálogo)
function svgDeTipo(t) {
  const n = t.nombre.trim().toLowerCase()
  if (n.includes('casco')) return `<path d="M22 55 Q22 28 50 26 Q78 28 78 55 L70 55 Q70 42 50 42 Q30 42 30 55 Z" fill="none" stroke="#10b981" stroke-width="3" stroke-linejoin="round"/><path d="M22 55 L14 52 M78 55 L86 52 M22 55 L30 62 M78 55 L70 62" stroke="#10b981" stroke-width="2" opacity="0.7"/>`
  if (n.includes('placa')) return `<rect x="28" y="24" width="44" height="52" rx="8" fill="none" stroke="#38bdf8" stroke-width="3"/><path d="M38 30h24M38 40h24M38 50h24M38 60h18" stroke="#38bdf8" stroke-width="2" opacity="0.6"/>`
  if (n.includes('fusil')) return `<path d="M20 62 L38 56 L52 50 L60 44 L76 40 L84 50 L60 56 L50 62 L38 68 Z" fill="none" stroke="#a78bfa" stroke-width="3" stroke-linejoin="round"/><path d="M52 50 L56 36 M60 44 L72 30" stroke="#a78bfa" stroke-width="2" opacity="0.7"/>`
  if (n.includes('mira')) return `<rect x="24" y="36" width="52" height="26" rx="5" fill="none" stroke="#f59e0b" stroke-width="3"/><path d="M36 30 v12 M64 30 v12 M36 56 v12 M64 56 v12" stroke="#f59e0b" stroke-width="2"/><circle cx="50" cy="49" r="4" fill="#f59e0b"/>`
  if (n.includes('linterna')) return `<rect x="28" y="42" width="34" height="16" rx="4" fill="none" stroke="#38bdf8" stroke-width="3"/><path d="M62 44 h10 a4 4 0 0 1 0 12 h-10" fill="none" stroke="#38bdf8" stroke-width="3"/><path d="M72 50 h12" stroke="#fbbf24" stroke-width="3" stroke-linecap="round"/>`
  if (n.includes('chaleco') || n.includes('balistic')) return `<path d="M32 26 L68 26 L74 42 L62 72 L50 78 L38 72 L26 42 Z" fill="none" stroke="#10b981" stroke-width="3" stroke-linejoin="round"/><path d="M50 34 L50 70" stroke="#10b981" stroke-width="2" opacity="0.6"/>`
  if (n.includes('escudo')) return `<path d="M50 16 L80 26 V48 C80 68 66 78 50 84 C34 78 20 68 20 48 V26 Z" fill="none" stroke="#a78bfa" stroke-width="3" stroke-linejoin="round"/><path d="M50 28 V74" stroke="#a78bfa" stroke-width="2" opacity="0.6"/>`
  if (n.includes('grillete') || n.includes('grillo')) return `<circle cx="38" cy="50" r="16" fill="none" stroke="#f59e0b" stroke-width="3"/><circle cx="62" cy="50" r="16" fill="none" stroke="#f59e0b" stroke-width="3"/><path d="M42 62 a8 8 0 0 0 16 0" stroke="#f59e0b" stroke-width="3" fill="none"/>`
  return `<circle cx="50" cy="50" r="24" fill="none" stroke="#64748b" stroke-width="3"/><path d="M50 38 v24 M38 50 h24" stroke="#64748b" stroke-width="3"/>`
}

// Características de fábrica por tipo (catálogo técnico SIGARM)
const fichasBase = {
  CASCO: { 'Estándar': 'NIJ III-A', 'Protección': 'Balística / Impacto', 'Material': 'Aramida / Balística', 'Clase': 'Casco Táctico' },
  PLACA: { 'Estándar': 'NIJ III (RF2)', 'Protección': 'Balística', 'Material': 'PE / Cerámica', 'Clase': 'Placa Balística' },
  FUSIL: { 'Calibre': '5.56×45 / 7.62×39', 'Sistema': 'Gas (pistón)', 'Alcance': '300–600 m', 'Clase': 'Fusil de Asalto' },
  MIRA: { 'Tipo': 'Reflex / Holográfica', 'Aumento': '1× / 4×', 'Retícula': 'Punto / Chevron', 'Clase': 'Óptica Táctica' },
  LINTERNA: { 'Flujo': '800–1200 lm', 'Batería': 'Recargable 18650', 'Mater/Resist': 'Aluminio / IPX-7', 'Clase': 'Iluminación' },
  PLACA_OTRO: { 'Estándar': 'NIJ III / IV', 'Protección': 'Balística', 'Material': 'Híbrido', 'Clase': 'Protección' },
}

function fichasDeTipo(t) {
  const n = t.nombre.trim().toLowerCase()
  if (n.includes('casco')) return { ...fichasBase.CASCO }
  if (n.includes('placa')) return { ...fichasBase.PLACA }
  if (n.includes('fusil')) return { ...fichasBase.FUSIL }
  if (n.includes('mira')) return { ...fichasBase.MIRA }
  if (n.includes('linterna')) return { ...fichasBase.LINTERNA }
  return { ...fichasBase.PLACA_OTRO, Clase: n }
}

const cartillas = computed(() => {
  const q = busqueda.value.trim().toLowerCase()
  const token = q.split(/\s+/).filter(Boolean)
  return resumen.value
    .map((t) => {
      return {
        id: t.tipo,
        nombre: t.nombre,
        descripcion: t.descripcion || '',
        total: t.total,
        estados: t.estados || {},
        svg: svgDeTipo(t),
        especificaciones: fichasDeTipo(t),
        modelos: t.modelos || [],
        marcas: t.marcas || [],
        fabricante: t.descripcion || '',
      }
    })
    .filter((c) => {
      if (filtroEstado.value) {
        const interes = Object.keys(c.estados).filter((k) => c.estados[k] > 0)
        if (!interes.includes(filtroEstado.value)) return false
      }
      if (!token.length) return true
      const etiqueta = [c.nombre, c.descripcion, c.modelos.join(' '), c.marcas.join(' ')]
        .join(' ')
        .toLowerCase()
      return token.every((tok) => etiqueta.includes(tok))
    })
    .sort((a, b) => a.nombre.localeCompare(b.nombre))
})

const totalUnidades = computed(() => resumen.value.reduce((acc, t) => acc + (t.total || 0), 0))

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    // `resumen` trae los agregados por tipo ya calculados en la base de datos.
    // Antes se pedía `?limit=5000`, parámetro que el backend ignora, por lo que
    // llegaban solo 25 equipos y todas las cartillas mostraban totales en cero.
    const [res, tp] = await Promise.all([
      http.get('/armamento/equipamiento/resumen/'),
      http.get('/armamento/tipos/'),
    ])
    resumen.value = res.data.results || res.data
    tipos.value = tp.data.results || tp.data
  } catch (e) {
    error.value = e?.response?.data?.detail || e.message || 'Error de red.'
  } finally {
    cargando.value = false
  }
}

const reintentar = cargar

onMounted(cargar)
</script>

<style scoped>
.btn-sec {
  @apply inline-flex items-center gap-1.5 bg-tact-800 hover:bg-tact-700 border border-tact-700 px-5 py-2 rounded-lg text-sm font-semibold uppercase tracking-wider text-slate-200 transition;
}
</style>
