import { Link } from 'react-router-dom'
import {
  ShieldCheck,
  AlertTriangle,
  XCircle,
  Sparkles,
  FileText,
  Cpu,
  Wand2,
} from 'lucide-react'
import BrandLogo from '../common/BrandLogo'

const PREVIEW_CLAIMS = [
  {
    id: 'C1',
    text: 'Chandrayaan-3 achieved a lunar south pole soft landing on August 23, 2023.',
    badge: 'Verified · 98%',
    Icon: ShieldCheck,
    rowClass: 'border-emerald-500/30 bg-emerald-500/10',
    badgeClass: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30',
  },
  {
    id: 'C2',
    text: 'Spectral readings suggested traces of water ice in permanently shadowed craters.',
    badge: 'Uncertain · 74%',
    Icon: AlertTriangle,
    rowClass: 'border-amber-500/30 bg-amber-500/10',
    badgeClass: 'bg-amber-500/20 text-amber-200 border-amber-500/30',
  },
  {
    id: 'C3',
    text: 'India was the second nation in history to soft-land on the Moon.',
    badge: 'Contradicted · 62%',
    Icon: XCircle,
    rowClass: 'border-rose-500/35 bg-rose-500/10',
    badgeClass: 'bg-rose-500/20 text-rose-200 border-rose-500/30',
    healed: true,
  },
]

