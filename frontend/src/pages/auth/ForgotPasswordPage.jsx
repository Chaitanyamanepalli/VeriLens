import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Mail, Loader2, ArrowLeft, KeyRound } from 'lucide-react'
import AuthShell from '../../components/auth/AuthShell'
import { forgotPassword } from '../../api/endpoints'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      const res = await forgotPassword(email.trim())
      setResult(res)
    } catch (err) {
      setError(err.message || 'Unable to process password reset request.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthShell showTabs={false}>
      <div className="space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-[#FFF4ED] border border-[#F3A16F]/40 flex items-center justify-center">
            <KeyRound className="w-5 h-5 text-[#E98242]" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">Reset your password</h1>
            <p className="text-xs text-[#777777]">Enter your registered email to receive reset instructions.</p>
          </div>
        </div>

        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            {error}
          </div>
        )}

        {result ? (
          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
            <p className="font-medium leading-relaxed">{result.message}</p>
            {result.delivery_mode === 'development_log' && (
              <p className="text-[#555555] leading-relaxed">
                SMTP is not configured on this server. Check your backend console logs for the development password reset URL/token.
              </p>
            )}
            <Link
              to="/reset-password"
              className="inline-block font-semibold text-[#E98242] hover:underline"
            >
              Proceed to enter reset token &rarr;
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="forgot-email" className="block text-xs font-semibold">
                Email Address
              </label>
              <div className="relative group">
                <Mail className="w-4 h-4 text-[#777777] group-focus-within:text-[#E98242] transition-colors absolute left-3.5 top-3" />
                <input
                  id="forgot-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@organization.com"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm transition-all focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-[#E98242] to-[#F3A16F] text-white font-semibold text-sm hover:brightness-105 disabled:opacity-60 flex items-center justify-center gap-2 shadow-md shadow-[#E98242]/20"
            >
              {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              <span>Send Reset Instructions</span>
            </button>
          </form>
        )}

        <Link
          to="/signin"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#777777] hover:text-[#252525]"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          Back to Sign In
        </Link>
      </div>
    </AuthShell>
  )
}
