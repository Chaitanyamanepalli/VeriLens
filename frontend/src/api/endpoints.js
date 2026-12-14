import apiClient, { getCurrentAccessToken } from './client'

export const getHealth = () => apiClient.get('/health').then((r) => r.data)
export const getReadiness = () => apiClient.get('/api/v1/health/ready').then((r) => r.data)
export const getProvidersStatus = () => apiClient.get('/api/v1/settings/providers').then((r) => r.data)

// Authentication
export const signUp = (payload) => apiClient.post('/api/v1/auth/signup', payload).then((r) => r.data)
export const signIn = (payload) => apiClient.post('/api/v1/auth/signin', payload).then((r) => r.data)
export const refreshAuthSession = () => apiClient.post('/api/v1/auth/refresh').then((r) => r.data)
export const logoutAuthSession = () => apiClient.post('/api/v1/auth/logout').then((r) => r.data)
export const logoutAllAuthSessions = () => apiClient.post('/api/v1/auth/logout-all').then((r) => r.data)
export const getAuthMe = () => apiClient.get('/api/v1/auth/me').then((r) => r.data)
export const listUserSessions = () => apiClient.get('/api/v1/auth/sessions').then((r) => r.data)
export const revokeUserSession = (sessionId) =>
  apiClient.delete(`/api/v1/auth/sessions/${sessionId}`).then((r) => r.data)
export const verifyEmailToken = (token) =>
  apiClient.post('/api/v1/auth/verify-email', { token }).then((r) => r.data)
export const resendVerificationEmail = (email) =>
  apiClient.post('/api/v1/auth/resend-verification', { email }).then((r) => r.data)
export const forgotPassword = (email) =>
  apiClient.post('/api/v1/auth/forgot-password', { email }).then((r) => r.data)
export const resetPassword = (payload) =>
  apiClient.post('/api/v1/auth/reset-password', payload).then((r) => r.data)

// Documents
export const uploadPdfDocument = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return apiClient
    .post('/api/v1/documents', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    .then((r) => r.data)
}

export const getDocumentDetail = (documentId) =>
  apiClient.get(`/api/v1/documents/${documentId}`).then((r) => r.data)

export const deleteDocument = (documentId) =>
  apiClient.delete(`/api/v1/documents/${documentId}`).then((r) => r.data)

// Verification & Analysis
export const runAnalysis = (payload, analysisId) =>
  apiClient
    .post('/api/v1/analyze', payload, {
      params: analysisId ? { analysis_id: analysisId } : undefined,
      timeout: 600000,
    })
    .then((r) => r.data)

export const startAnalysisJob = (payload, analysisId) =>
  apiClient
    .post('/api/v1/analyze/start', payload, {
      params: analysisId ? { analysis_id: analysisId } : undefined,
      timeout: 30000,
    })
    .then((r) => r.data)

export const getAnalysisStatus = (analysisId) =>
  apiClient.get(`/api/v1/analyses/${analysisId}/status`, { timeout: 15000 }).then((r) => r.data)

export const listAnalyses = (paramsOrLimit = 50) => {
  const params =
    typeof paramsOrLimit === 'number'
      ? { limit: paramsOrLimit }
      : { limit: 50, ...(paramsOrLimit || {}) }
  return apiClient.get('/api/v1/analyses', { params }).then((r) => r.data)
}

export const getAnalysis = (analysisId) =>
  apiClient.get(`/api/v1/analyses/${analysisId}`).then((r) => r.data)

export const deleteAnalysis = (analysisId) =>
  apiClient.delete(`/api/v1/analyses/${analysisId}`).then((r) => r.data)

export const renameAnalysis = (analysisId, title) =>
  apiClient.patch(`/api/v1/analyses/${analysisId}/rename`, { title }).then((r) => r.data)

export const toggleFavoriteAnalysis = (analysisId, isFavorite) =>
  apiClient
    .patch(`/api/v1/analyses/${analysisId}/favorite`, { is_favorite: isFavorite })
    .then((r) => r.data)

export const bulkDeleteAnalyses = (analysisIds) =>
  apiClient.post('/api/v1/analyses/bulk-delete', { analysis_ids: analysisIds }).then((r) => r.data)

