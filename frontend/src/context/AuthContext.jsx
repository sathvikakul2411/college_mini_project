import React, { createContext, useContext, useState, useEffect } from 'react'
import { authService } from '../services/auth'

const AuthContext = createContext(null)

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true

    const initAuth = async () => {
      const token = localStorage.getItem('token')

      if (!token) {
        localStorage.removeItem('user')
        if (active) {
          setUser(null)
          setLoading(false)
        }
        return
      }

      try {
        const userData = await authService.getMe()
        if (active && localStorage.getItem('token') === token) {
          setUser(userData)
          localStorage.setItem('user', JSON.stringify(userData))
        }
      } catch (error) {
        if (
          localStorage.getItem('token') === token &&
          error.response?.status === 401
        ) {
          localStorage.removeItem('token')
          localStorage.removeItem('user')
          if (active) {
            setUser(null)
          }
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    initAuth()

    return () => {
      active = false
    }
  }, [])

  const login = async (email, password) => {
    const res = await authService.login({ email, password })
    localStorage.setItem('token', res.access_token)
    localStorage.setItem('user', JSON.stringify(res.user))
    setUser(res.user)
    return res
  }

  const register = async (name, email, password) => {
    const res = await authService.register({ name, email, password })
    return res
  }

  const logout = async () => {
    try {
      await authService.logout()
    } catch {
      // Ignore errors on logout
    } finally {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      setUser(null)
    }
  }

  const updateUser = (data) => {
    const updated = { ...user, ...data }
    setUser(updated)
    localStorage.setItem('user', JSON.stringify(updated))
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, updateUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
