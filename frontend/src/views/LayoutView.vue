<template>
  <div class="min-h-screen flex bg-tact-950 text-slate-300">
    <!-- Sidebar -->
    <aside class="hidden lg:flex flex-col w-64 bg-tact-900 border-r border-tact-700/60 shrink-0">
      <div class="px-5 py-5 border-b border-tact-700/60">
        <div class="flex items-center gap-3">
          <div class="grid place-items-center w-11 h-11 rounded-lg bg-sigarm-500/10 border border-sigarm-500/40 shadow-glow-sm">
            <span class="text-2xl">🦅</span>
          </div>
          <div>
            <div class="font-display text-xl font-bold tracking-widest text-white leading-none">SIGARM</div>
            <div class="text-[10px] tracking-[0.28em] text-sigarm-400 uppercase mt-1">SAM · DIROPESP</div>
          </div>
        </div>
        <div class="mt-4 flex items-center gap-2 font-mono text-[10px] text-slate-500">
          <span class="inline-block w-2 h-2 rounded-full bg-sigarm-400 animate-pulse"></span>
          <span>ENLACE OPERATIVO ACTIVO</span>
        </div>
      </div>

      <nav class="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        <div class="t-kicker px-3 mb-2">Módulos</div>
        <RouterLink
          v-for="item in items"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 px-3 py-2.5 rounded-lg font-display uppercase tracking-wider text-sm transition"
          active-class="bg-sigarm-500/15 text-sigarm-400 shadow-[inset_3px_0_0_0_#10b981] font-bold"
          :class="!isActive(item.to) ? 'text-slate-400 hover:bg-tact-800 hover:text-slate-100' : ''"
        >
          <span class="w-5 text-center">{{ item.icon }}</span>
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="px-5 py-4 border-t border-tact-700/60">
        <div class="text-[10px] text-slate-500 font-mono leading-relaxed">
          SISTEMA DE GESTIÓN<br />DE ARMAS PNP 2026
        </div>
      </div>
    </aside>

    <!-- Main -->
    <div class="flex-1 flex flex-col min-w-0">
      <!-- Topbar -->
      <header class="bg-tact-900/80 backdrop-blur border-b border-tact-700/60 px-4 sm:px-6 py-3 flex items-center justify-between gap-4 sticky top-0 z-40">
        <div class="flex items-center gap-3">
          <button
            class="lg:hidden text-slate-300 hover:text-white text-xl"
            @click="menuAbierto = !menuAbierto"
          >
            ☰
          </button>
          <div>
            <div class="text-[10px] font-semibold uppercase tracking-[0.25em] text-sigarm-400">{{ ruta }}</div>
            <h1 class="font-display text-xl font-bold uppercase tracking-widest text-white leading-tight">{{ titulo }}</h1>
          </div>
        </div>
        <div class="flex items-center gap-3">
          <div class="text-right hidden sm:block">
            <div class="text-sm font-semibold text-slate-100">{{ auth.user?.nombre }}</div>
            <div class="text-[11px] font-mono text-slate-500">{{ auth.user?.username }}</div>
          </div>
          <div class="grid place-items-center w-9 h-9 rounded-full bg-sigarm-500/15 border border-sigarm-500/40 text-sigarm-400 font-display font-bold text-sm" :title="auth.user?.nombre">
            {{ iniciales }}
          </div>
          <button
            class="font-display uppercase tracking-widest text-xs font-bold text-tact-950 bg-sigarm-500 hover:bg-sigarm-400 rounded-lg px-4 py-2 transition"
            @click="salir"
          >
            Salir
          </button>
        </div>
      </header>

      <!-- Mobile menu -->
      <div v-if="menuAbierto" class="lg:hidden bg-tact-900 border-b border-tact-700 px-4 py-3 space-y-1">
        <RouterLink
          v-for="item in items"
          :key="item.to"
          :to="item.to"
          class="block px-3 py-2 rounded-lg font-display uppercase tracking-wider text-sm"
          active-class="bg-sigarm-500/15 text-sigarm-400"
          @click="menuAbierto = false"
        >
          <span class="mr-2">{{ item.icon }}</span>{{ item.label }}
        </RouterLink>
      </div>

      <main class="flex-1 p-4 sm:p-6 overflow-y-auto bg-tact-grid">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const menuAbierto = ref(false)

