import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '',
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')

  if (token) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }

  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const currentToken = localStorage.getItem('token')
    const requestAuthorization = error.config?.headers?.Authorization
    const isCurrentSessionRequest =
      currentToken && requestAuthorization === `Bearer ${currentToken}`

    if (error.response?.status === 401 && isCurrentSessionRequest) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      if (!['/login', '/signup', '/'].includes(window.location.pathname)) {
        window.location.replace('/login')
      }
    }
    return Promise.reject(error)
  }
)

export default api
