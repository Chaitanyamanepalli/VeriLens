import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { CheckCircle2, Loader2, MailCheck, AlertCircle } from 'lucide-react'
import AuthShell from '../../components/auth/AuthShell'
import { resendVerificationEmail, verifyEmailToken } from '../../api/endpoints'
import { useAuth } from '../../context/AuthContext'

export default function VerifyEmailPage() {
  const [params] = useSearchParams()
  const { user, isAuthenticated, updateUserState } = useAuth()
  const initialToken = params.get('token') || ''
  const justSignedUp = params.get('justSignedUp') === '1'

  const [token, setToken] = useState(initialToken)
  const [email, setEmail] = useState(user?.email || '')
  const [statusMsg, setStatusMsg] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  const submitVerify = async (tok) => {
    if (!tok.trim()) return
    setLoading(true)
    setError(null)
    try {
      const res = await verifyEmailToken(tok.trim())
      setStatusMsg(res.message)
      updateUserState({ is_verified: true })
    } catch (err) {
      setError(err.message || 'Verification token could not be confirmed.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (initialToken && !justSignedUp) {
      submitVerify(initialToken)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialToken])

  const handleResend = async (e) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      const res = await resendVerificationEmail(email.trim())
      setStatusMsg(
        res.delivery_mode === 'development_log'
          ? `${res.message} (SMTP is unconfigured — see backend console logs for token/URL).`
          : res.message,
      )
    } catch (err) {
      setError(err.message || 'Failed to resend verification email.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell showTabs={false}>
      <div className="space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-[#FFF4ED] border border-[#F3A16F]/40 flex items-center justify-center">
            <MailCheck className="w-5 h-5 text-[#E98242]" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">Email Verification</h1>
            <p className="text-xs text-[#777777]">Confirm ownership of your email address.</p>
          </div>
        </div>

        {justSignedUp && (
          <div className="rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 leading-relaxed">
            Account created! If SMTP is not configured locally, the development verification token has been pre-filled below so you can verify immediately or continue directly to your dashboard.
          </div>
        )}

        {error && (
          <div className="flex items-start gap-2 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {statusMsg && (
          <div className="flex items-start gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-emerald-600" />
            <span>{statusMsg}</span>
          </div>
        )}

        <div className="space-y-3">
          <label className="block text-xs font-semibold">Verification Token</label>
          <input
            type="text"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste verification token"
            className="w-full px-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs font-mono focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
          />
          <button
            type="button"
            disabled={loading || !token.trim()}
            onClick={() => submitVerify(token)}
            className="w-full py-3 rounded-xl bg-gradient-to-r from-[#E98242] to-[#F3A16F] text-white font-semibold text-sm hover:brightness-105 disabled:opacity-60 flex items-center justify-center gap-2 shadow-md shadow-[#E98242]/20"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
            <span>Verify Email</span>
          </button>
        </div>

        <form onSubmit={handleResend} className="pt-4 border-t border-[#ECE8E3] space-y-2.5">
          <div className="text-xs font-semibold text-[#555555]">Need a fresh verification link?</div>
          <div className="flex gap-2">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@organization.com"
              className="flex-1 px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-xs focus:outline-none focus:border-[#E98242]"
            />
            <button
              type="submit"
              disabled={loading}
              className="px-3.5 py-2 rounded-xl border border-[#ECE8E3] bg-white text-xs font-semibold hover:border-[#E98242]"
            >
              Resend
            </button>
          </div>
        </form>

        <div className="flex items-center justify-between pt-2 text-xs">
          <Link to={isAuthenticated ? '/dashboard' : '/signin'} className="font-semibold text-[#E98242] hover:underline">
            {isAuthenticated ? 'Continue to Dashboard →' : 'Back to Sign In →'}
          </Link>
        </div>
      </div>
    </AuthShell>
  )
}