export default function AuthShell({ activeTab = 'signin', showTabs = true, children }) {
  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-[#FAF9F7] text-[#252525]">
      {/* Left Brand & Live X-Ray Showcase */}
      <aside className="hidden lg:flex lg:col-span-6 xl:col-span-7 bg-[#202124] text-white relative overflow-hidden flex-col justify-between p-10 xl:p-14">
        {/* Atmospheric glows */}
        <div className="pointer-events-none absolute -top-24 -left-24 w-96 h-96 rounded-full bg-[#E98242]/20 blur-3xl" />
        <div className="pointer-events-none absolute bottom-16 right-0 w-80 h-80 rounded-full bg-[#F3A16F]/15 blur-3xl" />

        {/* Brand Header */}
        <div className="relative z-10 flex items-center justify-between">
          <BrandLogo size="lg" showText />

          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/5 border border-white/10 text-[11px] font-medium text-[#F3A16F]">
            <Sparkles className="w-3.5 h-3.5" />
            Multi-Agent X-Ray Engine
          </span>
        </div>

        {/* Hero Copy + Miniature X-Ray Preview Card */}
        <div className="relative z-10 my-auto py-8 space-y-6 max-w-xl">
          <div className="space-y-3">
            <h2 className="text-3xl xl:text-4xl font-bold tracking-tight leading-tight">
              AI Answers, <span className="text-[#F3A16F]">Fact-Checked</span> Claim by Claim.
            </h2>
            <p className="text-sm text-neutral-300 leading-relaxed">
              Decompose LLM drafts into atomic claims, retrieve live web or private PDF passages, debate with Defender &amp; Skeptic agents, and heal hallucinations in one click.
            </p>
          </div>

          <div className="rounded-3xl bg-white/[0.04] backdrop-blur-md border border-white/10 p-5 shadow-2xl space-y-3.5">
            <div className="flex items-center justify-between pb-2.5 border-b border-white/10">
              <div className="flex items-center gap-2 text-xs font-semibold text-neutral-200">
                <span className="w-2 h-2 rounded-full bg-[#E98242]" />
                Sample Verification X-Ray
              </div>
              <span className="px-2.5 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-[11px] font-semibold">
                Trust Score: 86%
              </span>
            </div>

            <div className="space-y-2.5">
              {PREVIEW_CLAIMS.map((c) => {
                const Icon = c.Icon
                return (
                  <div
                    key={c.id}
                    className={`rounded-2xl border px-3.5 py-2.5 flex items-start justify-between gap-3 ${c.rowClass}`}
                  >
                    <div className="flex items-start gap-2.5 min-w-0">
                      <span className="text-[11px] font-bold px-1.5 py-0.5 rounded bg-white/10 text-neutral-200 shrink-0 mt-0.5">
                        {c.id}
                      </span>
                      <p className="text-xs text-neutral-100 leading-relaxed">{c.text}</p>
                    </div>
                    <div className="flex flex-col items-end gap-1.5 shrink-0">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-semibold whitespace-nowrap ${c.badgeClass}`}
                      >
                        <Icon className="w-3 h-3" />
                        {c.badge}
                      </span>
                      {c.healed && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#E98242] text-white text-[10px] font-semibold">
                          <Wand2 className="w-2.5 h-2.5" /> Heal Fix Ready
                        </span>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>

            <div className="pt-1 flex flex-wrap items-center gap-2 text-[11px] text-neutral-400">
              <span className="px-2 py-0.5 rounded-md bg-white/5 border border-white/10">1. Atomic Split</span>
              <span>&rarr;</span>
              <span className="px-2 py-0.5 rounded-md bg-white/5 border border-white/10">2. Evidence Retrieval</span>
              <span>&rarr;</span>
              <span className="px-2 py-0.5 rounded-md bg-white/5 border border-white/10">3. Defender vs Skeptic</span>
              <span>&rarr;</span>
              <span className="px-2 py-0.5 rounded-md bg-white/5 border border-white/10">4. Judge Verdict</span>
            </div>
          </div>
        </div>

        {/* Bottom Feature Highlights */}
        <div className="relative z-10 grid grid-cols-3 gap-4 pt-4 border-t border-white/10 text-xs">
          <div className="flex items-start gap-2.5">
            <Cpu className="w-4 h-4 text-[#F3A16F] shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-white">Local + Cloud AI</div>
              <div className="text-neutral-400 text-[11px] mt-0.5">Ollama zero-cost &amp; Groq fallback</div>
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <FileText className="w-4 h-4 text-[#F3A16F] shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-white">Isolated PDF Vault</div>
              <div className="text-neutral-400 text-[11px] mt-0.5">Page-aware citation highlights</div>
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="w-4 h-4 text-[#F3A16F] shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-white">Private Workspaces</div>
              <div className="text-neutral-400 text-[11px] mt-0.5">Argon2id &amp; isolated history</div>
            </div>
          </div>
        </div>

        {/* Subtle Dusk Horizon Accent matching Sidebar */}
        <svg
          viewBox="0 0 800 110"
          className="pointer-events-none absolute bottom-0 left-0 w-full h-24 opacity-35"
          preserveAspectRatio="none"
        >
          <path d="M0 90 Q240 45 500 84 T800 68 L800 110 L0 110 Z" fill="#C9642A" fillOpacity="0.45" />
          <path d="M0 100 Q340 72 800 92 L800 110 L0 110 Z" fill="#E98242" fillOpacity="0.55" />
        </svg>
      </aside>

      {/* Right Auth Form Column */}
      <main className="lg:col-span-6 xl:col-span-5 flex flex-col justify-center items-center px-5 sm:px-8 py-10 relative">
        <div className="w-full max-w-md space-y-6">
          {/* Mobile Brand Header */}
          <div className="flex lg:hidden items-center justify-center">
            <BrandLogo size="lg" showText darkText />
          </div>

          {showTabs && (
            <div className="grid grid-cols-2 p-1 rounded-2xl bg-white border border-[#ECE8E3] shadow-soft text-xs font-semibold">
              <Link
                to="/signin"
                className={`text-center py-2.5 rounded-xl transition-all ${
                  activeTab === 'signin'
                    ? 'bg-[#202124] text-white shadow-sm'
                    : 'text-[#777777] hover:text-[#252525]'
                }`}
              >
                Sign In
              </Link>
              <Link
                to="/signup"
                className={`text-center py-2.5 rounded-xl transition-all ${
                  activeTab === 'signup'
                    ? 'bg-[#E98242] text-white shadow-sm'
                    : 'text-[#777777] hover:text-[#252525]'
                }`}
              >
                Create Account
              </Link>
            </div>
          )}

          <div className="bg-white border border-[#ECE8E3] rounded-3xl p-7 sm:p-8 shadow-card">
            {children}
          </div>

          <p className="text-center text-[11px] text-[#777777]">
            VeriLens evaluates retrieved evidence transparently and never trains on your private PDFs.
          </p>
        </div>
      </main>
    </div>
  )
}
