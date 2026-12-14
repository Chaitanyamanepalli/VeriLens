import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useNavigate, useSearchParams } from 'react-router-dom'
import Sidebar from './components/layout/Sidebar'
import TopBar from './components/layout/TopBar'
import { AuthProvider, useAuth } from './context/AuthContext'
import { AdminRoute, ProtectedRoute } from './components/auth/ProtectedRoute'
import VerificationPage from './pages/VerificationPage'
import HistoryPage from './pages/HistoryPage'
import BenchmarksPage from './pages/BenchmarksPage'
import ClaimsGraphPage from './pages/ClaimsGraphPage'
import ModelSettingsPage from './pages/ModelSettingsPage'
import AnalyticsPage from './pages/AnalyticsPage'
import CompareModelsPage from './pages/CompareModelsPage'
import DashboardPage from './pages/DashboardPage'
import ProfilePage from './pages/ProfilePage'
import SettingsPage from './pages/SettingsPage'
import NotificationsPage from './pages/NotificationsPage'
import UsagePage from './pages/UsagePage'
import AdminOverviewPage from './pages/admin/AdminOverviewPage'
import AdminUsersPage from './pages/admin/AdminUsersPage'
import AdminMonitoringPage from './pages/admin/AdminMonitoringPage'
import SignInPage from './pages/auth/SignInPage'
import SignUpPage from './pages/auth/SignUpPage'
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage'
import ResetPasswordPage from './pages/auth/ResetPasswordPage'
import VerifyEmailPage from './pages/auth/VerifyEmailPage'
import { getProvidersStatus, getReadiness, listNotifications } from './api/endpoints'

function RootRedirect() {
  const [searchParams] = useSearchParams()
  const analysisParam = searchParams.get('analysis')
  if (analysisParam) {
    return <Navigate to={`/verify?analysis=${encodeURIComponent(analysisParam)}`} replace />
  }
  return <Navigate to="/dashboard" replace />
}

function AuthenticatedWorkspace() {
  const { isAuthenticated } = useAuth()
  const [readiness, setReadiness] = useState(null)
  const [providersStatus, setProvidersStatus] = useState(null)
  const [unreadNotifications, setUnreadNotifications] = useState(0)
  const [mode, setMode] = useState('web')
  const [analysis, setAnalysis] = useState(null)
  const [mobileOpen, setMobileOpen] = useState(false)
  const navigate = useNavigate()

  const refreshSystemStatus = () => {
    getReadiness().then(setReadiness).catch(() => {})
    if (isAuthenticated) {
      getProvidersStatus().then(setProvidersStatus).catch(() => {})
      listNotifications(20)
        .then((res) => setUnreadNotifications(res?.unread_count || 0))
        .catch(() => {})
    }
  }

  useEffect(() => {
    refreshSystemStatus()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated])

  const handleSelectMode = (nextMode) => {
    setMode(nextMode)
    navigate('/verify')
  }

  return (
    <div className="min-h-screen flex bg-[#FAF9F7] text-[#252525]">
      <Sidebar
        activeMode={mode}
        onSelectMode={handleSelectMode}
        unreadNotifications={unreadNotifications}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          readiness={readiness}
          unreadNotifications={unreadNotifications}
          onOpenMobile={() => setMobileOpen(true)}
        />

        <main className="flex-1 p-4 sm:p-8 max-w-[1440px] w-full mx-auto">
          <Routes>
            <Route path="/" element={<RootRedirect />} />
            <Route
              path="/dashboard"
              element={
                <DashboardPage
                  onSelectMode={setMode}
                  onLoadAnalysis={setAnalysis}
                />
              }
            />
            <Route
              path="/verify"
              element={
                <VerificationPage
                  providersStatus={providersStatus}
                  mode={mode}
                  onChangeMode={setMode}
                  analysis={analysis}
                  onChangeAnalysis={setAnalysis}
                />
              }
            />
            <Route
              path="/history"
              element={<HistoryPage onLoadAnalysis={setAnalysis} />}
            />
            <Route
              path="/benchmarks"
              element={<BenchmarksPage providersStatus={providersStatus} />}
            />
            <Route
              path="/claims-graph"
              element={<ClaimsGraphPage analysis={analysis} />}
            />
            <Route
              path="/model-settings"
              element={
                <ModelSettingsPage
                  providersStatus={providersStatus}
                  readiness={readiness}
                  onRefresh={refreshSystemStatus}
                />
              }
            />
            <Route path="/analytics" element={<AnalyticsPage />} />
            <Route
              path="/compare"
              element={<CompareModelsPage providersStatus={providersStatus} />}
            />
            <Route path="/profile" element={<ProfilePage />} />
            <Route
              path="/settings"
              element={<SettingsPage providersStatus={providersStatus} />}
            />
            <Route
              path="/notifications"
              element={<NotificationsPage onCountChange={setUnreadNotifications} />}
            />
            <Route path="/usage" element={<UsagePage />} />

            <Route
              path="/admin"
              element={
                <AdminRoute>
                  <AdminOverviewPage />
                </AdminRoute>
              }
            />
            <Route
              path="/admin/users"
              element={
                <AdminRoute>
                  <AdminUsersPage />
                </AdminRoute>
              }
            />
            <Route
              path="/admin/monitoring"
              element={
                <AdminRoute>
                  <AdminMonitoringPage />
                </AdminRoute>
              }
            />
          </Routes>
        </main>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/signin" element={<SignInPage />} />
        <Route path="/signup" element={<SignUpPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route
          path="/*"
          element={
            <ProtectedRoute>
              <AuthenticatedWorkspace />
            </ProtectedRoute>
          }
        />
      </Routes>
    </AuthProvider>
  )
}
