<template>
  <div class="space-y-6">
    <!-- KPI grid -->
    <div class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
      <div
        v-for="(kpi, i) in kpis"
        :key="kpi.label"
        class="relative overflow-hidden bg-tact-900/90 border border-tact-700 rounded-xl p-4 shadow-glow-sm hover:border-sigarm-500/50 transition"
      >
        <div class="absolute inset-x-0 top-0 h-0.5" :class="kpi.raíl"></div>
        <div class="grid place-items-center w-9 h-9 rounded-lg mb-3 border" :class="kpi.iconoBox">
          <span class="text-lg">{{ kpi.icono }}</span>
        </div>
        <div class="text-[10px] font-semibold text-slate-400 uppercase tracking-[0.18em]">{{ kpi.label }}</div>
        <div class="mt-1 font-display text-3xl font-bold tabular-nums text-white leading-none" :class="kpi.color">{{ kpi.value }}</div>
      </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <!-- Donut del inventario -->
      <div class="bg-tact-900/90 border border-tact-700 rounded-xl p-5">
        <div class="t-kicker mb-1">Composición del inventario</div>
        <h2 class="font-display text-lg font-bold uppercase tracking-widest text-white mb-4">Disponibilidad global</h2>
        <div class="flex items-center justify-center gap-8 flex-wrap">
          <div class="relative w-40 h-40">
            <svg viewBox="0 0 200 200" class="w-full h-full -rotate-90">
              <circle cx="100" cy="100" r="80" fill="none" stroke="#18362c" stroke-width="22" />
              <circle
                v-for="(seg, i) in donut"
                :key="i"
                cx="100" cy="100" r="80" fill="none"
                :stroke="seg.color" stroke-width="22" stroke-linecap="butt"
                :stroke-dasharray="`${seg.pct} ${100 - seg.pct}`"
                :stroke-dashoffset="seg.offset"
                class="transition-all duration-700"
              />
            </svg>
            <div class="absolute inset-0 grid place-items-center">
              <div class="text-center">
                <div class="font-display text-3xl font-bold text-white leading-none tabular-nums">{{ kpi_total_equipo }}</div>
                <div class="text-[10px] uppercase tracking-widest text-slate-500 mt-1">Total</div>
              </div>
            </div>
          </div>
          <div class="space-y-2.5 min-w-[160px]">
            <div v-for="seg in donut" :key="seg.nombre" class="flex items-center gap-2 text-sm">
              <span class="w-2.5 h-2.5 rounded-sm" :style="{ background: seg.color }"></span>
              <span class="text-slate-400 flex-1">{{ seg.nombre }}</span>
              <span class="font-display font-bold text-white tabular-nums">{{ seg.valor }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Inventario por tipo -->
      <div class="lg:col-span-2 bg-tact-900/90 border border-tact-700 rounded-xl p-5">
        <div class="flex items-center justify-between mb-4">
          <div>
            <div class="t-kicker mb-1">Desglose por clase</div>
            <h2 class="font-display text-lg font-bold uppercase tracking-widest text-white">Inventario por tipo de equipamiento</h2>
          </div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
          <div v-for="r in inventario" :key="r.nombre" class="rounded-lg border border-tact-700 p-4 bg-tact-950/60 hover:border-sigarm-500/40 transition">
            <div class="flex items-center justify-between gap-2">
              <div class="text-xs font-semibold text-slate-300 uppercase tracking-wide truncate">{{ r.nombre }}</div>
              <div class="font-display text-lg font-bold text-white tabular-nums">{{ r.total }}</div>
            </div>
            <div class="mt-2 flex justify-between text-[11px] font-semibold">
              <span class="text-sigarm-400">◈ {{ r.disponible }} disponibles</span>
              <span class="text-sky-400">◈ {{ r.afectado }} afectados</span>
            </div>
            <div class="flex h-1.5 rounded-full bg-tact-700 overflow-hidden mt-2">
              <span class="bg-sigarm-500 transition-all duration-700" :style="{ width: barra(r.disponible, r.total) }"></span>
              <span class="bg-sky-500 transition-all duration-700" :style="{ width: barra(r.afectado, r.total) }"></span>
            </div>
          </div>
        </div>
        <p v-if="!inventario.length" class="text-sm text-slate-500 py-6 text-center font-mono">CARGANDO INVENTARIO…</p>
      </div>
    </div>

    <!-- Últimas afectaciones -->
    <div class="bg-tact-900/90 border border-tact-700 rounded-xl overflow-hidden">
      <div class="flex items-center justify-between px-5 pt-5 pb-3">
        <div>
          <div class="t-kicker mb-1">Últimos movimientos</div>
          <h2 class="font-display text-lg font-bold uppercase tracking-widest text-white">Relación de afectaciones</h2>
        </div>
        <RouterLink to="/afectaciones" class="font-display uppercase tracking-widest text-xs font-bold text-sigarm-400 hover:text-sigarm-500">
          Ver todas →
        </RouterLink>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left">
          <thead>
            <tr class="border-y border-tact-700 text-[10px] font-semibold text-slate-500 uppercase tracking-[0.2em]">
              <th class="py-2.5 px-5">Efectivo</th>
              <th class="py-2.5 px-5">Equipamiento</th>
              <th class="py-2.5 px-5">Estado</th>
              <th class="py-2.5 px-5">Fecha</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in afectaciones" :key="a.id" class="border-b border-tact-800 hover:bg-tact-800/40 last:border-b-0">
              <td class="py-3 px-5">
                <div class="font-medium text-slate-100 text-sm">{{ efectivo(a) }}</div>
                <div class="text-[11px] font-mono text-slate-500">CIP {{ a.personal_cip || '—' }}</div>
              </td>
              <td class="py-3 px-5 text-sm text-slate-300">
                <div>{{ a.equipamiento_descripcion }}</div>
                <div class="text-[11px] font-mono text-slate-500">{{ a.equipamiento_numero_serie }}</div>
              </td>
              <td class="py-3 px-5">
                <badge-estado :estado="a.estado" />
              </td>
              <td class="py-3 px-5 text-sm text-slate-400 whitespace-nowrap font-mono">{{ fecha(a.fecha_afectacion) }}</td>
            </tr>
            <tr v-if="!afectaciones.length">
              <td colspan="4" class="py-8 text-center text-slate-500 font-mono text-sm">CARGANDO…</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import http from '../api/http'
import BadgeEstado from '../components/BadgeEstado.vue'

const kpis = ref([])
const inventario = ref([])
const afectaciones = ref([])
const kpi_total_equipo = ref(0)

const LABELS = [
  ['kpi_total_equipo', 'Total Equipamiento', { icono: '▣', color: 'text-sigarm-400', iconoBox: 'bg-sigarm-500/10 border-sigarm-500/40', raíl: 'bg-gradient-to-r from-sigarm-500 to-sigarm-400' }],
  ['kpi_disponibles', 'Disponibles', { icono: '◈', color: 'text-emerald-400', iconoBox: 'bg-emerald-500/10 border-emerald-500/40', raíl: 'bg-gradient-to-r from-emerald-600 to-emerald-500' }],
  ['kpi_en_mantenimiento', 'En Mantenimiento', { icono: '⚙', color: 'text-amber-400', iconoBox: 'bg-amber-500/10 border-amber-500/40', raíl: 'bg-gradient-to-r from-amber-600 to-amber-500' }],
  ['kpi_asignados', 'En Afectación', { icono: '◆', color: 'text-sky-400', iconoBox: 'bg-sky-500/10 border-sky-500/40', raíl: 'bg-gradient-to-r from-sky-600 to-sky-500' }],
  ['kpi_personal_activo', 'Efectivos Activos', { icono: '♛', color: 'text-fuchsia-400', iconoBox: 'bg-fuchsia-500/10 border-fuchsia-500/40', raíl: 'bg-gradient-to-r from-fuchsia-600 to-fuchsia-500' }],
  ['kpi_alertas_no_resueltas', 'Alertas Pendientes', { icono: '▲', color: 'text-rose-400', iconoBox: 'bg-rose-500/10 border-rose-500/40', raíl: 'bg-gradient-to-r from-rose-600 to-rose-500' }],
]

const donut = computed(() => {
  const disp = (inventario.value || []).reduce((s, r) => s + r.disponible, 0)
  const afec = (inventario.value || []).reduce((s, r) => s + r.afectado, 0)
  const total = disp + afec || 1
  const libre = total - disp - afec
  const pctDisp = (disp / total) * 100
  const pctAfec = (afec / total) * 100
  return [
    { nombre: 'Disponibles', valor: disp, pct: pctDisp, offset: 0, color: '#10b981' },
    { nombre: 'En afectación', valor: afec, pct: pctAfec, offset: -pctDisp, color: '#0ea5e9' },
    { nombre: 'Otros', valor: libre, pct: Math.max(0, 100 - pctDisp - pctAfec), offset: -(pctDisp + pctAfec), color: '#18362c' },
  ]
})

onMounted(async () => {
  try {
    const { data } = await http.get('/dashboard/kpis/')
    kpi_total_equipo.value = data.kpi_total_equipo ?? 0
    kpis.value = LABELS.map(([key, label, cfg]) => ({
      label,
      value: data[key] ?? 0,
      ...cfg,
    }))

    inventario.value = (data.resumen_por_clase || []).map((r) => ({
      nombre: r.nombre,
      total: r.total,
      disponible: r.disponibles,
      afectado: r.afectados,
    }))

    const af = await http.get('/afectaciones/afectaciones/?ordering=-fecha_afectacion&page_size=10')
    afectaciones.value = af.data.results || af.data
  } catch (e) {
    console.error(e)
  }
})

function barra(parte, total) {
  if (!total) return '0%'
  return Math.round((parte / total) * 100) + '%'
}

function efectivo(a) {
  if (a.personal_nombre) return a.personal_nombre
  if (a.personal_apellidos || a.personal_nombres) return `${a.personal_apellidos}, ${a.personal_nombres}`.replace(', ,', ',').replace(/^,\s/, '')
  return `ID ${a.personal}`
}

function fecha(f) {
  if (!f) return '—'
  const d = new Date(f)
  return d.toLocaleDateString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
</script>