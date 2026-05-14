import { create } from 'zustand'
import api, { authAPI } from '../api'

interface User {
  id: number
  username: string
  is_active: boolean
}

interface AuthState {
  token: string | null
  user: User | null
  isAuthenticated: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  checkAuth: () => Promise<void>
}

export const useAuthStore = create<AuthState>((set) => ({
  token: localStorage.getItem('token'),
  user: null,
  isAuthenticated: !!localStorage.getItem('token'),

  login: async (username: string, password: string) => {
    const res = await authAPI.login(username, password)
    const { access_token } = res.data
    localStorage.setItem('token', access_token)
    set({ token: access_token, isAuthenticated: true })
    const meRes = await api.get('/auth/me')
    set({ user: meRes.data })
  },

  logout: () => {
    localStorage.removeItem('token')
    set({ token: null, user: null, isAuthenticated: false })
  },

  checkAuth: async () => {
    const token = localStorage.getItem('token')
    if (!token) {
      set({ token: null, user: null, isAuthenticated: false })
      return
    }
    try {
      const res = await api.get('/auth/me')
      set({ token, user: res.data, isAuthenticated: true })
    } catch {
      localStorage.removeItem('token')
      set({ token: null, user: null, isAuthenticated: false })
    }
  },
}))
