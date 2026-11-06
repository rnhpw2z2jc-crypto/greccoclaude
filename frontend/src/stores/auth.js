import { defineStore } from 'pinia'
import http from '../api/http'
import router from '../router'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null,
    loading: false,
  }),
  getters: {
    isAuthenticated: (state) => !!state.user,
  },
  actions: {
    async obtenerUsuario() {
      this.loading = true
      try {
        const { data } = await http.get('/auth/me/')
        this.user = data.user
        return this.user
      } catch {
        this.user = null
        return null
      } finally {
        this.loading = false
      }
    },
    async login(username, password) {
      const { data } = await http.post('/auth/login/', { username, password })
      this.user = data.user
      return data.user
    },
    async logout() {
      try {
        await http.post('/auth/logout/')
      } finally {
        this.user = null
      }
    },
    logoutRedirect() {
      this.user = null
      if (router.currentRoute.value.meta.requiresAuth !== false) {
        router.push({ name: 'login' })
      }
    },
  },
})