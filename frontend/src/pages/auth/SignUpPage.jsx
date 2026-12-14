import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, Eye, EyeOff, Loader2, AlertCircle, User, Mail, Lock, ArrowRight } from 'lucide-react'
import AuthShell from '../../components/auth/AuthShell'
import { useAuth } from '../../context/AuthContext'

function evaluatePasswordStrength(pw) {
  const checks = {
    length: pw.length >= 8,
    mixedCase: /[A-Z]/.test(pw) && /[a-z]/.test(pw),
    number: /\d/.test(pw),
  }
  let score = 0
  if (checks.length) score += 1
  if (pw.length >= 12) score += 1
  if (checks.mixedCase) score += 1
  if (checks.number) score += 1
  if (/[^A-Za-z0-9]/.test(pw)) score += 1

  let meta
  if (score <= 1) meta = { label: 'Weak', color: 'bg-red-500', textClass: 'text-red-600', width: 'w-1/4' }
  else if (score === 2) meta = { label: 'Fair', color: 'bg-amber-500', textClass: 'text-amber-600', width: 'w-2/4' }
  else if (score <= 4) meta = { label: 'Good', color: 'bg-emerald-500', textClass: 'text-emerald-600', width: 'w-3/4' }
  else meta = { label: 'Strong', color: 'bg-emerald-600', textClass: 'text-emerald-700', width: 'w-full' }

  return { ...meta, checks }
}

export default function SignUpPage() {
  const { register } = useAuth()
  const navigate = useNavigate()

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [acceptTerms, setAcceptTerms] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  const strength = useMemo(() => evaluatePasswordStrength(password), [password])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.')
      return
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters with uppercase, lowercase, and a digit.')
      return
    }
    if (password !== confirmPassword) {
      setError('Password and confirmation password do not match.')
      return
    }
    if (!acceptTerms) {
      setError('Please accept the Terms of Service and Privacy Policy to continue.')
      return
    }

    setSubmitting(true)
    try {
      const res = await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        confirm_password: confirmPassword,
        accept_terms: acceptTerms,
      })
      if (res?.dev_verification_token) {
        navigate(`/verify-email?token=${encodeURIComponent(res.dev_verification_token)}&justSignedUp=1`, {
          replace: true,
        })
      } else {
        navigate('/dashboard', { replace: true })
      }
    } catch (err) {
      setError(err.message || 'Unable to create account.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthShell activeTab="signup">
      <div className="space-y-5">
        <div className="space-y-1.5">
          <h1 className="text-2xl font-bold tracking-tight text-[#252525]">Create your account</h1>
          <p className="text-xs text-[#777777] leading-relaxed">
            Set up your private VeriLens workspace in seconds with zero-cost local or free-tier AI models.
          </p>
        </div>

        {error && (
          <div className="flex items-start gap-2.5 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          <div className="space-y-1.5">
            <label htmlFor="signup-name" className="block text-xs font-semibold text-[#252525]">
              Full Name
            </label>
            <div className="relative group">
              <User className="w-4 h-4 text-[#777777] group-focus-within:text-[#E98242] transition-colors absolute left-3.5 top-3" />
              <input
                id="signup-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Morgan"
                className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm transition-all focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="signup-email" className="block text-xs font-semibold text-[#252525]">
              Email Address
            </label>
            <div className="relative group">
              <Mail className="w-4 h-4 text-[#777777] group-focus-within:text-[#E98242] transition-colors absolute left-3.5 top-3" />
              <input
                id="signup-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="alex@organization.com"
                className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm transition-all focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="signup-password" className="block text-xs font-semibold text-[#252525]">
              Password
            </label>
            <div className="relative group">
              <Lock className="w-4 h-4 text-[#777777] group-focus-within:text-[#E98242] transition-colors absolute left-3.5 top-3" />
              <input
                id="signup-password"
                type={showPassword ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Min 8 chars, upper/lower/number"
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
            {password ? (
              <div className="rounded-xl bg-[#FAF9F7] border border-[#ECE8E3] p-2.5 space-y-2 mt-1.5">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-[#777777]">Strength: <strong className={strength.textClass}>{strength.label}</strong></span>
                  <div className="w-28 h-1.5 rounded-full bg-[#ECE8E3] overflow-hidden">
                    <div className={`h-full ${strength.color} ${strength.width} transition-all duration-300`} />
                  </div>
                </div>
                <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px]">
                  {[
                    ['length', '8+ characters'],
                    ['mixedCase', 'Upper & lowercase'],
                    ['number', 'Contains number'],
                  ].map(([key, label]) => (
                    <span
                      key={key}
                      className={`inline-flex items-center gap-1 ${
                        strength.checks[key] ? 'text-emerald-700 font-medium' : 'text-[#777777]'
                      }`}
                    >
                      <Check className="w-3 h-3" />
                      {label}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label htmlFor="signup-confirm" className="block text-xs font-semibold text-[#252525]">
              Confirm Password
            </label>
            <div className="relative group">
              <Lock className="w-4 h-4 text-[#777777] group-focus-within:text-[#E98242] transition-colors absolute left-3.5 top-3" />
              <input
                id="signup-confirm"
                type={showPassword ? 'text' : 'password'}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] text-sm transition-all focus:outline-none focus:border-[#E98242] focus:bg-white focus:ring-4 focus:ring-[#E98242]/10"
              />
            </div>
          </div>

          <label className="flex items-start gap-2.5 text-xs text-[#555555] cursor-pointer pt-1">
            <input
              type="checkbox"
              checked={acceptTerms}
              onChange={(e) => setAcceptTerms(e.target.checked)}
              className="mt-0.5 rounded border-[#ECE8E3] text-[#E98242] focus:ring-[#E98242]"
            />
            <span className="leading-relaxed">
              I accept the Terms of Service &amp; Privacy Policy and understand analyses are stored privately under my account.
            </span>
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
            <span>{submitting ? 'Creating Account...' : 'Create Account'}</span>
          </button>
        </form>

        <div className="pt-3 border-t border-[#ECE8E3] text-center text-xs text-[#777777]">
          Already have an account?{' '}
          <Link to="/signin" className="font-semibold text-[#E98242] hover:underline">
            Sign in
          </Link>
        </div>
      </div>
    </AuthShell>
  )
}
