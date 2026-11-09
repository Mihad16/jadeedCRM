/* eslint-disable react-refresh/only-export-components */
/**
 * Authentication Context and Hook.
 *
 * Provides current user, tokens, login/logout, and role helpers.
 */
import { createContext, useContext, useState, useEffect, useCallback } from 'react'
import { authApi } from '../api/auth'

export const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const stored = localStorage.getItem('user')
      return stored ? JSON.parse(stored) : null
    } catch {
      return null
    }
  })
  const [accessToken, setAccessToken] = useState(() => localStorage.getItem('access_token'))
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Clear auth state
  const clearAuth = useCallback(() => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('user')
    setUser(null)
    setAccessToken(null)
  }, [])

  // Verify and hydrate current user from backend on load
  useEffect(() => {
    let isMounted = true

    async function checkAuth() {
      const token = localStorage.getItem('access_token')
      if (!token) {
        if (isMounted) setLoading(false)
        return
      }

      try {
        const freshUser = await authApi.getMe()
        if (isMounted) {
          setUser(freshUser)
          localStorage.setItem('user', JSON.stringify(freshUser))
        }
      } catch (err) {
        // Interceptor already tried refreshing; if still failed, clear tokens
        if (isMounted && err.response?.status === 401) {
          clearAuth()
        }
      } finally {
        if (isMounted) setLoading(false)
      }
    }

    checkAuth()

    const handleUnauthorized = () => {
      clearAuth()
    }
    window.addEventListener('auth:unauthorized', handleUnauthorized)

    return () => {
      isMounted = false
      window.removeEventListener('auth:unauthorized', handleUnauthorized)
    }
  }, [clearAuth])

  // Login handler
  const login = async (email, password) => {
    setError(null)
    try {
      const data = await authApi.login(email, password)
      const { access, refresh, user: loggedInUser } = data

      localStorage.setItem('access_token', access)
      localStorage.setItem('refresh_token', refresh)
      localStorage.setItem('user', JSON.stringify(loggedInUser))

      setAccessToken(access)
      setUser(loggedInUser)
      return { success: true, user: loggedInUser }
    } catch (err) {
      const errorMsg =
        err.response?.data?.detail ||
        (err.response?.data?.non_field_errors && err.response.data.non_field_errors[0]) ||
        (err.response?.data?.email && err.response.data.email[0]) ||
        (err.code === 'ERR_NETWORK'
          ? 'Unable to connect to server. Please verify backend is running on http://127.0.0.1:8000.'
          : 'Invalid email or password.')

      setError(errorMsg)
      return { success: false, error: errorMsg }
    }
  }

  // Logout handler
  const logout = async () => {
    const refreshToken = localStorage.getItem('refresh_token')
    if (refreshToken) {
      await authApi.logout(refreshToken)
    }
    clearAuth()
  }

  // Profile update
  const updateProfile = async (userData) => {
    const updated = await authApi.updateMe(userData)
    setUser(updated)
    localStorage.setItem('user', JSON.stringify(updated))
    return updated
  }

  // Role checks
  const isOwner = user?.role === 'OWNER'
  const isManager = user?.role === 'MANAGER'
  const isSalesman = user?.role === 'SALESMAN'
  const isWarehouse = user?.role === 'WAREHOUSE'
  const isAccountant = user?.role === 'ACCOUNTANT'
  const isOwnerOrManager = isOwner || isManager

  const hasRole = (allowedRoles = []) => {
    if (!user) return false
    return allowedRoles.includes(user.role)
  }

  const value = {
    user,
    accessToken,
    isAuthenticated: Boolean(user && accessToken),
    loading,
    error,
    login,
    logout,
    updateProfile,
    isOwner,
    isManager,
    isSalesman,
    isWarehouse,
    isAccountant,
    isOwnerOrManager,
    hasRole,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
