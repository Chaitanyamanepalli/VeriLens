import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { configureAuthClient } from '../api/client'
import {
  logoutAllAuthSessions,
  logoutAuthSession,
  refreshAuthSession,
  signIn,
  signUp,
} from '../api/endpoints'

const AuthContext = createContext(null)

export function AuthProvider({ children, skipInitialRefresh = false }) {
  const [user, setUser] = useState(null)
  const [accessToken, setAccessToken] = useState(null)
  const [loading, setLoading] = useState(!skipInitialRefresh)
  const tokenRef = useRef(null)

  const applyAuthPayload = useCallback((data) => {
    const nextToken = data?.access_token || null
    tokenRef.current = nextToken
    setAccessToken(nextToken)
    if (data?.user) {
      setUser(data.user)
    }
    return nextToken
  }, [])

  const clearAuth = useCallback(() => {
    tokenRef.current = null
    setAccessToken(null)
    setUser(null)
  }, [])

  const refreshSession = useCallback(async () => {
    try {
      const data = await refreshAuthSession()
      return applyAuthPayload(data)
    } catch {
      clearAuth()
      return null
    }
  }, [applyAuthPayload, clearAuth])

  useEffect(() => {
    configureAuthClient({
      getAccessToken: () => tokenRef.current,
      refreshSession,
    })
  }, [refreshSession])

  useEffect(() => {
    if (skipInitialRefresh) {
      return
    }
    let mounted = true
    refreshSession().finally(() => {
      if (mounted) {
        setLoading(false)
      }
    })
    return () => {
      mounted = false
    }
  }, [refreshSession, skipInitialRefresh])

  const login = useCallback(
    async (credentials) => {
      const data = await signIn(credentials)
      applyAuthPayload(data)
      return data
    },
    [applyAuthPayload],
  )

  const register = useCallback(
    async (payload) => {
      const data = await signUp(payload)
      applyAuthPayload(data)
      return data
    },
    [applyAuthPayload],
  )

  const logout = useCallback(async () => {
    try {
      await logoutAuthSession()
    } catch {
      // Clear local session regardless of server failure
    } finally {
      clearAuth()
    }
  }, [clearAuth])

  const logoutAll = useCallback(async () => {
    try {
      await logoutAllAuthSessions()
    } finally {
      clearAuth()
    }
  }, [clearAuth])

  const updateUserState = useCallback((patch) => {
    setUser((prev) => (prev ? { ...prev, ...patch } : prev))
  }, [])

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isAuthenticated: Boolean(user && accessToken),
        isAdmin: user?.role === 'admin',
        loading,
        login,
        register,
        logout,
        logoutAll,
        refreshSession,
        updateUserState,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider')
  }
  return ctx
}
