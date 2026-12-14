import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { CheckCircle2, Eye, EyeOff, Loader2, Lock } from 'lucide-react'
import AuthShell from '../../components/auth/AuthShell'
import { resetPassword } from '../../api/endpoints'

export default function ResetPasswordPage() {
  const [params] = useSearchParams()
  const [token, setToken] = useState(params.get('token') || '')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [doneMessage, setDoneMessage] = useState(null)
  const [error, setError] = useState(null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    setSubmitting(true)
    try {
      const res = await resetPassword({
        token: token.trim(),
        new_password: newPassword,
        confirm_password: confirmPassword,
      })
      setDoneMessage(res.message)
    } catch (err) {
      setError(err.message || 'Could not reset password.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthShell showTabs={false}>
      <div className="space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-[#FFF4ED] border border-[#F3A16F]/40 flex items-center justify-center">
            <Lock className="w-5 h-5 text-[#E98242]" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">Choose a new password</h1>
            <p className="text-xs text-[#777777]">Reset tokens expire automatically and invalidate prior sessions.</p>
          </div>
        </div>

        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            {error}
          </div>
        )}

        {doneMessage ? (
          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              <span>{doneMessage}</span>
            </div>
            <Link
              to="/signin"
              className="inline-block px-4 py-2 rounded-xl bg-gradient-to-r from-[#E98242] to-[#F3A16F] text-white font-semibold"
            >
              Sign In Now
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label className="block text-xs font-semibold">Reset Token</label>
              <input
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Paste reset token"
                className="w-full px-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs font-mono focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
              />
            </div>
            <div className="space-y-1.5">
              <label className="block text-xs font-semibold">New Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Min 8 chars, upper/lower/digit"
                  className="w-full px-3.5 pr-10 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  className="absolute right-3 top-2.5 text-[#777777]"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>
            <div className="space-y-1.5">
              <label className="block text-xs font-semibold">Confirm New Password</label>
              <input
                type={showPassword ? 'text' : 'password'}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-[#E98242] to-[#F3A16F] text-white font-semibold text-sm hover:brightness-105 disabled:opacity-60 flex items-center justify-center gap-2 shadow-md shadow-[#E98242]/20"
            >
              {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              <span>Update Password</span>
            </button>
          </form>
        )}
      </div>
    </AuthShell>
  )
}
