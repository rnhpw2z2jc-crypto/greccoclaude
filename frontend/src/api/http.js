import axios from 'axios'

const http = axios.create({
  // En el despliegue de un solo servidor el frontend y la API comparten
  // origen. Si el frontend se publica aparte (Vercel), define
  // VITE_API_BASE_URL=https://tu-backend.com/api en el panel del host.
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: {
    'Content-Type': 'application/json',
  },
})

http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      const auth = useAuthStore()
      if (!auth.loading) {
        auth.logoutRedirect()
      }
    }
    return Promise.reject(error)
  }
)

import { useAuthStore } from '../stores/auth'

/**
 * Descarga TODOS los registros de un endpoint paginado de DRF, siguiendo el
 * enlace `next` hasta el final.
 *
 * Existe porque pedir `?page_size=1000` sobre un endpoint paginado devuelve
 * solo la primera pagina: cualquier vista que cargue la tabla completa para
 * filtrar en el navegador o alimentar un <select> se trunca en silencio en
 * cuanto la tabla crece (p. ej. Equipamiento con 1961 filas).
 *
 * @param {string} url        Ruta del endpoint (p. ej. '/armamento/equipamiento/').
 * @param {object} [opciones]
 * @param {number} [opciones.pageSize=500]     Registros pedidos por pagina.
 * @param {object} [opciones.params]           Filtros extra (search, estado...).
 * @param {number} [opciones.maxPaginas=200]   Tope de paginas por seguridad.
 * @returns {Promise<Array>} Todos los registros, sin truncar.
 */
export async function cargarTodo(url, opciones = {}) {
  const { pageSize = 500, params = {}, maxPaginas = 200 } = opciones
  const registros = []
  let siguiente = url
  let paramsPeticion = { ...params, page_size: pageSize }
  let pagina = 0

  while (siguiente && pagina < maxPaginas) {
    const { data } = await http.get(siguiente, { params: paramsPeticion })

    // Endpoint sin paginacion: llega el array plano y ya esta todo.
    if (Array.isArray(data)) {
      registros.push(...data)
      break
    }

    registros.push(...(data.results || []))

    // `data.next` ya incluye la query completa, no se reenvian params.
    siguiente = data.next
    paramsPeticion = {}
    pagina += 1
  }

  if (siguiente) {
    console.warn(
      `[cargarTodo] se alcanzó el tope de ${maxPaginas} páginas en ${url}; ` +
        'el resultado puede estar incompleto.'
    )
  }

  return registros
}

export default http