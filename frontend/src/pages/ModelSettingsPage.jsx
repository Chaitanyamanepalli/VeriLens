import { Settings, CheckCircle2, AlertTriangle, Server } from 'lucide-react'

export default function ModelSettingsPage({ providersStatus, readiness, onRefresh }) {
  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
            <Settings className="w-6 h-6 text-[#E98242]" />
            Model & Provider Settings
          </h1>
          <p className="text-sm text-[#777777] mt-1">
            Zero-cost-first routing status. API keys are kept exclusively in backend environment variables (<code className="bg-white px-1.5 py-0.5 rounded border border-[#ECE8E3]">backend/.env</code>).
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="px-4 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334]"
        >
          Refresh Status
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {(providersStatus?.providers || []).map((p) => (
          <div key={p.id} className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-bold text-sm text-[#252525]">
                <Server className="w-4 h-4 text-[#E98242]" />
                <span>{p.name}</span>
              </div>
              {p.available ? (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Ready
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-700 bg-amber-50 px-2.5 py-0.5 rounded-full border border-amber-200">
                  <AlertTriangle className="w-3.5 h-3.5" /> Inactive
                </span>
              )}
            </div>
            <p className="text-xs text-[#777777]">{p.notes}</p>
            <div className="space-y-1">
              <div className="text-[11px] font-semibold text-[#252525]">Configured Models:</div>
              <div className="flex flex-wrap gap-1.5">
                {p.models.map((m) => (
                  <span key={m} className="px-2 py-0.5 rounded-lg bg-[#FAF9F7] border border-[#ECE8E3] text-[11px] font-mono">
                    {m}
                  </span>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-soft text-xs space-y-2">
        <div className="font-bold text-sm text-[#252525]">Search & Fallback Configuration</div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-[#777777]">
          <div>Default Provider: <strong className="text-[#252525]">{providersStatus?.default_provider}</strong></div>
          <div>Local Ollama Fallback: <strong className="text-[#252525]">{providersStatus?.allow_local_fallback ? 'Enabled' : 'Disabled'}</strong></div>
          <div>Tavily Live Web Search: <strong className="text-[#252525]">{readiness?.tavily_configured ? 'Configured' : 'Not Configured'}</strong></div>
        </div>
      </div>
    </div>
  )
}
