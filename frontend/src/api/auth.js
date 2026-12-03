/**
 * Authentication and User API client methods.
 */
import api from './client'

export const authApi = {
  /**
   * Login with email and password.
   * Returns { access, refresh, user }
   */
  async login(email, password) {
    const response = await api.post('/auth/login/', { email, password })
    return response.data
  },

  /**
   * Logout by blacklisting the refresh token.
   */
  async logout(refreshToken) {
    try {
      const response = await api.post('/auth/logout/', { refresh: refreshToken })
      return response.data
    } catch {
      // Even if backend fails (e.g. token already expired/invalid), client cleanup proceeds
      return null
    }
  },

  /**
   * Fetch current authenticated user's profile.
   */
  async getMe() {
    const response = await api.get('/auth/me/')
    return response.data
  },

  /**
   * Update current user's profile details.
   */
  async updateMe(userData) {
    const response = await api.patch('/auth/me/', userData)
    return response.data
  },

  /**
   * List users (accessible to OWNER and MANAGER).
   */
  async listUsers(params = {}) {
    const response = await api.get('/users/', { params })
    return response.data
  },

  /**
   * Alias for listUsers for consistent API conventions across views.
   */
  async getUsers(params = {}) {
    return this.listUsers(params)
  },

  /**
   * Create a new user (OWNER or MANAGER).
   */
  async createUser(userData) {
    const response = await api.post('/users/', userData)
    return response.data
  },

  /**
   * Update a user (OWNER or MANAGER).
   */
  async updateUser(userId, userData) {
    const response = await api.patch(`/users/${userId}/`, userData)
    return response.data
  },

  /**
   * Delete a user (OWNER only, or MANAGER for operational roles).
   */
  async deleteUser(userId) {
    const response = await api.delete(`/users/${userId}/`)
    return response.data
  },
}
