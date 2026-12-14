import { useEffect, useState } from 'react'
import { LineChart as LineChartIcon } from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { getAnalyticsSummary } from '../api/endpoints'

export default function AnalyticsPage() {
  const [summary, setSummary] = useState(null)

  useEffect(() => {
    getAnalyticsSummary().then(setSummary)
  }, [])

  if (!summary) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 text-sm text-[#777777]">
        Loading analytics...
      </div>
    )
  }

  const verdictData = [
    { name: 'Verified', count: summary.verdict_distribution?.verified ?? 0 },
    { name: 'Uncertain', count: summary.verdict_distribution?.uncertain ?? 0 },
    { name: 'Hallucinated', count: summary.verdict_distribution?.hallucinated ?? 0 },
  ]

  const providerData = Object.entries(summary.provider_usage || {}).map(([name, count]) => ({
    name,
    count,
  }))

  const originData = Object.entries(summary.evidence_origin_distribution || {}).map(
    ([origin, count]) => ({
      name: origin.replace('_', ' '),
      count,
    }),
  )

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <LineChartIcon className="w-6 h-6 text-[#E98242]" />
          Verification Analytics & Telemetry
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Operational metrics across saved analyses, latency p50/p95, verdict distribution, and retrieval cache hit rate.
        </p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {[
          { label: 'Total Analyses', value: summary.total_analyses },
          { label: 'Total Claims Checked', value: summary.total_claims },
          { label: 'Avg Trust Score', value: `${summary.avg_trust_score}%` },
          { label: 'p50 / p95 Latency', value: `${summary.p50_duration_ms} / ${summary.p95_duration_ms} ms` },
          { label: 'Cold / Warm p50', value: `${summary.cold_cache_p50_ms ?? 0} / ${summary.warm_cache_p50_ms ?? 0} ms` },
          { label: 'Cache Hit Rate', value: `${summary.cache_stats?.hit_rate_pct ?? 0}%` },
        ].map((card) => (
          <div key={card.label} className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
            <div className="text-xs text-[#777777]">{card.label}</div>
            <div className="text-xl font-bold text-[#252525] mt-1">{card.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card h-72 flex flex-col">
          <h2 className="font-bold text-sm text-[#252525] mb-3">Verdict Distribution</h2>
          <div className="flex-1 min-h-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={verdictData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#ECE8E3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#E98242" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card h-72 flex flex-col">
          <h2 className="font-bold text-sm text-[#252525] mb-3">Recent Trust Scores (%)</h2>
          <div className="flex-1 min-h-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.recent_trend || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#ECE8E3" />
                <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="trust_score" fill="#252525" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Provider Usage & Evidence Origin Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card h-72 flex flex-col">
          <h2 className="font-bold text-sm text-[#252525] mb-3">Provider & Model Usage</h2>
          <div className="flex-1 min-h-0">
            {providerData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={providerData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE8E3" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#F3A16F" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-[#777777]">
                No provider usage data recorded yet.
              </div>
            )}
          </div>
        </div>

        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card h-72 flex flex-col">
          <h2 className="font-bold text-sm text-[#252525] mb-3">Evidence Origin Distribution</h2>
          <div className="flex-1 min-h-0">
            {originData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={originData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#ECE8E3" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#16A34A" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-[#777777]">
                No evidence origin telemetry recorded yet.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
