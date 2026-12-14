import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { User, Camera, ShieldCheck, AlertTriangle, Trash2, KeyRound, CheckCircle2, Loader2 } from 'lucide-react'
import {
  changeMyPassword,
  deleteMyAccount,
  getMyProfile,
  updateMyProfile,
  uploadMyAvatar,
} from '../api/endpoints'
import { useAuth } from '../context/AuthContext'

export default function ProfilePage() {
  const { updateUserState, logout } = useAuth()
  const navigate = useNavigate()

  const [profile, setProfile] = useState(null)
  const [form, setForm] = useState({ full_name: '', email: '', organization: '', bio: '' })
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '', confirm_password: '' })
  const [delForm, setDelForm] = useState({ password: '', confirm_text: '' })
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(true)
  const [avatarBust, setAvatarBust] = useState(0)

  const load = async () => {
    setLoading(true)
    try {
      const p = await getMyProfile()
      setProfile(p)
      setForm({
        full_name: p.full_name || '',
        email: p.email || '',
        organization: p.organization || '',
        bio: p.bio || '',
      })
    } catch (e) {
      setErr(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleSaveProfile = async (e) => {
    e.preventDefault()
    setMsg(null)
    setErr(null)
    try {
      const updated = await updateMyProfile(form)
      setProfile(updated)
      updateUserState({
        full_name: updated.full_name,
        email: updated.email,
        is_verified: updated.is_verified,
      })
      setMsg(
        updated.email !== profile.email
          ? 'Profile updated. Please verify your new email address via the verification link.'
          : 'Profile updated successfully.',
      )
    } catch (e2) {
      setErr(e2.message || 'Failed to save profile.')
    }
  }

  const handleAvatarUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setMsg(null)
    setErr(null)
    try {
      const updated = await uploadMyAvatar(file)
      setProfile(updated)
      setAvatarBust(Date.now())
      updateUserState({ avatar_url: updated.avatar_url })
      setMsg('Profile picture updated.')
    } catch (e2) {
      setErr(e2.message || 'Failed to upload avatar.')
    }
  }

  const handleChangePassword = async (e) => {
    e.preventDefault()
    setMsg(null)
    setErr(null)
    try {
      const res = await changeMyPassword(pwForm)
      setPwForm({ current_password: '', new_password: '', confirm_password: '' })
      setMsg(res.message)
    } catch (e2) {
      setErr(e2.message || 'Password change failed.')
    }
  }

  const handleDeleteAccount = async (e) => {
    e.preventDefault()
    setMsg(null)
    setErr(null)
    try {
      await deleteMyAccount(delForm)
      await logout()
      navigate('/signin', { replace: true })
    } catch (e2) {
      setErr(e2.message || 'Could not delete account.')
    }
  }

  if (loading || !profile) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 flex items-center gap-2 text-sm text-[#777777]">
        <Loader2 className="w-4 h-4 animate-spin text-[#E98242]" />
        Loading profile...
      </div>
    )
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <User className="w-6 h-6 text-[#E98242]" />
          My Profile
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Manage your identity, avatar, password, and account lifecycle.
        </p>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-900">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{msg}</span>
        </div>
      )}
      {err && (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{err}</span>
        </div>
      )}

      {/* Identity Overview + Avatar */}
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 shadow-card flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="relative w-16 h-16 rounded-full bg-[#E98242] text-white font-bold text-xl flex items-center justify-center overflow-hidden border-2 border-[#ECE8E3]">
            {profile.avatar_url ? (
              <img
                src={`${profile.avatar_url}?t=${avatarBust}`}
                alt={profile.full_name}
                className="w-full h-full object-cover"
              />
            ) : (
              profile.full_name?.[0]?.toUpperCase() || 'V'
            )}
          </div>
          <div>
            <div className="text-lg font-bold text-[#252525]">{profile.full_name}</div>
            <div className="text-xs text-[#777777]">{profile.email}</div>
            <div className="flex flex-wrap items-center gap-2 mt-2">
              <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#FAF9F7] border border-[#ECE8E3] uppercase">
                {profile.role}
              </span>
              {profile.is_verified ? (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  <ShieldCheck className="w-3 h-3" /> Verified Email
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => navigate('/verify-email')}
                  className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100"
                >
                  Unverified — Verify Now
                </button>
              )}
              <span className="text-[11px] text-[#777777]">
                Joined {new Date(profile.created_at).toLocaleDateString()}
              </span>
            </div>
          </div>
        </div>

        <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] hover:border-[#E98242] text-xs font-semibold cursor-pointer">
          <Camera className="w-4 h-4 text-[#E98242]" />
          <span>Upload Photo</span>
          <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={handleAvatarUpload} />
        </label>
      </div>

      {/* Edit Profile Form */}
      <form onSubmit={handleSaveProfile} className="bg-white border border-[#ECE8E3] rounded-2xl p-6 shadow-card space-y-4">
        <h2 className="text-sm font-bold text-[#252525]">Profile Information</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1">
            <label className="block text-xs font-semibold">Full Name</label>
            <input
              type="text"
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242]"
            />
          </div>
          <div className="space-y-1">
            <label className="block text-xs font-semibold">Email Address</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242]"
            />
          </div>
          <div className="space-y-1 sm:col-span-2">
            <label className="block text-xs font-semibold">Organization / Role</label>
            <input
              type="text"
              value={form.organization}
              onChange={(e) => setForm({ ...form, organization: e.target.value })}
              placeholder="e.g., AI Safety Lab"
              className="w-full px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242]"
            />
          </div>
          <div className="space-y-1 sm:col-span-2">
            <label className="block text-xs font-semibold">Bio</label>
            <textarea
              rows={2}
              value={form.bio}
              onChange={(e) => setForm({ ...form, bio: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242]"
            />
          </div>
        </div>
        <button
          type="submit"
          className="px-4 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334]"
        >
          Save Profile Changes
        </button>
      </form>

      {/* Change Password */}
      <form onSubmit={handleChangePassword} className="bg-white border border-[#ECE8E3] rounded-2xl p-6 shadow-card space-y-4">
        <h2 className="text-sm font-bold text-[#252525] flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-[#E98242]" />
          Change Password
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <input
            type="password"
            required
            placeholder="Current password"
            value={pwForm.current_password}
            onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
            className="px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242]"
          />
          <input
            type="password"
            required
            placeholder="New password"
            value={pwForm.new_password}
            onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
            className="px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242]"
          />
          <input
            type="password"
            required
            placeholder="Confirm new password"
            value={pwForm.confirm_password}
            onChange={(e) => setPwForm({ ...pwForm, confirm_password: e.target.value })}
            className="px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242]"
          />
        </div>
        <button
          type="submit"
          className="px-4 py-2 rounded-xl bg-[#202124] text-white text-xs font-semibold hover:bg-black"
        >
          Update Password
        </button>
      </form>

      {/* Danger Zone: Delete Account */}
      <form onSubmit={handleDeleteAccount} className="bg-red-50/70 border border-red-200 rounded-2xl p-6 space-y-3">
        <h2 className="text-sm font-bold text-red-800 flex items-center gap-2">
          <Trash2 className="w-4 h-4" />
          Delete Account
        </h2>
        <p className="text-xs text-red-700">
          Permanently deletes your account, all saved analyses, claims, and uploaded PDFs. Enter your password and type <strong>DELETE</strong> to confirm.
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            type="password"
            required
            placeholder="Your password"
            value={delForm.password}
            onChange={(e) => setDelForm({ ...delForm, password: e.target.value })}
            className="px-3 py-2 rounded-xl border border-red-200 bg-white text-xs"
          />
          <input
            type="text"
            required
            placeholder="Type DELETE"
            value={delForm.confirm_text}
            onChange={(e) => setDelForm({ ...delForm, confirm_text: e.target.value })}
            className="px-3 py-2 rounded-xl border border-red-200 bg-white text-xs font-mono"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-red-600 text-white text-xs font-semibold hover:bg-red-700"
          >
            Permanently Delete Account
          </button>
        </div>
      </form>
    </div>
  )
}
