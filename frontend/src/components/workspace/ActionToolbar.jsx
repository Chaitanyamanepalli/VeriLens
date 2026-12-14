import { Wand2, FileSearch, Share2, Activity, Download } from 'lucide-react'

export default function ActionToolbar({
  selectedClaim,
  onHealClick,
  onFocusTab,
  onOpenGraph,
  onExport,
  healing,
}) {
  const canHeal = Boolean(selectedClaim?.corrected_text)

  return (
    <div className="flex flex-wrap items-center gap-2.5 pt-1">
      <button
        type="button"
        onClick={onHealClick}
        disabled={!selectedClaim || healing}
        title={
          canHeal
            ? 'Apply grounded correction to the selected sentence'
            : 'Inspect or apply a grounded fix for this sentence'
        }
        className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#E98242] hover:bg-[#d87334] disabled:opacity-50 text-white text-xs sm:text-sm font-semibold shadow-sm transition-colors"
      >
        <Wand2 className="w-4 h-4" />
        <span>{healing ? 'Healing...' : 'Heal Sentence'}</span>
      </button>

      <button
        type="button"
        onClick={() => onFocusTab('evidence')}
        className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-[#ECE8E3] hover:border-[#E98242] text-[#252525] text-xs font-medium shadow-soft transition-colors"
      >
        <FileSearch className="w-4 h-4 text-[#777777]" />
        <span>View Sources</span>
      </button>

      <button
        type="button"
        onClick={onOpenGraph}
        className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-[#ECE8E3] hover:border-[#E98242] text-[#252525] text-xs font-medium shadow-soft transition-colors"
      >
        <Share2 className="w-4 h-4 text-[#777777]" />
        <span>Claim Relationships</span>
      </button>

      <button
        type="button"
        onClick={() => onFocusTab('timeline')}
        className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-[#ECE8E3] hover:border-[#E98242] text-[#252525] text-xs font-medium shadow-soft transition-colors"
      >
        <Activity className="w-4 h-4 text-[#777777]" />
        <span>Agent Trace</span>
      </button>

      <button
        type="button"
        onClick={onExport}
        className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-[#ECE8E3] hover:border-[#E98242] text-[#252525] text-xs font-medium shadow-soft transition-colors"
      >
        <Download className="w-4 h-4 text-[#777777]" />
        <span>Export Report</span>
      </button>
    </div>
  )
}
