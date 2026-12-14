import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bell, Menu, User, Settings, Gauge, LogOut, ShieldAlert } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'

export default function TopBar({ readiness, unreadNotifications = 0, onOpenMobile }) {
  const { user, isAdmin, logout } = useAuth()
  const navigate = useNavigate()
  const [showUserMenu, setShowUserMenu] = useState(false)

  const ollamaUp = readiness?.ollama_reachable
  const groqReady = readiness?.groq_configured
  const tavilyReady = readiness?.tavily_configured

  const handleLogout = async () => {
    setShowUserMenu(false)
    await logout()
    navigate('/signin', { replace: true })
  }

  return (
    <header className="flex items-center justify-between px-4 sm:px-8 py-3.5 border-b border-[#ECE8E3] bg-[#FAF9F7]/90 backdrop-blur-sm sticky top-0 z-20">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobile}
          className="lg:hidden p-2 rounded-lg border border-[#ECE8E3] bg-white text-[#252525]"
          aria-label="Open menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <img
          src="/verilens-logo.png"
          alt="VeriLens"
          className="lg:hidden w-8 h-8 rounded-xl bg-white p-0.5 border border-[#ECE8E3] object-contain"
        />

        {/* Live System Status Pill */}
        <div className="hidden sm:flex items-center gap-2 text-xs px-3 py-1.5 rounded-full bg-white border border-[#ECE8E3] text-[#777777]">
          <span
            className={`w-2 h-2 rounded-full ${
              ollamaUp || groqReady ? 'bg-emerald-500' : 'bg-amber-500'
            }`}
          />
          <span>
            Local Ollama: <strong className="text-[#252525]">{ollamaUp ? 'Online' : 'Offline'}</strong>
          </span>
          <span className="text-[#ECE8E3]">|</span>
          <span>
            Web Search: <strong className="text-[#252525]">{tavilyReady ? 'Tavily Ready' : 'Demo/PDF Mode'}</strong>
          </span>
        </div>
      </div>

      <div className="flex items-center gap-3 relative">
        <button
          type="button"
          onClick={() => navigate('/notifications')}
          className="p-2 rounded-full bg-white border border-[#ECE8E3] text-[#252525] hover:border-[#E98242] transition-colors relative"
          aria-label="Notifications"
        >
          <Bell className="w-4 h-4" />
          {unreadNotifications > 0 && (
            <span className="w-2.5 h-2.5 rounded-full bg-[#E98242] absolute top-1 right-1 border border-white" />
          )}
        </button>

        <button
          type="button"
          onClick={() => setShowUserMenu((s) => !s)}
          className="w-9 h-9 rounded-full bg-[#E98242] text-white font-semibold text-sm flex items-center justify-center shadow-sm overflow-hidden border border-[#ECE8E3]"
          title={user?.full_name || 'Account menu'}
          aria-label="Open account menu"
        >
          {user?.avatar_url ? (
            <img src={user.avatar_url} alt={user.full_name} className="w-full h-full object-cover" />
          ) : (
            user?.full_name?.[0]?.toUpperCase() || 'V'
          )}
        </button>

        {showUserMenu && (
          <div className="absolute right-0 top-12 w-64 bg-white border border-[#ECE8E3] rounded-2xl shadow-card p-3 text-xs space-y-1 z-30">
            <div className="px-2.5 py-2 border-b border-[#ECE8E3] mb-1">
              <div className="font-bold text-sm text-[#252525] truncate">{user?.full_name}</div>
              <div className="text-[#777777] truncate">{user?.email}</div>
              <div className="mt-1 flex items-center gap-1.5">
                <span className="px-2 py-0.5 rounded-full bg-[#FAF9F7] border border-[#ECE8E3] text-[10px] font-semibold uppercase">
                  {user?.role}
                </span>
                {!user?.is_verified && (
                  <span className="px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 text-[10px]">
                    Unverified
                  </span>
                )}
              </div>
            </div>

            <button
              type="button"
              onClick={() => {
                setShowUserMenu(false)
                navigate('/profile')
              }}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-xl hover:bg-[#FAF9F7] text-[#252525] font-medium"
            >
              <User className="w-3.5 h-3.5 text-[#E98242]" />
              My Profile
            </button>
            <button
              type="button"
              onClick={() => {
                setShowUserMenu(false)
                navigate('/settings')
              }}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-xl hover:bg-[#FAF9F7] text-[#252525] font-medium"
            >
              <Settings className="w-3.5 h-3.5 text-[#E98242]" />
              Settings
            </button>
            <button
              type="button"
              onClick={() => {
                setShowUserMenu(false)
                navigate('/usage')
              }}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-xl hover:bg-[#FAF9F7] text-[#252525] font-medium"
            >
              <Gauge className="w-3.5 h-3.5 text-[#E98242]" />
              Usage &amp; Limits
            </button>
            {isAdmin && (
              <button
                type="button"
                onClick={() => {
                  setShowUserMenu(false)
                  navigate('/admin')
                }}
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-xl hover:bg-[#FAF9F7] text-[#252525] font-medium"
              >
                <ShieldAlert className="w-3.5 h-3.5 text-[#E98242]" />
                Admin Console
              </button>
            )}
            <div className="pt-1 border-t border-[#ECE8E3]">
              <button
                type="button"
                onClick={handleLogout}
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-xl hover:bg-red-50 text-red-600 font-semibold"
              >
                <LogOut className="w-3.5 h-3.5" />
                Sign Out
              </button>
            </div>
          </div>
        )}
      </div>
    </header>
  )
}
