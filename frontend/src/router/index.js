import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import LayoutView from '../views/LayoutView.vue'
import DashboardView from '../views/DashboardView.vue'
import EquipamientoView from '../views/EquipamientoView.vue'
import AreaTecnicaView from '../views/AreaTecnicaView.vue'
import EquipamientoNuevoView from '../views/EquipamientoNuevoView.vue'
import EquipamientoEditarView from '../views/EquipamientoEditarView.vue'
import MovimientosInventarioView from '../views/MovimientosInventarioView.vue'
import MovimientoInventarioNuevoView from '../views/MovimientoInventarioNuevoView.vue'
import PersonalView from '../views/PersonalView.vue'
import PersonalBajasView from '../views/PersonalBajasView.vue'
import PersonalBajaNuevaView from '../views/PersonalBajaNuevaView.vue'
import PersonalAfectacionesView from '../views/PersonalAfectacionesView.vue'
import AfectacionesView from '../views/AfectacionesView.vue'
import AfectacionesNuevaView from '../views/AfectacionesNuevaView.vue'
import AfectacionesEditarView from '../views/AfectacionesEditarView.vue'
import NovedadesView from '../views/NovedadesView.vue'
import AlertasView from '../views/AlertasView.vue'
import AuditoriaView from '../views/AuditoriaView.vue'
import UsuariosView from '../views/UsuariosView.vue'
import OperacionesServiciosView from '../views/OperacionesServiciosView.vue'
import OperacionesServicioNuevoView from '../views/OperacionesServicioNuevoView.vue'
import OperacionesServicioCierreView from '../views/OperacionesServicioCierreView.vue'
import OperacionesServicioImportarView from '../views/OperacionesServicioImportarView.vue'
import OperacionesComisionesView from '../views/OperacionesComisionesView.vue'
import OperacionesComisionNuevaView from '../views/OperacionesComisionNuevaView.vue'
import OperacionesComisionIniciarView from '../views/OperacionesComisionIniciarView.vue'
import OperacionesComisionFinalizarView from '../views/OperacionesComisionFinalizarView.vue'
import OperacionesComisionImportarView from '../views/OperacionesComisionImportarView.vue'
import OperacionesInternamientosView from '../views/OperacionesInternamientosView.vue'
import OperacionesInternamientoNuevoView from '../views/OperacionesInternamientoNuevoView.vue'
import OperacionesReportesView from '../views/OperacionesReportesView.vue'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView, meta: { requiresAuth: false } },
    {
      path: '/',
      component: LayoutView,
      meta: { requiresAuth: true },
      children: [
        { path: '', redirect: { name: 'dashboard' } },
        { path: 'dashboard', name: 'dashboard', component: DashboardView },
        { path: 'equipamiento', name: 'equipamiento', component: EquipamientoView },
      { path: 'area-tecnica', name: 'area-tecnica', component: AreaTecnicaView },
        { path: 'equipamiento/nuevo', name: 'equipamiento-nuevo', component: EquipamientoNuevoView },
        { path: 'equipamiento/movimientos', name: 'equipamiento-movimientos', component: MovimientosInventarioView, meta: { requiereAdmin: true } },
        { path: 'equipamiento/movimientos/nuevo', name: 'equipamiento-movimientos-nuevo', component: MovimientoInventarioNuevoView, meta: { requiereAdmin: true } },
        { path: 'equipamiento/:id/editar', name: 'equipamiento-editar', component: EquipamientoEditarView },
        { path: 'personal', name: 'personal', component: PersonalView },
        { path: 'personal/bajas', name: 'personal-bajas', component: PersonalBajasView, meta: { requiereAdmin: true } },
        { path: 'personal/bajas/nueva', name: 'personal-bajas-nueva', component: PersonalBajaNuevaView, meta: { requiereAdmin: true } },
        { path: 'personal/:id/afectaciones', name: 'personal-afectaciones', component: PersonalAfectacionesView },
        { path: 'afectaciones', name: 'afectaciones', component: AfectacionesView },
        { path: 'afectaciones/nueva', name: 'afectaciones-nueva', component: AfectacionesNuevaView },
        { path: 'afectaciones/:id/editar', name: 'afectaciones-editar', component: AfectacionesEditarView },
  { path: 'novedades', name: 'novedades', component: NovedadesView },
        { path: 'alertas', name: 'alertas', component: AlertasView },
        { path: 'auditoria', name: 'auditoria', component: AuditoriaView },
        { path: 'usuarios', name: 'usuarios', component: UsuariosView, meta: { requiereAdmin: true } },
        { path: 'operaciones/servicios', name: 'operaciones-servicios', component: OperacionesServiciosView },
        { path: 'operaciones/servicios/nuevo', name: 'operaciones-servicios-nuevo', component: OperacionesServicioNuevoView },
        { path: 'operaciones/servicios/:id/cerrar', name: 'operaciones-servicios-cerrar', component: OperacionesServicioCierreView },
        { path: 'operaciones/servicios/importar', name: 'operaciones-servicios-importar', component: OperacionesServicioImportarView },
        { path: 'operaciones/comisiones', name: 'operaciones-comisiones', component: OperacionesComisionesView },
        { path: 'operaciones/comisiones/nueva', name: 'operaciones-comisiones-nueva', component: OperacionesComisionNuevaView },
        { path: 'operaciones/comisiones/:id/iniciar', name: 'operaciones-comisiones-iniciar', component: OperacionesComisionIniciarView },
        { path: 'operaciones/comisiones/:id/finalizar', name: 'operaciones-comisiones-finalizar', component: OperacionesComisionFinalizarView },
        { path: 'operaciones/comisiones/importar', name: 'operaciones-comisiones-importar', component: OperacionesComisionImportarView },
        { path: 'operaciones/internamientos', name: 'operaciones-internamientos', component: OperacionesInternamientosView },
        { path: 'operaciones/internamientos/nuevo', name: 'operaciones-internamientos-nuevo', component: OperacionesInternamientoNuevoView },
        { path: 'operaciones/reportes', name: 'operaciones-reportes', component: OperacionesReportesView },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()

  // Sin usuario en memoria: se consulta la sesión al backend (1 sola vez).
  if (!auth.user && !auth.loading) {
    await auth.obtenerUsuario()
  }

  // Pantalla de credenciales: solo accesible sin sesión activa.
  if (to.name === 'login') {
    return auth.isAuthenticated ? { name: 'dashboard' } : true
  }

  // Cualquier otra ruta exige sesión; se recuerda a dónde quería ir.
  if (!auth.isAuthenticated) {
    return { name: 'login', query: { redir: to.fullPath } }
  }

  // Rutas reservadas al rol Administrador (p. ej. gestión de usuarios).
  if (to.meta.requiereAdmin && auth.user?.rol !== 'ADMIN') {
    return { name: 'dashboard' }
  }

  return true
})

export default router