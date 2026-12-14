import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  ShieldCheck,
  AlertTriangle,
  FileText,
  Gauge,
  Activity,
  Globe,
  History,
  LineChart as LineChartIcon,
  ArrowUpRight,
  Loader2,
} from 'lucide-react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { getAnalysis, getUserDashboard } from '../api/endpoints'
import { useAuth } from '../context/AuthContext'

const VERDICT_COLORS = {
  verified: '#10b981',
  uncertain: '#f59e0b',
  hallucinated: '#ef4444',
}

export default function DashboardPage({ onSelectMode, onLoadAnalysis }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    setLoading(true)
    getUserDashboard()
      .then(setData)
      .catch((err) => setError(err.message || 'Failed to load dashboard'))
      .finally(() => setLoading(false))
  }, [])

  const handleOpenAnalysis = async (id) => {
    try {
      const full = await getAnalysis(id)
      onLoadAnalysis?.(full)
      navigate('/verify')
    } catch (err) {
      setError(err.message || 'Could not open analysis')
    }
  }

  if (loading) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-8 flex items-center gap-3 text-sm text-[#777777]">
        <Loader2 className="w-5 h-5 animate-spin text-[#E98242]" />
        <span>Loading your verification dashboard...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-2xl p-6 text-sm text-red-700">
        {error}
      </div>
    )
  }

  const statsCards = [
    {
      label: 'Total Verifications',
      value: data.total_verifications,
      icon: Activity,
      sub: 'All saved analyses',
    },
    {
      label: 'Total Claims Checked',
      value: data.total_claims_checked,
      icon: ShieldCheck,
      sub: 'Atomic claims audited',
    },
    {
      label: 'Avg Evidence Support',
      value: `${data.average_trust_score}%`,
      icon: Gauge,
      sub: 'Mean support score',
    },
    {
      label: 'Contradicted Claims',
      value: data.contradicted_claims_detected,
      icon: AlertTriangle,
      sub: 'Detected hallucinations',
    },
    {
      label: 'Total PDFs Uploaded',
      value: data.total_pdfs_uploaded,
      icon: FileText,
      sub: 'Private document sources',
    },
    {
      label: 'Usage This Month',
      value: `${data.usage_this_month} / ${data.monthly_limit}`,
      icon: LayoutDashboard,
      sub: 'Monthly verifications',
    },
  ]

  const verdictData = [
    { name: 'Verified', value: data.verdict_distribution?.verified || 0, fill: VERDICT_COLORS.verified },
    { name: 'Uncertain', value: data.verdict_distribution?.uncertain || 0, fill: VERDICT_COLORS.uncertain },
    { name: 'Hallucinated', value: data.verdict_distribution?.hallucinated || 0, fill: VERDICT_COLORS.hallucinated },
  ]

  const modeData = [
    { name: 'Web Grounding', count: data.mode_distribution?.web || 0 },
    { name: 'PDF Grounding', count: data.mode_distribution?.pdf || 0 },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#252525]">
            Welcome back, {user?.full_name || 'Researcher'}
          </h1>
          <p className="text-sm text-[#777777] mt-1">
            Real-time verification summary calculated directly from your private database records.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              onSelectMode?.('web')
              navigate('/verify')
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334] shadow-sm"
          >
            <Globe className="w-3.5 h-3.5" />
            New Web Verification
          </button>
          <button
            type="button"
            onClick={() => {
              onSelectMode?.('pdf')
              navigate('/verify')
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#202124] text-white text-xs font-semibold hover:bg-black"
          >
            <FileText className="w-3.5 h-3.5 text-[#F3A16F]" />
            New PDF Verification
          </button>
          <button
            type="button"
            onClick={() => navigate('/history')}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-[#ECE8E3] text-xs font-semibold hover:border-[#E98242]"
          >
            <History className="w-3.5 h-3.5" />
            View History
          </button>
          <button
            type="button"
            onClick={() => navigate('/analytics')}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-[#ECE8E3] text-xs font-semibold hover:border-[#E98242]"
          >
            <LineChartIcon className="w-3.5 h-3.5" />
            View Analytics
          </button>
        </div>
      </div>

      {/* 6 Database-backed Metric Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
        {statsCards.map((card) => {
          const Icon = card.icon
          return (
            <div
              key={card.label}
              className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft flex flex-col justify-between gap-2"
            >
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-medium text-[#777777]">{card.label}</span>
                <Icon className="w-4 h-4 text-[#E98242]" />
              </div>
              <div className="text-2xl font-bold text-[#252525]">{card.value}</div>
              <div className="text-[11px] text-[#777777]">{card.sub}</div>
            </div>
          )
        })}
      </div>

      {/* 4 User-Specific Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
          <div className="text-sm font-bold text-[#252525] mb-3">Verification Activity Over Time</div>
          {data.activity_over_time?.length ? (
            <ResponsiveContainer width="100%" height={220}>
              <AreaChart data={data.activity_over_time}>
                <CartesianGrid strokeDasharray="3 3" stroke="#ECE8E3" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area type="monotone" dataKey="count" stroke="#E98242" fill="#F3A16F" fillOpacity={0.35} />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-xs text-[#777777]">
              Run a verification to see daily activity.
            </div>
          )}
        </div>

        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
          <div className="text-sm font-bold text-[#252525] mb-3">Trust Score Trend</div>
          {data.trust_score_trend?.length ? (
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={data.trust_score_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#ECE8E3" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="trust_score" stroke="#E98242" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-xs text-[#777777]">
              No trust score history yet.
            </div>
          )}
        </div>

        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
          <div className="text-sm font-bold text-[#252525] mb-3">Verdict Distribution</div>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={verdictData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ECE8E3" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="value" radius={[8, 8, 0, 0]}>
                {verdictData.map((entry) => (
                  <Cell key={entry.name} fill={entry.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
          <div className="text-sm font-bold text-[#252525] mb-3">Verification Mode Distribution</div>
          {(data.mode_distribution?.web || 0) + (data.mode_distribution?.pdf || 0) > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie
                  data={modeData}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  outerRadius={78}
                  label={({ name, count }) => `${name}: ${count}`}
                >
                  <Cell fill="#E98242" />
                  <Cell fill="#202124" />
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-xs text-[#777777]">
              No web or PDF analyses recorded yet.
            </div>
          )}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-bold text-[#252525]">Recent Verification Activity</h2>
          <button
            type="button"
            onClick={() => navigate('/history')}
            className="text-xs font-semibold text-[#E98242] hover:underline"
          >
            All History &rarr;
          </button>
        </div>

        {!data.recent_activity?.length ? (
          <div className="text-xs text-[#777777] py-6 text-center">
            No verifications yet. Click <strong>New Web Verification</strong> or <strong>New PDF Verification</strong> above to start.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#ECE8E3] text-[#777777]">
                  <th className="py-2 pr-4 font-semibold">Title / Prompt</th>
                  <th className="py-2 pr-4 font-semibold">Date</th>
                  <th className="py-2 pr-4 font-semibold">Mode</th>
                  <th className="py-2 pr-4 font-semibold">Trust Score</th>
                  <th className="py-2 pr-4 font-semibold">Claims</th>
                  <th className="py-2 pr-4 font-semibold">Status</th>
                  <th className="py-2 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ECE8E3]">
                {data.recent_activity.map((item) => {
                  const statusLabel =
                    item.hallucinated_count > 0
                      ? 'Hallucinations Found'
                      : item.uncertain_count > 0
                        ? 'Needs Review'
                        : 'Verified'
                  const statusClass =
                    item.hallucinated_count > 0
                      ? 'bg-red-50 text-red-700 border-red-200'
                      : item.uncertain_count > 0
                        ? 'bg-amber-50 text-amber-700 border-amber-200'
                        : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  return (
                    <tr key={item.analysis_id} className="hover:bg-[#FAF9F7]">
                      <td className="py-2.5 pr-4 font-medium text-[#252525] max-w-xs truncate">
                        {item.title || item.prompt}
                      </td>
                      <td className="py-2.5 pr-4 text-[#777777] whitespace-nowrap">
                        {new Date(item.created_at).toLocaleDateString()}
                      </td>
                      <td className="py-2.5 pr-4 uppercase font-semibold">{item.mode}</td>
                      <td className="py-2.5 pr-4 font-bold">{item.overall_trust_score}%</td>
                      <td className="py-2.5 pr-4">{item.total_claims}</td>
                      <td className="py-2.5 pr-4">
                        <span className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${statusClass}`}>
                          {statusLabel}
                        </span>
                      </td>
                      <td className="py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => handleOpenAnalysis(item.analysis_id)}
                          className="inline-flex items-center gap-1 font-semibold text-[#E98242] hover:underline"
                        >
                          Open <ArrowUpRight className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
