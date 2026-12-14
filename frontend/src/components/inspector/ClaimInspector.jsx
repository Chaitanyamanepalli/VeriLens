import { useEffect, useRef, useState } from 'react'
import {
  Network,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileText,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Shield,
  Activity,
  GitBranch,
  ChevronDown,
  ChevronUp,
  Wand2,
  RotateCw,
} from 'lucide-react'
import { getQualityMeta, getStatusMeta } from '../../utils/trustScore'

export default function ClaimInspector({
  analysis,
  selectedClaim,
  onSelectClaim,
  activeTab,
  onChangeTab,
  onHealClaim,
  onReverifyClaim,
  onOpenPdfSource,
  healing,
  reverifying,
  timelineTrigger = 0,
}) {
  const [openCredibility, setOpenCredibility] = useState(true)
  const [openTimeline, setOpenTimeline] = useState(false)
  const [openRelations, setOpenRelations] = useState(false)
  const [customFix, setCustomFix] = useState('')
  const timelineRef = useRef(null)

  useEffect(() => {
    if (timelineTrigger > 0) {
      setOpenTimeline(true)
      timelineRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' })
    }
  }, [timelineTrigger])

  if (!analysis || !selectedClaim) {
    return (
      <aside className="bg-white border border-[#ECE8E3] rounded-2xl p-6 shadow-card text-center text-sm text-[#777777]">
        Select a claim from the AI Generated Answer or Claim X-Ray list to inspect evidence, agent critiques, and source credibility.
      </aside>
    )
  }

  const claims = analysis.sentences || []
  const idx = claims.findIndex((c) => c.id === selectedClaim.id)
  const prevClaim = idx > 0 ? claims[idx - 1] : null
  const nextClaim = idx >= 0 && idx < claims.length - 1 ? claims[idx + 1] : null

  const meta = getStatusMeta(selectedClaim.status)
  const StatusIcon =
    selectedClaim.status === 'verified'
      ? CheckCircle2
      : selectedClaim.status === 'hallucinated'
      ? XCircle
      : AlertTriangle

  const relatedEdges = (analysis.relationships || []).filter(
    (r) => r.source_claim_id === selectedClaim.id || r.target_claim_id === selectedClaim.id,
  )

  const effectiveTab = activeTab === 'timeline' ? 'agent' : activeTab

  return (
    <aside className="space-y-4">
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-4">
        {/* Header & Prev/Next */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Network className="w-4 h-4 text-[#E98242]" />
            <h2 className="font-bold text-base text-[#252525]">Claim Inspector</h2>
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              disabled={!prevClaim}
              onClick={() => prevClaim && onSelectClaim(prevClaim.id)}
              className="p-1.5 rounded-lg border border-[#ECE8E3] disabled:opacity-40 hover:border-[#E98242]"
              aria-label="Previous claim"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              type="button"
              disabled={!nextClaim}
              onClick={() => nextClaim && onSelectClaim(nextClaim.id)}
              className="p-1.5 rounded-lg border border-[#ECE8E3] disabled:opacity-40 hover:border-[#E98242]"
              aria-label="Next claim"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Selected Claim Summary Box */}
        <div className="bg-[#FAF9F7] border border-[#ECE8E3] rounded-xl p-3.5 space-y-2.5">
          <div className="flex items-start gap-2.5">
            <span className={`px-2 py-0.5 rounded-md text-xs font-bold border shrink-0 ${meta.pillClass}`}>
              C{selectedClaim.order}
            </span>
            <p className="text-sm font-medium text-[#252525] leading-snug">
              {selectedClaim.current_text}
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
            <div className="flex items-center gap-1.5">
              <span className="text-[#777777]">Status:</span>
              <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border font-semibold ${meta.pillClass}`}>
                <StatusIcon className="w-3 h-3" />
                {meta.label}
              </span>
            </div>
            <div className="text-[#777777]" title="Model-assisted evidence confidence estimate, not calibrated truth probability">
              Confidence: <strong className="text-[#252525]">{selectedClaim.confidence}%</strong>
            </div>
          </div>

          {selectedClaim.is_healed && !selectedClaim.healed_reverified && (
            <div className="text-[11px] bg-amber-50 border border-amber-200 text-amber-800 rounded-lg px-2.5 py-1.5 flex items-center justify-between gap-2">
              <span>Healed — not yet independently reverified.</span>
              <button
                type="button"
                disabled={reverifying}
                onClick={() => onReverifyClaim(selectedClaim.id)}
                className="font-semibold underline hover:text-amber-950 shrink-0"
              >
                {reverifying ? 'Reverifying...' : 'Reverify Now'}
              </button>
            </div>
          )}
        </div>

        {/* Inspector Tabs */}
        <div className="grid grid-cols-4 gap-1 bg-[#FAF9F7] p-1 rounded-xl border border-[#ECE8E3] text-xs font-medium">
          {[
            { id: 'evidence', label: 'Evidence' },
            { id: 'agent', label: 'Agent Views' },
            { id: 'sources', label: 'Sources' },
            { id: 'details', label: 'Details' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => onChangeTab(tab.id)}
              className={`py-1.5 px-2 rounded-lg transition-colors ${
                effectiveTab === tab.id
                  ? 'bg-[#E98242] text-white font-semibold shadow-sm'
                  : 'text-[#777777] hover:text-[#252525]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Tab Body */}
        {effectiveTab === 'evidence' && (
          <div className="space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-[#252525]">
                Top Evidence ({analysis.mode === 'pdf' ? 'PDF' : 'Web'})
              </span>
              <span className="text-[#777777]">{selectedClaim.sources?.length || 0} sources</span>
            </div>

            {selectedClaim.sources?.length ? (
              <div className="space-y-2.5">
                {selectedClaim.sources.map((src) => (
                  <div
                    key={src.id}
                    className="border border-[#ECE8E3] rounded-xl p-3 bg-white hover:border-[#F3A16F] transition-colors space-y-1.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-[#252525] truncate" title={src.title}>
                          {src.title}
                        </div>
                        {src.url ? (
                          <a
                            href={src.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-[11px] text-[#E98242] hover:underline truncate max-w-full"
                          >
                            <span className="truncate">{src.url}</span>
                            <ExternalLink className="w-3 h-3 shrink-0" />
                          </a>
                        ) : (
                          <button
                            type="button"
                            onClick={() => onOpenPdfSource(src)}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#E98242] hover:underline"
                          >
                            <FileText className="w-3 h-3" />
                            <span>Jump to Page {src.page_number} • Highlight Passage</span>
                          </button>
                        )}
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded-md border text-[10px] font-semibold capitalize shrink-0 ${getQualityMeta(
                          src.source_quality,
                        )}`}
                      >
                        {src.source_quality === 'document evidence' ? 'PDF' : src.source_quality}
                      </span>
                    </div>

                    <p className="text-xs text-[#777777] leading-relaxed line-clamp-3">
                      "{src.snippet}"
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-[#777777] bg-[#FAF9F7] border border-[#ECE8E3] rounded-xl p-3">
                No supporting or contradicting evidence was retrieved for this claim. Per VeriLens policy, missing evidence is marked Uncertain rather than Hallucinated.
              </div>
            )}
          </div>
        )}

        {effectiveTab === 'agent' && (
          <div className="space-y-3 text-xs">
            <div className="border border-emerald-200 bg-emerald-50/50 rounded-xl p-3 space-y-1">
              <div className="font-bold text-emerald-800">Defender Perspective</div>
              <p className="text-[#252525] leading-relaxed">{selectedClaim.defender_summary}</p>
            </div>
            <div className="border border-rose-200 bg-rose-50/50 rounded-xl p-3 space-y-1">
              <div className="font-bold text-rose-800">Skeptic Perspective</div>
              <p className="text-[#252525] leading-relaxed">{selectedClaim.skeptic_summary}</p>
            </div>
            <div className="border border-[#ECE8E3] bg-[#FAF9F7] rounded-xl p-3 space-y-1">
              <div className="font-bold text-[#252525]">Judge Verdict Rationale</div>
              <p className="text-[#777777] leading-relaxed">{selectedClaim.verdict_rationale}</p>
            </div>

            {selectedClaim.corrected_text ? (
              <div className="border border-[#E98242]/40 bg-[#FFF4ED] rounded-xl p-3 space-y-2">
                <div className="font-bold text-[#252525]">Grounded Correction Suggested</div>
                <p className="text-[#252525] leading-relaxed">{selectedClaim.corrected_text}</p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={healing}
                    onClick={() => onHealClaim(selectedClaim.id, selectedClaim.corrected_text)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#E98242] text-white font-semibold hover:bg-[#d87334] disabled:opacity-50"
                  >
                    <Wand2 className="w-3.5 h-3.5" />
                    <span>{healing ? 'Applying...' : 'Apply Verified Fix'}</span>
                  </button>
                  <button
                    type="button"
                    disabled={reverifying}
                    onClick={() => onReverifyClaim(selectedClaim.id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-[#ECE8E3] text-[#252525] font-medium hover:border-[#E98242]"
                  >
                    <RotateCw className={`w-3.5 h-3.5 ${reverifying ? 'animate-spin' : ''}`} />
                    <span>Reverify</span>
                  </button>
                </div>
              </div>
            ) : (
              <div className="border border-[#ECE8E3] rounded-xl p-3 space-y-2">
                <div className="font-semibold text-[#252525]">Manual Grounded Edit (Optional)</div>
                <input
                  type="text"
                  value={customFix}
                  onChange={(e) => setCustomFix(e.target.value)}
                  placeholder="Enter revised sentence to heal & reverify..."
                  className="w-full px-2.5 py-1.5 rounded-lg border border-[#ECE8E3] text-xs outline-none focus:border-[#E98242]"
                />
                <button
                  type="button"
                  disabled={!customFix.trim() || healing}
                  onClick={() => {
                    onHealClaim(selectedClaim.id, customFix.trim())
                    setCustomFix('')
                  }}
                  className="px-3 py-1.5 rounded-lg bg-[#252525] text-white font-medium disabled:opacity-40"
                >
                  Apply & Mark Healed
                </button>
              </div>
            )}
          </div>
        )}

        {effectiveTab === 'sources' && (
          <div className="space-y-2.5 text-xs">
            {selectedClaim.sources?.length ? (
              selectedClaim.sources.map((src) => (
                <div key={src.id} className="border border-[#ECE8E3] rounded-xl p-3 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-[#252525] truncate">{src.title}</span>
                    <span className={`px-2 py-0.5 rounded border text-[10px] font-semibold capitalize ${getQualityMeta(src.source_quality)}`}>
                      {src.source_quality}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {(src.source_signals || []).map((sig, i) => (
                      <span key={i} className="px-2 py-0.5 rounded-full bg-[#FAF9F7] border border-[#ECE8E3] text-[10px] text-[#777777]">
                        {sig}
                      </span>
                    ))}
                  </div>
                  {src.signal_details && (
                    <dl className="text-[11px] text-[#777777] space-y-0.5 pt-1">
                      {Object.entries(src.signal_details).map(([k, v]) => (
                        <div key={k}>
                          <strong className="text-[#252525] capitalize">{k.replace('_', ' ')}:</strong> {v}
                        </div>
                      ))}
                    </dl>
                  )}
                </div>
              ))
            ) : (
              <p className="text-[#777777]">No sources available for credibility breakdown.</p>
            )}
          </div>
        )}

        {effectiveTab === 'details' && (
          <div className="space-y-2.5 text-xs">
            <div className="border border-[#ECE8E3] rounded-xl p-3 space-y-1.5">
              <div><strong className="text-[#252525]">Claim ID:</strong> {selectedClaim.id}</div>
              <div><strong className="text-[#252525]">Original Sentence:</strong> {selectedClaim.original_text}</div>
              <div><strong className="text-[#252525]">Resolved Claim:</strong> {selectedClaim.resolved_claim}</div>
              <div><strong className="text-[#252525]">Current Text:</strong> {selectedClaim.current_text}</div>
              <div><strong className="text-[#252525]">Relationship:</strong> {selectedClaim.evidence_relationship}</div>
              <div><strong className="text-[#252525]">Duration:</strong> {selectedClaim.duration_ms} ms</div>
              {selectedClaim.missing_context_notes && (
                <div><strong className="text-[#252525]">Missing Context:</strong> {selectedClaim.missing_context_notes}</div>
              )}
              {selectedClaim.verification_error && (
                <div className="text-rose-700">
                  <strong>Partial Error:</strong> {selectedClaim.verification_error.message}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Collapsible Accordion: Source Credibility Analysis */}
      <div className="bg-white border border-[#ECE8E3] rounded-2xl shadow-soft overflow-hidden">
        <button
          type="button"
          onClick={() => setOpenCredibility((o) => !o)}
          className="w-full flex items-center justify-between px-4 py-3 text-xs font-bold text-[#252525]"
        >
          <span className="flex items-center gap-2">
            <Shield className="w-4 h-4 text-[#E98242]" />
            Source Credibility Analysis
          </span>
          {openCredibility ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
        {openCredibility && (
          <div className="px-4 pb-3.5 grid grid-cols-3 gap-2">
            {(selectedClaim.sources || []).slice(0, 3).map((src) => (
              <div key={src.id} className="border border-[#ECE8E3] rounded-xl p-2 text-center bg-[#FAF9F7]">
                <div className="text-[11px] font-semibold text-[#252525] truncate" title={src.publisher || src.title}>
                  {src.publisher || src.title}
                </div>
                <div className="text-[10px] text-[#E98242] font-bold uppercase mt-0.5">
                  {src.source_quality === 'document evidence' ? 'PDF' : src.source_quality}
                </div>
              </div>
            ))}
            {(!selectedClaim.sources || selectedClaim.sources.length === 0) && (
              <div className="col-span-3 text-xs text-[#777777]">No retrieved sources to score.</div>
            )}
          </div>
        )}
      </div>

      {/* Collapsible Accordion: Agent Execution Timeline */}
      <div ref={timelineRef} className="bg-white border border-[#ECE8E3] rounded-2xl shadow-soft overflow-hidden">
        <button
          type="button"
          onClick={() => setOpenTimeline((o) => !o)}
          className="w-full flex items-center justify-between px-4 py-3 text-xs font-bold text-[#252525]"
        >
          <span className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-[#E98242]" />
            Agent Execution (Timeline)
          </span>
          {openTimeline ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
        {openTimeline && (
          <div className="px-4 pb-3.5 space-y-2 max-h-56 overflow-y-auto text-[11px]">
            {(analysis.agent_events || []).map((ev) => (
              <div key={ev.id} className="flex items-start justify-between gap-2 border-l-2 border-[#E98242] pl-2.5">
                <div>
                  <span className="font-semibold text-[#252525] capitalize">{ev.role.replace('_', ' ')}</span>
                  <span className="text-[#777777]"> — {ev.summary}</span>
                </div>
                <span className="text-[#777777] shrink-0">{ev.duration_ms}ms</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Collapsible Accordion: Related Claims & Dependencies */}
      <div className="bg-white border border-[#ECE8E3] rounded-2xl shadow-soft overflow-hidden">
        <button
          type="button"
          onClick={() => setOpenRelations((o) => !o)}
          className="w-full flex items-center justify-between px-4 py-3 text-xs font-bold text-[#252525]"
        >
          <span className="flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-[#E98242]" />
            Related Claims & Dependencies ({relatedEdges.length})
          </span>
          {openRelations ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
        {openRelations && (
          <div className="px-4 pb-3.5 space-y-2 text-xs">
            {relatedEdges.length ? (
              relatedEdges.map((edge) => (
                <div key={edge.id} className="border border-[#ECE8E3] rounded-xl p-2.5 bg-[#FAF9F7]">
                  <div className="font-semibold text-[#E98242] uppercase text-[10px]">{edge.type.replace('_', ' ')}</div>
                  <div className="text-[#252525] mt-0.5">{edge.explanation}</div>
                </div>
              ))
            ) : (
              <p className="text-[#777777]">No cross-claim dependencies or contradictions detected for this claim.</p>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
