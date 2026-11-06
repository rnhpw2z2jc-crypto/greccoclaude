<template>
  <div class="min-h-screen flex bg-tact-grid bg-tact-950 relative overflow-hidden">
    <!-- Vignette -->
    <div class="absolute inset-0 pointer-events-none" style="background: radial-gradient(900px 500px at 30% 20%, rgba(16,185,129,.10), transparent 60%)"></div>

    <!-- Panel táctico izquierdo -->
    <div class="hidden lg:flex flex-col justify-between w-1/2 p-14 relative">
      <div>
        <div class="flex items-center gap-3">
          <div class="grid place-items-center w-14 h-14 rounded-xl bg-sigarm-500/10 border border-sigarm-500/40 shadow-glow-sm">
            <span class="text-3xl">🦅</span>
          </div>
          <div>
            <div class="font-display text-2xl font-bold tracking-widest text-white">SIGARM</div>
            <div class="text-[11px] tracking-[0.3em] text-sigarm-400 uppercase">SAM · DIROPESP</div>
          </div>
        </div>
      </div>

      <div>
        <div class="t-kicker mb-3">Sistema de Gestión de Armas y Equipamiento</div>
        <h1 class="font-display text-4xl font-bold uppercase leading-none tracking-wide text-white">
          Control operativo<br />en <span class="text-sigarm-400">tiempo real</span>
        </h1>
        <p class="mt-5 text-sm text-slate-400 max-w-sm leading-relaxed">
          Armas, equipamiento balístico y personal bajo un único mando central.
          Trazabilidad total de cada afectación.
        </p>
      </div>

      <div class="space-y-3 text-xs text-slate-400">
        <div class="flex items-center gap-2">
          <span class="w-16 h-px bg-sigarm-500/60"></span>
          <span>JEFATURA OPERATIVA — PNP 2026</span>
        </div>
        <div class="font-mono text-[11px] text-slate-500">BUILD 2.4.0 · ENLACE CIFRADO</div>
      </div>
    </div>

    <!-- Formulario -->
    <div class="flex-1 flex items-center justify-center p-4 relative">
      <div class="w-full max-w-sm">
        <div class="lg:hidden text-center mb-8">
          <span class="text-5xl">🦅</span>
          <h1 class="mt-2 font-display text-3xl font-bold tracking-widest text-white">SIGARM</h1>
        </div>

        <div class="bg-tact-900/80 backdrop-blur border border-tact-700 rounded-2xl p-8 shadow-glow relative">
          <div class="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-sigarm-500 to-transparent"></div>

          <div class="t-kicker mb-1">Acceso restringido</div>
          <h2 class="font-display text-xl font-bold uppercase tracking-widest text-white mb-6">
            Identifíquese
          </h2>

          <form @submit.prevent="onSubmit" class="space-y-4">
            <div v-if="error" class="border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm rounded-lg px-4 py-3">
              {{ error }}
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Usuario técnico</label>
              <input
                v-model="username"
                type="text"
                autocomplete="username"
                required
                class="w-full rounded-lg bg-tact-950 border border-tact-700 px-4 py-2.5 text-sm text-slate-100 font-mono placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
                placeholder="CIP de mando"
              />
            </div>
            <div>
              <label class="block text-[11px] font-semibold uppercase tracking-widest text-slate-400 mb-1.5">Clave</label>
              <input
                v-model="password"
                type="password"
                autocomplete="current-password"
                required
                class="w-full rounded-lg bg-tact-950 border border-tact-700 px-4 py-2.5 text-sm text-slate-100 font-mono placeholder:text-slate-600 focus:outline-none focus:border-sigarm-500 focus:shadow-glow-sm transition"
                placeholder="••••••••"
              />
            </div>
            <button
              type="submit"
              :disabled="cargando"
              class="w-full rounded-lg bg-sigarm-600 hover:bg-sigarm-500 disabled:opacity-60 text-white font-display font-bold uppercase tracking-widest py-2.5 text-sm transition shadow-glow-sm"
            >
              {{ cargando ? 'Verificando…' : 'Ingresar' }}
            </button>
          </form>
        </div>

        <p class="text-center text-slate-500 text-[11px] mt-6 font-mono">
          DIRECCIÓN DE OPERACIONES ESPECIALES — POLICÍA NACIONAL DEL PERÚ
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')
const error = ref('')
const cargando = ref(false)

async function onSubmit() {
  error.value = ''
  cargando.value = true
  try {
    await auth.login(username.value, password.value)
    const destino = route.query.redir || route.query.next || '/dashboard'
    // Solo rutas internas permitidas (evita redirecciones abiertas).
    const seguro = typeof destino === 'string' && destino.startsWith('/') && !destino.startsWith('//')
    router.push(seguro ? destino : '/dashboard')
  } catch (e) {
    const status = e.response && e.response.status
    if (status === 403) error.value = 'Token CSRF inválido. Recarga la página.'
    else error.value = (e.response && e.response.data && e.response.data.error) || 'Usuario o contraseña incorrectos.'
  } finally {
    cargando.value = false
  }
}
</script>