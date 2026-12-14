import { useEffect, useState } from 'react'
import { Server, Activity, Loader2, ShieldCheck } from 'lucide-react'
import { getAdminMonitoring } from '../../api/endpoints'

export default function AdminMonitoringPage() {
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)

  useEffect(() => {
    getAdminMonitoring()
      .then(setData)
      .catch((e) => setErr(e.message || 'Failed to load monitoring'))
  }, [])

  if (err) {
    return <div className="bg-red-50 border border-red-200 rounded-2xl p-6 text-sm text-red-700">{err}</div>
  }
  if (!data) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 flex items-center gap-2 text-sm text-[#777777]">
        <Loader2 className="w-4 h-4 animate-spin text-[#E98242]" />
        Loading system monitoring...
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <Server className="w-6 h-6 text-[#E98242]" />
          System Monitoring & Audit Logs
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Health telemetry for backend services, AI inference providers, and administrative audit events.
        </p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-[#777777]">Backend API</div>
          <div className="text-lg font-bold text-emerald-700 mt-1 uppercase">{data.backend_status}</div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-[#777777]">SQLite Database</div>
          <div className="text-lg font-bold text-emerald-700 mt-1 uppercase">{data.database_status}</div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-[#777777]">Ollama Runtime</div>
          <div className={`text-lg font-bold mt-1 ${data.ollama_reachable ? 'text-emerald-700' : 'text-amber-700'}`}>
            {data.ollama_reachable ? 'Online' : 'Offline'}
          </div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-[#777777]">Failed Analyses</div>
          <div className="text-lg font-bold text-[#252525] mt-1">{data.failed_analyses}</div>
        </div>
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
          <div className="text-[#777777]">Partial Claim Errors</div>
          <div className="text-lg font-bold text-[#252525] mt-1">{data.partial_claim_errors}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3 text-xs">
          <div className="font-bold text-sm flex items-center gap-2">
            <Activity className="w-4 h-4 text-[#E98242]" />
            Provider Usage & Local Models
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(data.ollama_models || []).map((m) => (
              <span key={m} className="px-2 py-0.5 rounded-lg bg-[#FAF9F7] border border-[#ECE8E3] font-mono">
                {m}
              </span>
            ))}
          </div>
          <div className="divide-y divide-[#ECE8E3]">
            {Object.entries(data.provider_usage || {}).map(([k, v]) => (
              <div key={k} className="py-2 flex justify-between">
                <span className="font-mono">{k}</span>
                <strong>{v} analyses</strong>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3 text-xs">
          <div className="font-bold text-sm flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-[#E98242]" />
            Recent Security Audit Trail
          </div>
          <div className="max-h-72 overflow-y-auto divide-y divide-[#ECE8E3]">
            {(data.recent_audit_logs || []).map((log) => (
              <div key={log.id} className="py-2 flex items-center justify-between gap-3">
                <div>
                  <div className="font-semibold text-[#252525]">{log.action}</div>
                  <div className="text-[11px] text-[#777777]">
                    {log.resource_type || 'system'} {log.ip_address ? `• ${log.ip_address}` : ''}
                  </div>
                </div>
                <span className="text-[11px] text-[#777777] whitespace-nowrap">
                  {new Date(log.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
