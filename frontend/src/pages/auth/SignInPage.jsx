import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, Loader2, AlertCircle, Lock, Mail, ArrowRight } from 'lucide-react'
import AuthShell from '../../components/auth/AuthShell'
import { useAuth } from '../../context/AuthContext'

export default function SignInPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const redirectTo = location.state?.from || '/dashboard'

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [rememberMe, setRememberMe] = useState(true)
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.')
      return
    }
    setSubmitting(true)
    try {
      await login({ email: email.trim(), password, remember_me: rememberMe })
      navigate(redirectTo, { replace: true })
    } catch (err) {
      setError(err.message || 'Sign in failed. Check your credentials and try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthShell activeTab="signin">
      <div className="space-y-6">
        <div className="space-y-1.5">
          <h1 className="text-2xl font-bold tracking-tight text-[#252525]">Sign in to VeriLens</h1>
          <p className="text-xs text-[#777777] leading-relaxed">
            Welcome back. Access your verification dashboard, PDF vault, and saved X-Ray reports.
          </p>
        </div>

        {error && (
          <div className="flex items-start gap-2.5 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="signin-email" className="block text-xs font-semibold text-[#252525]">
              Email Address
            </label>
            <div className="relative group">
              <Mail className="w-4 h-4 text-[#777777] group-focus-within:text-[#E98242] transition-colors absolute left-3.5 top-3" />
              <input
                id="signin-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@organization.com"
                className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm transition-all focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label htmlFor="signin-password" className="block text-xs font-semibold text-[#252525]">
                Password
              </label>
              <Link to="/forgot-password" className="text-xs font-semibold text-[#E98242] hover:underline">
                Forgot password?
              </Link>
            </div>
            <div className="relative group">
              <Lock className="w-4 h-4 text-[#777777] group-focus-within:text-[#E98242] transition-colors absolute left-3.5 top-3" />
              <input
                id="signin-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="w-full pl-10 pr-10 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm transition-all focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
              />
              <button
                type="button"
                onClick={() => setShowPassword((s) => !s)}
                className="absolute right-3 top-2.5 text-[#777777] hover:text-[#252525]"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <label className="flex items-center gap-2.5 text-xs text-[#555555] cursor-pointer select-none pt-0.5">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="rounded border-[#ECE8E3] text-[#E98242] focus:ring-[#E98242]"
            />
            <span>Keep me signed in for 14 days on this browser</span>
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-3 px-4 rounded-xl bg-gradient-to-r from-[#E98242] to-[#F3A16F] text-white font-semibold text-sm hover:brightness-105 active:scale-[0.99] disabled:opacity-60 flex items-center justify-center gap-2 transition-all shadow-md shadow-[#E98242]/20"
          >
            {submitting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <ArrowRight className="w-4 h-4" />
            )}
            <span>{submitting ? 'Signing in...' : 'Sign In'}</span>
          </button>
        </form>

        <div className="pt-4 border-t border-[#ECE8E3] text-center text-xs text-[#777777]">
          New to VeriLens?{' '}
          <Link to="/signup" className="font-semibold text-[#E98242] hover:underline">
            Create an account
          </Link>
        </div>
      </div>
    </AuthShell>
  )
}
