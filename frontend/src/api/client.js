import axios from 'axios'

let accessTokenGetter = () => null
let refreshSessionHandler = null
let activeRefreshPromise = null

export const configureAuthClient = ({ getAccessToken, refreshSession }) => {
  accessTokenGetter = getAccessToken || (() => null)
  refreshSessionHandler = refreshSession || null
}

export const getCurrentAccessToken = () => accessTokenGetter?.() || null

const apiClient = axios.create({
  baseURL: '/',
  timeout: 300000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  const token = accessTokenGetter?.()
  if (token && !config.headers?.Authorization) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

const SKIP_REFRESH_URLS = [
  '/api/v1/auth/signin',
  '/api/v1/auth/signup',
  '/api/v1/auth/refresh',
  '/api/v1/auth/forgot-password',
  '/api/v1/auth/reset-password',
]

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error?.config
    const status = error?.response?.status
    const url = originalRequest?.url || ''

    if (
      status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      refreshSessionHandler &&
      !SKIP_REFRESH_URLS.some((prefix) => url.includes(prefix))
    ) {
      originalRequest._retry = true
      try {
        if (!activeRefreshPromise) {
          activeRefreshPromise = Promise.resolve(refreshSessionHandler()).finally(() => {
            activeRefreshPromise = null
          })
        }
        const nextToken = await activeRefreshPromise
        if (nextToken) {
          originalRequest.headers = originalRequest.headers || {}
          originalRequest.headers.Authorization = `Bearer ${nextToken}`
          return apiClient(originalRequest)
        }
      } catch {
        // Fall through to normalize error
      }
    }

    const apiErr = error?.response?.data?.error
    if (apiErr) {
      const enhanced = new Error(apiErr.message || 'Request failed')
      enhanced.code = apiErr.code
      enhanced.requestId = apiErr.request_id
      enhanced.status = error.response.status
      return Promise.reject(enhanced)
    }
    return Promise.reject(error)
  },
)

export default apiClient
