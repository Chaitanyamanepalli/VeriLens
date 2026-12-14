import { useState } from 'react'
import { Layers, Play, FlaskConical } from 'lucide-react'
import { runAnalysis } from '../api/endpoints'

export default function CompareModelsPage({ providersStatus }) {
  const [prompt, setPrompt] = useState('Did Chandrayaan-3 successfully land on the Moon? What was its significance?')
  const [leftModel, setLeftModel] = useState('ollama::gemma3:4b')
  const [rightModel, setRightModel] = useState('ollama::mistral:latest')
  const [useDemoFixture, setUseDemoFixture] = useState(false)
  const [leftResult, setLeftResult] = useState(null)
  const [rightResult, setRightResult] = useState(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState(null)

  const options = []
  for (const p of providersStatus?.providers || []) {
    for (const m of p.models || []) {
      options.push({ value: `${p.id}::${m}`, label: `${p.id} – ${m}`, disabled: p.id === 'groq' && !p.configured })
    }
  }

  const handleCompare = async () => {
    setRunning(true)
    setError(null)
    const [lp, ...lm] = leftModel.split('::')
    const [rp, ...rm] = rightModel.split('::')
    try {
      const [a, b] = await Promise.all([
        runAnalysis({
          prompt,
          mode: 'web',
          options: {
            generator_provider: lp,
            generator_model: lm.join('::'),
            verifier_provider: lp,
            verifier_model: lm.join('::'),
            use_demo_fixture: useDemoFixture,
          },
        }),
        runAnalysis({
          prompt,
          mode: 'web',
          options: {
            generator_provider: rp,
            generator_model: rm.join('::'),
            verifier_provider: rp,
            verifier_model: rm.join('::'),
            use_demo_fixture: useDemoFixture,
          },
        }),
      ])
      setLeftResult(a)
      setRightResult(b)
    } catch (err) {
      setError(err.message || 'Model comparison failed.')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <Layers className="w-6 h-6 text-[#E98242]" />
          Compare Models Side-by-Side
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Evaluate identical prompts across two LLM configurations using either Live Web Search or Demo Fixture evidence.
        </p>
      </div>

      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft space-y-3">
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          className="w-full px-3.5 py-2.5 rounded-xl border border-[#ECE8E3] text-sm outline-none focus:border-[#E98242]"
        />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <select value={leftModel} onChange={(e) => setLeftModel(e.target.value)} className="px-3 py-2 rounded-xl border border-[#ECE8E3] text-xs font-medium">
              {options.map((o) => <option key={`l-${o.value}`} value={o.value} disabled={o.disabled}>{o.label}</option>)}
            </select>
            <span className="text-xs text-[#777777] font-semibold">vs</span>
            <select value={rightModel} onChange={(e) => setRightModel(e.target.value)} className="px-3 py-2 rounded-xl border border-[#ECE8E3] text-xs font-medium">
              {options.map((o) => <option key={`r-${o.value}`} value={o.value} disabled={o.disabled}>{o.label}</option>)}
            </select>
            <button
              type="button"
              onClick={handleCompare}
              disabled={running}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334] disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>{running ? 'Comparing...' : 'Run Comparison'}</span>
            </button>
          </div>

          <label className="inline-flex items-center gap-2 text-xs text-[#777777] cursor-pointer select-none bg-[#FAF9F7] border border-[#ECE8E3] px-3 py-1.5 rounded-full">
            <input
              type="checkbox"
              checked={useDemoFixture}
              onChange={(e) => setUseDemoFixture(e.target.checked)}
              className="accent-[#E98242]"
            />
            <FlaskConical className="w-3.5 h-3.5 text-[#E98242]" />
            <span>Use Demo Fixture Evidence</span>
          </label>
        </div>
      </div>

      {error && <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-sm">{error}</div>}

      {(leftResult || rightResult) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {[leftResult, rightResult].map((res, idx) =>
            res ? (
              <div key={idx} className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
                <div className="flex items-center justify-between border-b border-[#ECE8E3] pb-2.5">
                  <span className="font-bold text-sm text-[#252525]">{res.provider} / {res.model}</span>
                  <span className="text-sm font-extrabold text-[#E98242]">{res.overall_trust_score}% Support</span>
                </div>
                <div className="text-xs text-[#777777] flex flex-wrap gap-3">
                  <span className="text-emerald-700 font-semibold">{res.verified_count} Verified</span>
                  <span className="text-amber-700 font-semibold">{res.uncertain_count} Uncertain</span>
                  <span className="text-rose-700 font-semibold">{res.hallucinated_count} Contradicted</span>
                  <span>Origin: {res.evidence_origin}</span>
                  <span>{(res.total_duration_ms / 1000).toFixed(2)}s</span>
                </div>
                <div className="space-y-2">
                  {res.sentences.map((c) => (
                    <div key={c.id} className="text-xs border border-[#ECE8E3] rounded-xl p-2.5 bg-[#FAF9F7]">
                      <span className="font-bold mr-1.5">C{c.order} [{c.status}]:</span>
                      <span>{c.current_text}</span>
                    </div>
                  ))}
                </div>
              </div>
            ) : null,
          )}
        </div>
      )}
    </div>
  )
}
