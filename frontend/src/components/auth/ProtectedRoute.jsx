import { Navigate, useLocation } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import BrandLogo from '../common/BrandLogo'
import { useAuth } from '../../context/AuthContext'

export function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 bg-[#FAF9F7] text-[#252525]">
        <BrandLogo size="lg" showText darkText />
        <div className="flex items-center gap-2 text-xs font-medium text-[#777777]">
          <Loader2 className="w-4 h-4 animate-spin text-[#E98242]" />
          <span>Restoring VeriLens session...</span>
        </div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/signin" replace state={{ from: location.pathname + location.search }} />
  }

  return children
}

export function AdminRoute({ children }) {
  const { isAuthenticated, isAdmin, loading } = useAuth()

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#FAF9F7]">
        <Loader2 className="w-5 h-5 animate-spin text-[#E98242]" />
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/signin" replace />
  }

  if (!isAdmin) {
    return <Navigate to="/dashboard" replace />
  }

  return children
}
