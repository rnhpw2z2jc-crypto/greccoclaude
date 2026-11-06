import http from './http'

export const operacionesApi = {
  // ── Catálogos ───────────────────────────────────────────────────────
  tiposServicio: () => http.get('/operaciones/tipos/'),

  // ── Servicios Diarios ──────────────────────────────────────────────
  listarServicios: (params = {}) => http.get('/operaciones/servicios/', { params }),
  detalleServicio: (id) => http.get(`/operaciones/servicios/${id}/`),
  abrirServicio: (data) => http.post('/operaciones/servicios/abrir/', data),
  cerrarServicio: (id, data) => http.post(`/operaciones/servicios/${id}/cerrar/`, data),
  agregarEquipoServicio: (id, data) => http.post(`/operaciones/servicios/${id}/agregar-equipo/`, data),
  precargar: (grupo = 'ALFA', turno = 'DIA') =>
    http.get('/operaciones/servicios/precargar/', { params: { grupo, turno } }),

  // ── Comisiones ─────────────────────────────────────────────────────
  listarComisiones: (params = {}) => http.get('/operaciones/comisiones/', { params }),
  crearComision: (data) => http.post('/operaciones/comisiones/', data),
  iniciarComision: (id, data) => http.post(`/operaciones/comisiones/${id}/iniciar/`, data),
  finalizarComision: (id, data) => http.post(`/operaciones/comisiones/${id}/finalizar/`, data),
  cancelarComision: (id, data) => http.post(`/operaciones/comisiones/${id}/cancelar/`, data),
  agregarEquipoComision: (id, data) => http.post(`/operaciones/comisiones/${id}/agregar-equipo/`, data),
  relevarPersonal: (id, data) => http.post(`/operaciones/comisiones/${id}/relevar-personal/`, data),
  pdfComision: (id, tipo) => `/operaciones/comisiones/${id}/pdf/${tipo}/`,

  // ── Movimientos ────────────────────────────────────────────────────
  listarMovimientos: (params = {}) => http.get('/operaciones/movimientos/', { params }),
  retorno: (id, data) => http.post(`/operaciones/movimientos/${id}/retorno/`, data),

  // ── Internamientos ─────────────────────────────────────────────────
  listarInternamientos: (params = {}) => http.get('/operaciones/internamientos/', { params }),
  registrarInternamiento: (data) => http.post('/operaciones/internamientos/registrar/', data),
  reingresar: (id, data) => http.post(`/operaciones/internamientos/${id}/reingresar/`, data),
  bajaDefinitiva: (id, data) => http.post(`/operaciones/internamientos/${id}/baja-definitiva/`, data),
  agregarNovedad: (id, data) => http.post(`/operaciones/internamientos/${id}/novedades/`, data),
  listarNovedadesPendientes: (params = {}) =>
    http.get('/operaciones/internamientos/novedades-pendientes/', { params }),
  regularizarNovedad: (data) => http.post('/operaciones/internamientos/novedades-regularizar/', data),

  // ── Reportes ───────────────────────────────────────────────────────
  reporteDiario: (params = {}) => http.get('/operaciones/reportes/diario/', { params }),
  reportePendientes: () => http.get('/operaciones/reportes/pendientes/'),
  historialEquipo: (equipoId) => http.get(`/operaciones/reportes/historial-equipo/${equipoId}/`),
  pdfServicio: (id) => `/operaciones/servicios/${id}/pdf/`,
  excelServicio: (id) => `/operaciones/servicios/${id}/excel/`,

  // ── Importación / Plantillas ───────────────────────────────────────
  importarServicio: (archivo) => {
    const fd = new FormData()
    fd.append('archivo', archivo)
    return http.post('/operaciones/importar/servicio/', fd)
  },
  importarComision: (archivo) => {
    const fd = new FormData()
    fd.append('archivo', archivo)
    return http.post('/operaciones/importar/comision/', fd)
  },
  plantillaServicio: () => '/operaciones/plantillas/servicio/',
  plantillaComision: () => '/operaciones/plantillas/comision/',
}

export default operacionesApi