import { CheckCircle2, Loader2, Clock, AlertCircle } from 'lucide-react'

const STAGES = [
  { id: 'generating_draft', label: 'Draft Answer' },
  { id: 'splitting_claims', label: 'Atomic Split' },
  { id: 'resolving_context', label: 'Pronoun Context' },
  { id: 'retrieval', label: 'Evidence Retrieval' },
  { id: 'critique', label: 'Defender & Skeptic' },
  { id: 'judging', label: 'Judge Verdict' },
  { id: 'assembling_results', label: 'Assembly' },
]

export default function ProgressTimeline({ liveEvents = [], loading, error = null }) {
  if (!loading && liveEvents.length === 0) return null

  const completedStages = new Set(
    liveEvents
      .filter((e) => e.status === 'completed' || e.status === 'skipped')
      .map((e) => e.stage),
  )
  const latestEvent = liveEvents[liveEvents.length - 1]
  const failed = !loading && Boolean(error)

  return (
    <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold text-[#252525]">
          {loading ? (
            <Loader2 className="w-4 h-4 text-[#E98242] animate-spin" />
          ) : failed ? (
            <AlertCircle className="w-4 h-4 text-rose-600" />
          ) : (
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          )}
          <span>
            {loading
              ? 'Live Agent Execution Progress'
              : failed
              ? 'Verification Pipeline Interrupted'
              : 'Verification Pipeline Completed'}
          </span>
        </div>
        {latestEvent && (
          <span className="text-xs text-[#777777] truncate max-w-md">{latestEvent.summary}</span>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
        {STAGES.map((stage) => {
          const done = completedStages.has(stage.id)
          const active = loading && latestEvent?.stage === stage.id && !done
          return (
            <div
              key={stage.id}
              className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-[11px] font-medium ${
                done
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                  : active
                  ? 'bg-[#FFF4ED] border-[#E98242] text-[#E98242]'
                  : 'bg-[#FAF9F7] border-[#ECE8E3] text-[#777777]'
              }`}
            >
              {done ? (
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
              ) : active ? (
                <Loader2 className="w-3.5 h-3.5 shrink-0 animate-spin" />
              ) : (
                <Clock className="w-3.5 h-3.5 shrink-0 opacity-60" />
              )}
              <span className="truncate">{stage.label}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