export const healClaim = (analysisId, claimId, correctedText) =>
  apiClient
    .post(`/api/v1/analyses/${analysisId}/claims/${claimId}/heal`, {
      corrected_text: correctedText || null,
    })
    .then((r) => r.data)

export const reverifyClaim = (analysisId, claimId, body = {}) =>
  apiClient
    .post(`/api/v1/analyses/${analysisId}/claims/${claimId}/reverify`, body)
    .then((r) => r.data)

// Benchmarks & Analytics
export const runBenchmarkSuite = (payload) =>
  apiClient
    .post('/api/v1/evaluations/runs', payload, { timeout: 600000 })
    .then((r) => r.data)

export const listBenchmarkRuns = () =>
  apiClient.get('/api/v1/evaluations/runs').then((r) => r.data)

export const getAnalyticsSummary = () =>
  apiClient.get('/api/v1/analytics/summary').then((r) => r.data)

// SaaS Dashboard, Profile, Settings, Notifications, Usage, Admin
export const getUserDashboard = () => apiClient.get('/api/v1/dashboard').then((r) => r.data)

export const getMyProfile = () => apiClient.get('/api/v1/profile').then((r) => r.data)
export const updateMyProfile = (payload) => apiClient.patch('/api/v1/profile', payload).then((r) => r.data)
export const uploadMyAvatar = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return apiClient
    .post('/api/v1/profile/avatar', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    .then((r) => r.data)
}
export const changeMyPassword = (payload) =>
  apiClient.post('/api/v1/profile/change-password', payload).then((r) => r.data)
export const exportMyData = () => apiClient.get('/api/v1/profile/export').then((r) => r.data)
export const deleteMyAccount = (payload) =>
  apiClient.post('/api/v1/profile/delete', payload).then((r) => r.data)

export const getUserSettings = () => apiClient.get('/api/v1/user-settings').then((r) => r.data)
export const updateUserSettings = (payload) =>
  apiClient.put('/api/v1/user-settings', payload).then((r) => r.data)

export const listNotifications = (limit = 50) =>
  apiClient.get('/api/v1/notifications', { params: { limit } }).then((r) => r.data)
export const markNotificationRead = (notificationId) =>
  apiClient.post(`/api/v1/notifications/${notificationId}/read`).then((r) => r.data)
export const markAllNotificationsRead = () =>
  apiClient.post('/api/v1/notifications/read-all').then((r) => r.data)
export const deleteNotification = (notificationId) =>
  apiClient.delete(`/api/v1/notifications/${notificationId}`).then((r) => r.data)

export const getUsageSummary = () => apiClient.get('/api/v1/usage').then((r) => r.data)

export const getAdminOverview = () => apiClient.get('/api/v1/admin/overview').then((r) => r.data)
export const listAdminUsers = (params = {}) =>
  apiClient.get('/api/v1/admin/users', { params }).then((r) => r.data)
export const updateAdminUser = (userId, payload) =>
  apiClient.patch(`/api/v1/admin/users/${userId}`, payload).then((r) => r.data)
export const deleteAdminUser = (userId) =>
  apiClient.delete(`/api/v1/admin/users/${userId}`).then((r) => r.data)
export const getAdminMonitoring = () => apiClient.get('/api/v1/admin/monitoring').then((r) => r.data)

export const subscribeToAnalysisEvents = (analysisId, onEvent, onDone) => {
  const token = getCurrentAccessToken()
  const qs = token ? `?token=${encodeURIComponent(token)}` : ''
  const source = new EventSource(`/api/v1/analyses/${analysisId}/events${qs}`)
  let settled = false
  let finishReady = () => {}

  const ready = new Promise((resolve) => {
    const timer = setTimeout(() => finishReady(), 400)
    finishReady = () => {
      if (!settled) {
        settled = true
        clearTimeout(timer)
        resolve()
      }
    }
    source.onopen = finishReady
  })

  source.onmessage = (msg) => {
    try {
      const parsed = JSON.parse(msg.data)
      onEvent?.(parsed)
    } catch {
      // ignore keepalive/malformed
    }
  }
  source.addEventListener('done', () => {
    finishReady()
    source.close()
    onDone?.()
  })
  source.onerror = () => {
    finishReady()
    if (source.readyState === EventSource.CLOSED) {
      onDone?.()
    }
  }
  return {
    unsubscribe: () => {
      finishReady()
      source.close()
    },
    ready,
  }
}
