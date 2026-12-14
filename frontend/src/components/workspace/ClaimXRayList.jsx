import { useState } from 'react'
import {
  Layers,
  Share2,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Wrench,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { getStatusMeta } from '../../utils/trustScore'

export default function ClaimXRayList({ analysis, selectedClaimId, onSelectClaim }) {
  const [expandAll, setExpandAll] = useState(false)
  const navigate = useNavigate()

  if (!analysis) return null
  const claims = analysis.sentences || []

  return (
    <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#ECE8E3]">
        <div className="flex items-center gap-2">
          <Layers className="w-4 h-4 text-[#E98242]" />
          <h2 className="font-bold text-base text-[#252525]">
            Claim X-Ray <span className="text-[#777777] font-medium">({claims.length} Atomic Claims)</span>
          </h2>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => navigate('/claims-graph')}
            className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-xl border border-[#ECE8E3] hover:border-[#E98242] text-[#252525] transition-colors"
          >
            <Share2 className="w-3.5 h-3.5 text-[#E98242]" />
            <span>View Claims Graph</span>
          </button>
          <button
            type="button"
            onClick={() => setExpandAll((e) => !e)}
            className="text-xs font-medium px-3 py-1.5 rounded-xl border border-[#ECE8E3] hover:border-[#E98242] text-[#252525] transition-colors"
          >
            {expandAll ? '− Collapse All' : '+ Expand All'}
          </button>
        </div>
      </div>

      <div className="mt-3 space-y-2">
        {claims.map((claim) => {
          const meta = getStatusMeta(claim.status)
          const isSelected = claim.id === selectedClaimId
          const showExpanded = expandAll || isSelected
          const StatusIcon =
            claim.status === 'verified'
              ? CheckCircle2
              : claim.status === 'hallucinated'
              ? XCircle
              : AlertTriangle

          return (
            <div
              key={claim.id}
              onClick={() => onSelectClaim(claim.id)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  onSelectClaim(claim.id)
                }
              }}
              className={`rounded-xl border p-3 cursor-pointer transition-all ${
                isSelected
                  ? 'border-[#E98242] bg-[#FFF4ED]/40 shadow-soft'
                  : 'border-[#ECE8E3] hover:border-[#F3A16F] bg-white'
              }`}
            >
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0 flex-1">
                  <span
                    className={`px-2 py-0.5 rounded-md text-xs font-bold border shrink-0 ${meta.pillClass}`}
                  >
                    C{claim.order}
                  </span>
                  <p className="text-sm text-[#252525] font-medium truncate">
                    {claim.current_text}
                  </p>
                </div>

                <div className="flex items-center gap-2.5 shrink-0">
                  {claim.is_healed && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FFF4ED] border border-[#E98242]/40 text-[#E98242] text-[11px] font-semibold">
                      <Wrench className="w-3 h-3" />
                      {claim.healed_reverified ? 'Healed & Verified' : 'Healed (Unreverified)'}
                    </span>
                  )}
                  <span
                    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border text-xs font-semibold ${meta.pillClass}`}
                  >
                    <StatusIcon className="w-3.5 h-3.5" />
                    {meta.label}
                  </span>
                  <span className="text-xs font-bold text-[#252525] w-9 text-right">
                    {claim.confidence}%
                  </span>
                  {showExpanded ? (
                    <ChevronUp className="w-4 h-4 text-[#777777]" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-[#777777]" />
                  )}
                </div>
              </div>

              {showExpanded && (
                <div className="mt-2.5 pt-2.5 border-t border-[#ECE8E3]/80 text-xs text-[#777777] space-y-1">
                  <div>
                    <strong className="text-[#252525]">Resolved Proposition:</strong> {claim.resolved_claim}
                  </div>
                  <div>
                    <strong className="text-[#252525]">Judge Rationale:</strong> {claim.verdict_rationale}
                  </div>
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
