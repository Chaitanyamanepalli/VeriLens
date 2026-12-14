import { useEffect, useState } from 'react'
import { BarChart3, Play, CheckCircle2, XCircle } from 'lucide-react'
import { listBenchmarkRuns, runBenchmarkSuite } from '../api/endpoints'

export default function BenchmarksPage({ providersStatus }) {
  const [runs, setRuns] = useState([])
  const [selectedRun, setSelectedRun] = useState(null)
  const [provider, setProvider] = useState('ollama')
  const [useMultiAgent, setUseMultiAgent] = useState(true)
  const [limit, setLimit] = useState(6)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    listBenchmarkRuns().then((data) => {
      setRuns(data)
      if (data.length) setSelectedRun(data[0])
    })
  }, [])

  const handleRun = async () => {
    setRunning(true)
    setError(null)
    try {
      const res = await runBenchmarkSuite({
        dataset_name: 'verilens_benchmark_v1',
        provider,
        use_multi_agent: useMultiAgent,
        limit: Number(limit),
      })
      setRuns((prev) => [res, ...prev])
      setSelectedRun(res)
    } catch (err) {
      setError(err.message || 'Benchmark execution failed.')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
            <BarChart3 className="w-6 h-6 text-[#E98242]" />
            Hallucination Benchmarks
          </h1>
          <p className="text-sm text-[#777777] mt-1">
            Measure precision, recall, F1, confusion matrix, Brier calibration, and latency on labelled ground-truth cases.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 bg-white border border-[#ECE8E3] rounded-2xl p-2.5 shadow-soft text-xs">
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg border border-[#ECE8E3] font-medium"
            aria-label="Benchmark provider"
          >
            {(providersStatus?.providers || [{ id: 'ollama', name: 'Ollama' }, { id: 'mock', name: 'Mock' }]).map((p) => (
              <option key={p.id} value={p.id}>{p.id}</option>
            ))}
          </select>

          <label className="flex items-center gap-1.5 px-2">
            <input
              type="checkbox"
              checked={useMultiAgent}
              onChange={(e) => setUseMultiAgent(e.target.checked)}
              className="accent-[#E98242]"
            />
            <span>Defender + Skeptic + Judge</span>
          </label>

          <select
            value={limit}
            onChange={(e) => setLimit(e.target.value)}
            className="px-2 py-1.5 rounded-lg border border-[#ECE8E3]"
            aria-label="Case limit"
          >
            <option value={6}>6 Cases (Fast)</option>
            <option value={12}>12 Cases (Full v1)</option>
          </select>

          <button
            type="button"
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#E98242] text-white font-semibold hover:bg-[#d87334] disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>{running ? 'Running...' : 'Run Benchmark'}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-sm">{error}</div>
      )}

      {selectedRun && (
        <div className="space-y-5">
          {/* Metric Summary Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-9 gap-3">
            {[
              { label: 'Accuracy', value: `${(selectedRun.metrics.accuracy * 100).toFixed(1)}%` },
              { label: 'Macro F1', value: selectedRun.metrics.macro_f1.toFixed(2) },
              { label: 'Hallucinated F1', value: selectedRun.metrics.hallucinated_f1.toFixed(2) },
              { label: 'Citation Support', value: `${((selectedRun.metrics.citation_support_rate ?? 0) * 100).toFixed(0)}%` },
              { label: 'Recall@k', value: `${((selectedRun.metrics.retrieval_recall_at_k ?? 0) * 100).toFixed(0)}%` },
              { label: 'Brier Score', value: selectedRun.metrics.brier_score.toFixed(3) },
              { label: 'p50 Latency', value: `${selectedRun.metrics.latency_p50_ms} ms` },
              {
                label: 'Unsupported→Halluc.',
                value: String(selectedRun.metrics.unsupported_to_hallucinated_errors),
              },
              {
                label: 'Est. Cost / Case',
                value: `$${Number(selectedRun.metrics.estimated_cost_usd_per_case ?? 0).toFixed(4)}`,
                sub:
                  Number(selectedRun.metrics.estimated_cost_usd_per_case ?? 0) === 0
                    ? 'Free-tier / Local (est.)'
                    : 'Estimated, not billed',
              },
            ].map((m) => (
              <div key={m.label} className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft">
                <div className="text-xs text-[#777777]">{m.label}</div>
                <div className="text-xl font-bold text-[#252525] mt-1">{m.value}</div>
                {m.sub && <div className="text-[10px] text-[#777777] mt-0.5">{m.sub}</div>}
              </div>
            ))}
          </div>

          {/* Confusion Matrix & Per-Class Breakdown */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
              <h2 className="font-bold text-sm text-[#252525] mb-3">Confusion Matrix (Expected vs Predicted)</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[#ECE8E3] text-[#777777]">
                      <th className="py-2 text-left">Expected \ Pred</th>
                      <th className="py-2 text-center">Verified</th>
                      <th className="py-2 text-center">Uncertain</th>
                      <th className="py-2 text-center">Hallucinated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {['verified', 'uncertain', 'hallucinated'].map((exp) => (
                      <tr key={exp} className="border-b border-[#ECE8E3]/60">
                        <td className="py-2 font-semibold capitalize">{exp}</td>
                        {['verified', 'uncertain', 'hallucinated'].map((pred) => (
                          <td key={pred} className="py-2 text-center font-mono">
                            <span
                              className={`px-2 py-0.5 rounded ${
                                exp === pred ? 'bg-emerald-50 text-emerald-700 font-bold' : 'text-[#777777]'
                              }`}
                            >
                              {selectedRun.metrics.confusion_matrix?.[exp]?.[pred] ?? 0}
                            </span>
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card">
              <h2 className="font-bold text-sm text-[#252525] mb-3">Per-Class Precision / Recall / F1</h2>
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#ECE8E3] text-[#777777]">
                    <th className="py-2 text-left">Class</th>
                    <th className="py-2 text-right">Precision</th>
                    <th className="py-2 text-right">Recall</th>
                    <th className="py-2 text-right">F1</th>
                    <th className="py-2 text-right">Support</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(selectedRun.metrics.per_class || {}).map(([cls, m]) => (
                    <tr key={cls} className="border-b border-[#ECE8E3]/60">
                      <td className="py-2 font-semibold capitalize">{cls}</td>
                      <td className="py-2 text-right">{m.precision.toFixed(2)}</td>
                      <td className="py-2 text-right">{m.recall.toFixed(2)}</td>
                      <td className="py-2 text-right font-bold">{m.f1.toFixed(2)}</td>
                      <td className="py-2 text-right text-[#777777]">{m.support}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Case-Level Results */}
          <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
            <h2 className="font-bold text-sm text-[#252525]">
              Case Results ({selectedRun.provider}/{selectedRun.model_id} • {selectedRun.use_multi_agent ? 'Multi-Agent' : 'Single-Judge'})
            </h2>
            <div className="space-y-2">
              {selectedRun.results.map((r) => (
                <div key={r.case_id} className="border border-[#ECE8E3] rounded-xl p-3 text-xs flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="font-semibold text-[#252525] flex items-center gap-2">
                      {r.correct ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                      ) : (
                        <XCircle className="w-4 h-4 text-rose-600 shrink-0" />
                      )}
                      <span>{r.claim}</span>
                    </div>
                    <div className="text-[#777777] pl-6">{r.rationale}</div>
                  </div>
                  <div className="text-right shrink-0 space-y-1">
                    <div>
                      Expected: <strong className="capitalize">{r.expected_status}</strong> | Pred:{' '}
                      <strong className="capitalize">{r.predicted_status}</strong>
                    </div>
                    <div className="text-[#777777]">{r.confidence}% • {r.duration_ms}ms</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {runs.length > 1 && (
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-soft">
          <h2 className="font-bold text-sm text-[#252525] mb-3">Recent Benchmark Runs</h2>
          <div className="flex flex-wrap gap-2">
            {runs.map((r) => (
              <button
                key={r.run_id}
                type="button"
                onClick={() => setSelectedRun(r)}
                className={`px-3 py-2 rounded-xl border text-xs ${
                  selectedRun?.run_id === r.run_id
                    ? 'border-[#E98242] bg-[#FFF4ED] font-semibold'
                    : 'border-[#ECE8E3] bg-white'
                }`}
              >
                {r.provider}/{r.model_id} • Acc {(r.metrics.accuracy * 100).toFixed(0)}%
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