const items = computed(() => {
  const base = [
    { to: '/dashboard', icon: '█', label: 'Dashboard' },
    { to: '/equipamiento', icon: '◆', label: 'Armamento' },
    { to: '/area-tecnica', icon: '⚙', label: 'Área Técnica' },
    { to: '/personal', icon: '♛', label: 'Personal' },
    { to: '/afectaciones', icon: '▤', label: 'Afectaciones' },
    { to: '/novedades', icon: '⚠', label: 'Novedades' },
    { to: '/operaciones/servicios', icon: '⑃', label: 'Servicios' },
    { to: '/operaciones/comisiones', icon: '➤', label: 'Comisiones' },
    { to: '/operaciones/internamientos', icon: '∘', label: 'Internamientos' },
    { to: '/operaciones/reportes', icon: '▥', label: 'Reportes' },
    { to: '/alertas', icon: '▲', label: 'Alertas' },
    { to: '/auditoria', icon: '▦', label: 'Auditoría' },
  ]
  if (auth.user?.rol === 'ADMIN') {
    base.push({ to: '/usuarios', icon: '⚿', label: 'Usuarios' })
  }
  return base
})

const titulos = {
  dashboard: 'Panel de Control',
  equipamiento: 'Equipamiento / Armamento',
  'equipamiento-nuevo': 'Nuevo Equipamiento',
  'equipamiento-editar': 'Editar Equipamiento',
  'equipamiento-movimientos': 'Altas / Bajas de Inventario',
  'equipamiento-movimientos-nuevo': 'Nuevo Movimiento',
  personal: 'Personal Policial',
  'personal-bajas': 'Bajas de Personal',
  'personal-bajas-nueva': 'Nueva Baja de Personal',
  afectaciones: 'Afectaciones',
  'afectaciones-nueva': 'Nueva Afectación',
  'afectaciones-editar': 'Editar Afectación',
  alertas: 'Alertas',
  auditoria: 'Auditoría',
  usuarios: 'Usuarios y Roles',
  'operaciones-servicios': 'Servicios Diarios',
  'operaciones-servicios-nuevo': 'Abrir Servicio Diario',
  'operaciones-servicios-cerrar': 'Cerrar Servicio',
  'operaciones-servicios-importar': 'Importar Servicio',
  'operaciones-comisiones': 'Comisiones',
  'operaciones-comisiones-nueva': 'Nueva Comisión',
  'operaciones-comisiones-iniciar': 'Iniciar Comisión',
  'operaciones-comisiones-finalizar': 'Finalizar Comisión',
  'operaciones-comisiones-importar': 'Importar Comisión',
  'operaciones-internamientos': 'Internamientos',
  'operaciones-internamientos-nuevo': 'Registrar Internamiento',
  'operaciones-reportes': 'Reportes',
}

const rutasCorta = {
  'area-tecnica': 'AREA TECNICA',
  dashboard: 'CENTRO DE MANDO',
  areaTecnica: 'Área Técnica',
  equipamiento: 'INVENTARIO',
  'equipamiento-nuevo': 'INVENTARIO',
  'equipamiento-editar': 'INVENTARIO',
  'equipamiento-movimientos': 'INVENTARIO',
  'equipamiento-movimientos-nuevo': 'INVENTARIO',
  personal: 'PERSONAL',
  'personal-bajas': 'PERSONAL',
  'personal-bajas-nueva': 'PERSONAL',
  afectaciones: 'ASIGNACIONES',
  'afectaciones-nueva': 'ASIGNACIONES',
  'afectaciones-editar': 'ASIGNACIONES',
  alertas: 'SEGURIDAD',
  auditoria: 'TRAZABILIDAD',
  usuarios: 'ACCESOS',
  'operaciones-servicios': 'OPERACIONES',
  'operaciones-servicios-nuevo': 'OPERACIONES',
  'operaciones-servicios-cerrar': 'OPERACIONES',
  'operaciones-servicios-importar': 'OPERACIONES',
  'operaciones-comisiones': 'OPERACIONES',
  'operaciones-comisiones-nueva': 'OPERACIONES',
  'operaciones-comisiones-iniciar': 'OPERACIONES',
  'operaciones-comisiones-finalizar': 'OPERACIONES',
  'operaciones-comisiones-importar': 'OPERACIONES',
  'operaciones-internamientos': 'OPERACIONES',
  'operaciones-internamientos-nuevo': 'OPERACIONES',
  'operaciones-reportes': 'OPERACIONES',
}

const titulo = computed(() => titulos[route.name] || 'SIGARM')
const ruta = computed(() => rutasCorta[route.name] || 'SIGARM')

const iniciales = computed(() => {
  const nombre = auth.user?.nombre || auth.user?.username || '?'
  const partes = nombre.trim().split(/\s+/)
  return ((partes[0]?.[0] || '') + (partes[1]?.[0] || '')).toUpperCase() || '?'
})

function isActive(to) {
  return route.path.startsWith(to)
}

async function salir() {
  await auth.logout()
  router.push('/login')
}
</script>