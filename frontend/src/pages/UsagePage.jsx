import { useEffect, useState } from 'react'
import { Gauge, AlertTriangle, Loader2, Cpu } from 'lucide-react'
import { getUsageSummary } from '../api/endpoints'

export default function UsagePage() {
  const [usage, setUsage] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getUsageSummary()
      .then(setUsage)
      .finally(() => setLoading(false))
  }, [])

  if (loading || !usage) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 flex items-center gap-2 text-sm text-[#777777]">
        <Loader2 className="w-4 h-4 animate-spin text-[#E98242]" />
        Loading usage & quotas...
      </div>
    )
  }

  const storageMb = (usage.pdf_storage_bytes / (1024 * 1024)).toFixed(2)
  const limits = usage.limits

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <Gauge className="w-6 h-6 text-[#E98242]" />
          Usage & Free-Tier Limits
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Transparent usage tracking for analyses, PDFs, storage, and AI providers. Local Ollama inference carries zero API fee.
        </p>
      </div>

      {usage.warnings?.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 space-y-1 text-xs text-amber-900">
          {usage.warnings.map((w) => (
            <div key={w} className="flex items-center gap-2 font-medium">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-xs text-[#777777]">Daily Analyses</div>
          <div className="text-xl font-bold mt-1">
            {usage.daily_analyses} / {limits.daily_analyses_limit}
          </div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-xs text-[#777777]">Monthly Analyses</div>
          <div className="text-xl font-bold mt-1">
            {usage.monthly_analyses} / {limits.monthly_analyses_limit}
          </div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-xs text-[#777777]">Total Analyses</div>
          <div className="text-xl font-bold mt-1">{usage.total_analyses}</div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-xs text-[#777777]">Uploaded PDFs</div>
          <div className="text-xl font-bold mt-1">
            {usage.total_pdfs} / {limits.max_pdfs}
          </div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-xs text-[#777777]">PDF Storage</div>
          <div className="text-xl font-bold mt-1">
            {storageMb} / {limits.max_storage_mb} MB
          </div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-xs text-[#777777]">Failed Analyses</div>
          <div className="text-xl font-bold mt-1">{usage.failed_analyses}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <Cpu className="w-4 h-4 text-[#E98242]" />
            Provider Usage Breakdown
          </h2>
          {Object.keys(usage.provider_usage || {}).length === 0 ? (
            <div className="text-xs text-[#777777]">No provider usage logged yet.</div>
          ) : (
            <div className="space-y-2 text-xs">
              {Object.entries(usage.provider_usage).map(([prov, cnt]) => (
                <div key={prov} className="flex items-center justify-between py-1.5 border-b border-[#ECE8E3]">
                  <span className="font-mono font-medium">{prov}</span>
                  <span className="font-bold">{cnt} runs</span>
                </div>
              ))}
            </div>
          )}
          <div className="text-[11px] text-[#777777] pt-1">
            Quota Enforcement Mode: <strong>{limits.enforce_limits ? 'Strict (429 on limit)' : 'Advisory Monitoring'}</strong>
          </div>
        </div>

        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
          <h2 className="text-sm font-bold">Recent Usage Events</h2>
          {usage.history?.length === 0 ? (
            <div className="text-xs text-[#777777]">No recent usage events recorded yet.</div>
          ) : (
            <div className="max-h-64 overflow-y-auto divide-y divide-[#ECE8E3] text-xs">
              {usage.history.map((h) => (
                <div key={h.id} className="py-2 flex items-center justify-between">
                  <div>
                    <span className="font-semibold uppercase">{h.event_type}</span>{' '}
                    {h.provider ? <span className="text-[#777777]">({h.provider}/{h.model})</span> : null}
                    <div className="text-[11px] text-[#777777]">
                      {new Date(h.created_at).toLocaleString()}
                    </div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                      h.status === 'failed'
                        ? 'bg-red-50 text-red-700'
                        : 'bg-emerald-50 text-emerald-700'
                    }`}
                  >
                    {h.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
