import { useState } from 'react'
import { ShieldCheck, Info } from 'lucide-react'
import { getReliabilityLabel } from '../../utils/trustScore'

export default function TrustMeter({ analysis }) {
  const [showInfo, setShowInfo] = useState(false)
  if (!analysis) return null

  const score = Math.max(0, Math.min(100, Number(analysis.overall_trust_score ?? 0)))
  const reliability = getReliabilityLabel(score)

  // Semi-circle SVG arc calculation
  const radius = 64
  const circumference = Math.PI * radius
  const dashOffset = circumference - (score / 100) * circumference

  return (
    <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card flex flex-col justify-between relative">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-[#E98242]" />
          <h2 className="font-bold text-base text-[#252525]">Trust Meter</h2>
        </div>
        <button
          type="button"
          onClick={() => setShowInfo((s) => !s)}
          className="p-1 text-[#777777] hover:text-[#252525] rounded-full"
          aria-label="Explain evidence support score"
        >
          <Info className="w-4 h-4" />
        </button>
      </div>

      {showInfo && (
        <div className="absolute right-4 top-12 z-20 w-64 bg-[#202124] text-white text-[11px] rounded-xl p-3 shadow-lg leading-relaxed">
          <strong>Evidence Support Score</strong> is computed from verified/uncertain/hallucinated verdicts and their evidence confidence estimates. It measures evidence support, not absolute truth probability.
        </div>
      )}

      {/* Semi-Circular Gauge */}
      <div className="flex flex-col items-center my-2">
        <div className="relative w-44 h-24 flex items-end justify-center">
          <svg viewBox="0 0 160 90" className="w-full h-full overflow-visible">
            <defs>
              <linearGradient id="trustArcGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#E98242" />
                <stop offset="55%" stopColor="#F3A16F" />
                <stop offset="100%" stopColor="#16A34A" />
              </linearGradient>
            </defs>
            <path
              d="M 16 80 A 64 64 0 0 1 144 80"
              fill="none"
              stroke="#ECE8E3"
              strokeWidth="12"
              strokeLinecap="round"
            />
            <path
              d="M 16 80 A 64 64 0 0 1 144 80"
              fill="none"
              stroke="url(#trustArcGrad)"
              strokeWidth="12"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              style={{ transition: 'stroke-dashoffset 0.5s ease' }}
            />
          </svg>
          <div className="absolute bottom-1 text-center">
            <div className="text-3xl font-extrabold text-[#252525] leading-none">
              {Math.round(score)}%
            </div>
            <div className="text-[11px] text-[#777777] mt-1">Evidence Support</div>
          </div>
        </div>
      </div>

      <div className="flex flex-col items-center gap-1.5">
        <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-xs font-semibold ${reliability.color}`}>
          <ShieldCheck className="w-3.5 h-3.5" />
          {reliability.text}
        </span>
        <span className="text-[11px] text-[#777777]">
          Completed in {(analysis.total_duration_ms / 1000).toFixed(2)}s
        </span>
      </div>
    </div>
  )
}
