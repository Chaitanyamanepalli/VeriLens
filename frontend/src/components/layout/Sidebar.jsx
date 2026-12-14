import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Home,
  History,
  BarChart3,
  Share2,
  Settings,
  LineChart,
  Globe,
  FileText,
  Layers,
  User,
  Bell,
  Gauge,
  ShieldAlert,
  Users,
  Server,
  Sliders,
  X,
} from 'lucide-react'
import BrandLogo from '../common/BrandLogo'
import { useAuth } from '../../context/AuthContext'

const MAIN_NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/verify', label: 'New Verification', icon: Home },
  { to: '/history', label: 'History', icon: History },
  { to: '/claims-graph', label: 'Claims Graph', icon: Share2 },
  { to: '/benchmarks', label: 'Benchmarks', icon: BarChart3 },
  { to: '/analytics', label: 'Analytics', icon: LineChart },
  { to: '/compare', label: 'Compare Models', icon: Layers },
  { to: '/model-settings', label: 'Model Settings', icon: Sliders },
]

const ACCOUNT_NAV = [
  { to: '/profile', label: 'My Profile', icon: User },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/notifications', label: 'Notifications', icon: Bell, hasBadge: true },
  { to: '/usage', label: 'Usage & Limits', icon: Gauge },
]

const ADMIN_NAV = [
  { to: '/admin', label: 'Admin Overview', icon: ShieldAlert, end: true },
  { to: '/admin/users', label: 'User Management', icon: Users },
  { to: '/admin/monitoring', label: 'System Monitoring', icon: Server },
]

export default function Sidebar({
  activeMode,
  onSelectMode,
  unreadNotifications = 0,
  mobileOpen,
  onCloseMobile,
}) {
  const { isAdmin } = useAuth()

  const renderNavLink = (item) => {
    const Icon = item.icon
    return (
      <NavLink
        key={item.to}
        to={item.to}
        end={item.end}
        onClick={onCloseMobile}
        className={({ isActive }) =>
          `flex items-center justify-between px-3.5 py-2 rounded-xl text-sm font-medium transition-colors ${
            isActive
              ? 'bg-[#E98242] text-white shadow-sm'
              : 'text-neutral-300 hover:bg-white/5 hover:text-white'
          }`
        }
      >
        <span className="flex items-center gap-3">
          <Icon className="w-4 h-4 shrink-0" />
          <span>{item.label}</span>
        </span>
        {item.hasBadge && unreadNotifications > 0 ? (
          <span className="px-1.5 py-0.5 rounded-full bg-white text-[#202124] text-[10px] font-bold">
            {unreadNotifications}
          </span>
        ) : null}
      </NavLink>
    )
  }

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-30 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-[#202124] text-white flex flex-col justify-between transition-transform duration-200 shrink-0 overflow-y-auto ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="p-5">
          {/* Brand Logo */}
          <div className="flex items-center justify-between mb-6">
            <BrandLogo size="md" showText />
            <button
              type="button"
              onClick={onCloseMobile}
              className="lg:hidden p-1 text-neutral-400 hover:text-white"
              aria-label="Close navigation"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Main Navigation */}
          <nav className="space-y-1" aria-label="Main navigation">
            {MAIN_NAV.map(renderNavLink)}
          </nav>

          {/* Verification Modes Section */}
          <div className="mt-5 pt-4 border-t border-white/10">
            <div className="px-2 mb-2 text-[11px] font-semibold uppercase tracking-wider text-neutral-400">
              Verification
            </div>
            <div className="space-y-1.5">
              <button
                type="button"
                onClick={() => {
                  onSelectMode?.('web')
                  onCloseMobile?.()
                }}
                className={`w-full flex items-center gap-3 px-3.5 py-2 rounded-xl text-sm font-medium border transition-colors ${
                  activeMode === 'web'
                    ? 'border-[#E98242] bg-[#E98242]/15 text-white'
                    : 'border-transparent text-neutral-300 hover:bg-white/5'
                }`}
              >
                <Globe className="w-4 h-4 text-[#F3A16F]" />
                <span>Web Verification</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  onSelectMode?.('pdf')
                  onCloseMobile?.()
                }}
                className={`w-full flex items-center gap-3 px-3.5 py-2 rounded-xl text-sm font-medium border transition-colors ${
                  activeMode === 'pdf'
                    ? 'border-[#E98242] bg-[#E98242]/15 text-white'
                    : 'border-transparent text-neutral-300 hover:bg-white/5'
                }`}
              >
                <FileText className="w-4 h-4 text-[#F3A16F]" />
                <span>PDF Verification</span>
              </button>
            </div>
          </div>

          {/* Account Section */}
          <div className="mt-5 pt-4 border-t border-white/10">
            <div className="px-2 mb-2 text-[11px] font-semibold uppercase tracking-wider text-neutral-400">
              Account
            </div>
            <nav className="space-y-1" aria-label="Account navigation">
              {ACCOUNT_NAV.map(renderNavLink)}
            </nav>
          </div>

          {/* Admin Section (Admin Role Only) */}
          {isAdmin && (
            <div className="mt-5 pt-4 border-t border-white/10">
              <div className="px-2 mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#F3A16F]">
                Administration
              </div>
              <nav className="space-y-1" aria-label="Admin navigation">
                {ADMIN_NAV.map(renderNavLink)}
              </nav>
            </div>
          )}
        </div>

        {/* Bottom Telescope Horizon Accent */}
        <div className="relative h-24 overflow-hidden select-none pointer-events-none shrink-0">
          <svg viewBox="0 0 260 110" className="w-full h-full" preserveAspectRatio="none">
            <defs>
              <linearGradient id="dusk" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#202124" stopOpacity="0" />
                <stop offset="100%" stopColor="#E98242" stopOpacity="0.45" />
              </linearGradient>
            </defs>
            <rect width="260" height="110" fill="url(#dusk)" />
            <path d="M0 90 Q80 65 160 88 T260 80 L260 110 L0 110 Z" fill="#C9642A" fillOpacity="0.45" />
            <path d="M0 98 Q110 80 260 95 L260 110 L0 110 Z" fill="#E98242" fillOpacity="0.65" />
            <g transform="translate(88, 42)" stroke="#F3A16F" strokeWidth="2" fill="none">
              <line x1="20" y1="22" x2="10" y2="48" />
              <line x1="20" y1="22" x2="30" y2="48" />
              <line x1="20" y1="22" x2="20" y2="48" />
              <line x1="5" y1="26" x2="38" y2="10" strokeWidth="4" strokeLinecap="round" />
            </g>
          </svg>
        </div>
      </aside>
    </>
  )
}
