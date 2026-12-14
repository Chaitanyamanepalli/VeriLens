import { useEffect, useState } from 'react'
import { ShieldAlert, Users, Activity, FileText, HardDrive, Server, Loader2 } from 'lucide-react'
import { getAdminOverview } from '../../api/endpoints'

export default function AdminOverviewPage() {
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)

  useEffect(() => {
    getAdminOverview()
      .then(setData)
      .catch((e) => setErr(e.message || 'Failed to load admin overview'))
  }, [])

  if (err) {
    return <div className="bg-red-50 border border-red-200 rounded-2xl p-6 text-sm text-red-700">{err}</div>
  }
  if (!data) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 flex items-center gap-2 text-sm text-[#777777]">
        <Loader2 className="w-4 h-4 animate-spin text-[#E98242]" />
        Loading platform overview...
      </div>
    )
  }

  const cards = [
    { label: 'Total Users', value: data.total_users, icon: Users },
    { label: 'Active Users', value: data.active_users, icon: Users },
    { label: 'Total Analyses', value: data.total_analyses, icon: Activity },
    { label: 'Total Claims Checked', value: data.total_claims_checked, icon: ShieldAlert },
    { label: 'Total PDFs Uploaded', value: data.total_pdfs_uploaded, icon: FileText },
    { label: 'Failed Analyses', value: data.failed_analyses, icon: Activity },
    { label: 'Storage Consumed', value: `${(data.total_storage_bytes / (1024 * 1024)).toFixed(2)} MB`, icon: HardDrive },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <ShieldAlert className="w-6 h-6 text-[#E98242]" />
          Admin Overview
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Platform-wide aggregate telemetry without exposing private user prompts or credentials.
        </p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => {
          const Icon = c.icon
          return (
            <div key={c.label} className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft space-y-1">
              <div className="flex items-center justify-between text-xs text-[#777777]">
                <span>{c.label}</span>
                <Icon className="w-4 h-4 text-[#E98242]" />
              </div>
              <div className="text-2xl font-bold text-[#252525]">{c.value}</div>
            </div>
          )
        })}
      </div>

      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
        <div className="text-sm font-bold flex items-center gap-2">
          <Server className="w-4 h-4 text-[#E98242]" />
          AI & Search Provider Availability
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div className="p-3 rounded-xl bg-[#FAF9F7] border border-[#ECE8E3] flex items-center justify-between">
            <span>Ollama Local Runtime</span>
            <span className={`font-semibold ${data.ollama_reachable ? 'text-emerald-700' : 'text-amber-700'}`}>
              {data.ollama_reachable ? 'Online' : 'Offline'}
            </span>
          </div>
          <div className="p-3 rounded-xl bg-[#FAF9F7] border border-[#ECE8E3] flex items-center justify-between">
            <span>Groq Free Tier</span>
            <span className={`font-semibold ${data.groq_configured ? 'text-emerald-700' : 'text-[#777777]'}`}>
              {data.groq_configured ? 'Configured' : 'Not Configured'}
            </span>
          </div>
          <div className="p-3 rounded-xl bg-[#FAF9F7] border border-[#ECE8E3] flex items-center justify-between">
            <span>Tavily Live Search</span>
            <span className={`font-semibold ${data.tavily_configured ? 'text-emerald-700' : 'text-[#777777]'}`}>
              {data.tavily_configured ? 'Configured' : 'Not Configured'}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
