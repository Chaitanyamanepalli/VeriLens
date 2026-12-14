import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Sliders,
  Cpu,
  Bell,
  Shield,
  Database,
  Download,
  LogOut,
  Trash2,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react'
import {
  exportMyData,
  getMyProfile,
  getUserSettings,
  listUserSessions,
  revokeUserSession,
  updateMyProfile,
  updateUserSettings,
} from '../api/endpoints'
import { useAuth } from '../context/AuthContext'

const TABS = [
  { id: 'general', label: 'General', icon: Sliders },
  { id: 'models', label: 'AI Models', icon: Cpu },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'security', label: 'Security', icon: Shield },
  { id: 'privacy', label: 'Privacy & Data', icon: Database },
]

export default function SettingsPage({ providersStatus }) {
  const { logoutAll } = useAuth()
  const navigate = useNavigate()

  const [tab, setTab] = useState('general')
  const [settings, setSettings] = useState(null)
  const [profilePrefs, setProfilePrefs] = useState({ timezone: 'UTC', date_format: 'YYYY-MM-DD' })
  const [sessions, setSessions] = useState([])
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)

  useEffect(() => {
    Promise.all([getUserSettings(), getMyProfile(), listUserSessions()])
      .then(([s, p, sess]) => {
        setSettings(s)
        setProfilePrefs({ timezone: p.timezone || 'UTC', date_format: p.date_format || 'YYYY-MM-DD' })
        setSessions(sess)
      })
      .catch((e) => setErr(e.message || 'Failed to load settings.'))
  }, [])

  const handleSave = async () => {
    setMsg(null)
    setErr(null)
    try {
      const [updated] = await Promise.all([
        updateUserSettings(settings),
        updateMyProfile(profilePrefs),
      ])
      setSettings(updated)
      setMsg('Preferences saved successfully.')
    } catch (e) {
      setErr(e.message || 'Failed to save preferences.')
    }
  }

  const handleExport = async () => {
    setErr(null)
    try {
      const data = await exportMyData()
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `verilens-data-export-${new Date().toISOString().slice(0, 10)}.json`
      a.click()
      URL.revokeObjectURL(url)
      setMsg('Exported your complete account data.')
    } catch (e) {
      setErr(e.message || 'Export failed.')
    }
  }

  const handleRevokeSession = async (id) => {
    try {
      await revokeUserSession(id)
      setSessions((prev) => prev.filter((s) => s.id !== id))
      setMsg('Session revoked.')
    } catch (e) {
      setErr(e.message)
    }
  }

  const handleLogoutAll = async () => {
    await logoutAll()
    navigate('/signin', { replace: true })
  }

  if (!settings) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 text-sm text-[#777777]">
        Loading settings...
      </div>
    )
  }

  const providers = providersStatus?.providers || []
  const selectedProv = providers.find((p) => p.id === settings.default_provider) || providers[0]
  const availableModels = selectedProv?.models || []

  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-[#252525]">Account Settings</h1>
          <p className="text-sm text-[#777777] mt-1">
            Personalize your AI defaults, notification rules, active sessions, and privacy controls.
          </p>
        </div>
        <button
          type="button"
          onClick={handleSave}
          className="px-4 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334]"
        >
          Save Preferences
        </button>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-900">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          <span>{msg}</span>
        </div>
      )}
      {err && (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
          <AlertTriangle className="w-4 h-4" />
          <span>{err}</span>
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-[#ECE8E3] pb-3">
        {TABS.map((t) => {
          const Icon = t.icon
          const active = tab === t.id
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold transition-colors ${
                active
                  ? 'bg-[#202124] text-white'
                  : 'bg-white border border-[#ECE8E3] text-[#555555] hover:border-[#E98242]'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          )
        })}
      </div>

      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 shadow-card space-y-5">
        {tab === 'general' && (
          <div className="space-y-4">
            <h2 className="text-sm font-bold">Display & Regional Preferences</h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="space-y-1">
                <label className="block text-xs font-semibold">Display Density</label>
                <select
                  value={settings.display_density}
                  onChange={(e) => setSettings({ ...settings, display_density: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
                >
                  <option value="comfortable">Comfortable</option>
                  <option value="compact">Compact</option>
                </select>
              </div>
              <div className="space-y-1">
                <label className="block text-xs font-semibold">Timezone</label>
                <input
                  type="text"
                  value={profilePrefs.timezone}
                  onChange={(e) => setProfilePrefs({ ...profilePrefs, timezone: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
                />
              </div>
              <div className="space-y-1">
                <label className="block text-xs font-semibold">Date Format</label>
                <select
                  value={profilePrefs.date_format}
                  onChange={(e) => setProfilePrefs({ ...profilePrefs, date_format: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
                >
                  <option value="YYYY-MM-DD">YYYY-MM-DD</option>
                  <option value="MM/DD/YYYY">MM/DD/YYYY</option>
                  <option value="DD/MM/YYYY">DD/MM/YYYY</option>
                </select>
              </div>
            </div>
            <div className="pt-2">
              <button
                type="button"
                onClick={() => navigate('/profile')}
                className="text-xs font-semibold text-[#E98242] hover:underline"
              >
                Edit profile identity, bio, or avatar &rarr;
              </button>
            </div>
          </div>
        )}

        {tab === 'models' && (
          <div className="space-y-4">
            <h2 className="text-sm font-bold">Default AI Provider & Model Preferences</h2>
            <p className="text-xs text-[#777777]">
              Applied automatically to your new verifications unless overridden per prompt. Server API keys stay isolated in the backend environment.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="block text-xs font-semibold">Default AI Provider</label>
                <select
                  value={settings.default_provider || ''}
                  onChange={(e) =>
                    setSettings({
                      ...settings,
                      default_provider: e.target.value || null,
                      default_generator_model: null,
                      default_verifier_model: null,
                    })
                  }
                  className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
                >
                  <option value="">Use Server Default ({providersStatus?.default_provider || 'ollama'})</option>
                  {providers.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="block text-xs font-semibold">Default Verification Mode</label>
                <select
                  value={settings.default_mode}
                  onChange={(e) => setSettings({ ...settings, default_mode: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
                >
                  <option value="web">Web Grounding</option>
                  <option value="pdf">PDF Grounding</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="block text-xs font-semibold">Default Generator Model</label>
                <select
                  value={settings.default_generator_model || ''}
                  onChange={(e) =>
                    setSettings({ ...settings, default_generator_model: e.target.value || null })
                  }
                  className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
                >
                  <option value="">Auto / Server Default</option>
                  {availableModels.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="block text-xs font-semibold">Default Verifier Model</label>
                <select
                  value={settings.default_verifier_model || ''}
                  onChange={(e) =>
                    setSettings({ ...settings, default_verifier_model: e.target.value || null })
                  }
                  className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
                >
                  <option value="">Auto / Server Default</option>
                  {availableModels.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        )}

        {tab === 'notifications' && (
          <div className="space-y-3">
            <h2 className="text-sm font-bold">Notification Preferences</h2>
            {[
              ['notify_verification_done', 'Verification completion & failure alerts'],
              ['notify_security_alerts', 'Security & password change alerts'],
              ['notify_usage_alerts', 'Usage limit approaching warnings'],
              ['email_notifications', 'Send optional email notifications when SMTP is enabled'],
            ].map(([key, label]) => (
              <label key={key} className="flex items-center gap-2.5 text-xs text-[#252525] cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(settings[key])}
                  onChange={(e) => setSettings({ ...settings, [key]: e.target.checked })}
                  className="rounded border-[#ECE8E3] text-[#E98242] focus:ring-[#E98242]"
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
        )}

        {tab === 'security' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold">Active Sessions</h2>
                <p className="text-xs text-[#777777]">Revoke unfamiliar devices or log out everywhere.</p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => navigate('/profile')}
                  className="px-3 py-1.5 rounded-xl border border-[#ECE8E3] text-xs font-semibold hover:border-[#E98242]"
                >
                  Change Password
                </button>
                <button
                  type="button"
                  onClick={handleLogoutAll}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-red-600 text-white text-xs font-semibold hover:bg-red-700"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Logout All Devices
                </button>
              </div>
            </div>

            <div className="divide-y divide-[#ECE8E3] border border-[#ECE8E3] rounded-xl">
              {sessions.map((s) => (
                <div key={s.id} className="p-3 flex items-center justify-between text-xs">
                  <div>
                    <div className="font-semibold text-[#252525] flex items-center gap-2">
                      <span>{s.user_agent || 'Web Session'}</span>
                      {s.is_current && (
                        <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px]">
                          Current
                        </span>
                      )}
                    </div>
                    <div className="text-[#777777] mt-0.5">
                      IP: {s.ip_address || 'local'} &bull; Last active {new Date(s.last_active_at).toLocaleString()}
                    </div>
                  </div>
                  {!s.is_current && (
                    <button
                      type="button"
                      onClick={() => handleRevokeSession(s.id)}
                      className="text-red-600 hover:underline font-semibold"
                    >
                      Revoke
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === 'privacy' && (
          <div className="space-y-4">
            <h2 className="text-sm font-bold">Data Retention & Export</h2>
            <div className="space-y-1 max-w-xs">
              <label className="block text-xs font-semibold">Analysis Retention Preference (days, 0 = forever)</label>
              <input
                type="number"
                min={0}
                max={3650}
                value={settings.retention_days}
                onChange={(e) => setSettings({ ...settings, retention_days: Number(e.target.value) || 0 })}
                className="w-full px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs"
              />
            </div>

            <div className="flex flex-wrap gap-3 pt-2">
              <button
                type="button"
                onClick={handleExport}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs font-semibold hover:border-[#E98242]"
              >
                <Download className="w-4 h-4 text-[#E98242]" />
                Export All My Data (JSON)
              </button>
              <button
                type="button"
                onClick={() => navigate('/profile')}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-red-200 bg-red-50 text-red-700 text-xs font-semibold hover:bg-red-100"
              >
                <Trash2 className="w-4 h-4" />
                Delete Account & Owned Data
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
