import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import client from '../api/client.js'

const AuthContext = createContext(null)
const TOKEN_KEY = 'simba_auth_token'

function toSession(data) {
  if (!data?.access_token) return null
  return { access_token: data.access_token }
}

function toUser(profile) {
  if (!profile) return null
  return { id: profile.id, email: profile.email }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [session, setSession] = useState(null)

  const syncAuth = useCallback((data) => {
    const nextSession = toSession(data)
    const nextProfile = data?.profile || data || null
    setSession(nextSession)
    setProfile(nextProfile)
    setUser(toUser(nextProfile))
    if (nextSession?.access_token) {
      localStorage.setItem(TOKEN_KEY, nextSession.access_token)
    }
    return data
  }, [])

  useEffect(() => {
    let mounted = true
    const token = localStorage.getItem(TOKEN_KEY)

    if (!token) {
      setLoading(false)
      return () => { mounted = false }
    }

    client.get('/api/auth/me', {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!mounted) return
        setSession({ access_token: token })
        setProfile(res.data)
        setUser(toUser(res.data))
      })
      .catch(() => {
        if (!mounted) return
        localStorage.removeItem(TOKEN_KEY)
        setSession(null)
        setProfile(null)
        setUser(null)
      })
      .finally(() => {
        if (mounted) setLoading(false)
      })

    return () => { mounted = false }
  }, [])

  const login = useCallback(async (email, password) => {
    const { data } = await client.post('/api/auth/login', { email, password })
    return syncAuth(data)
  }, [syncAuth])

  const register = useCallback(async (email, password, fullName, phone) => {
    const { data } = await client.post('/api/auth/register', {
      email,
      password,
      full_name: fullName,
      phone: phone || '',
    })
    return syncAuth(data)
  }, [syncAuth])

  const updateProfile = useCallback(async (payload) => {
    const token = session?.access_token || localStorage.getItem(TOKEN_KEY)
    const { data } = await client.put('/api/auth/profile', payload, {
      headers: { Authorization: `Bearer ${token}` },
    })
    setProfile(data)
    setUser(toUser(data))
    return data
  }, [session?.access_token])

  const logout = useCallback(async () => {
    localStorage.removeItem(TOKEN_KEY)
    setUser(null)
    setProfile(null)
    setSession(null)
  }, [])

  const getToken = useCallback(async () => {
    return session?.access_token || localStorage.getItem(TOKEN_KEY)
  }, [session?.access_token])

  const isMarketRep = profile?.role === 'market_rep'

  return (
    <AuthContext.Provider value={{ user, profile, loading, login, register, logout, getToken, updateProfile, isMarketRep }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)

export const supabase = {
  from(table) {
    const state = { table, orderBy: null, ascending: true, limitValue: null }
    const chain = {
      select() { return chain },
      order(column, options = {}) {
        state.orderBy = column
        state.ascending = options.ascending !== false
        return chain
      },
      limit(value) {
        state.limitValue = value
        return Promise.resolve({ data: [], error: null })
      },
      insert() {
        return Promise.resolve({ data: null, error: new Error('Use API routes for local MySQL writes') })
      },
      update() { return chain },
      eq() {
        return Promise.resolve({ data: null, error: new Error('Use API routes for local MySQL writes') })
      },
      then(resolve) {
        return Promise.resolve({ data: [], error: null }).then(resolve)
      },
    }
    return chain
  },
}
