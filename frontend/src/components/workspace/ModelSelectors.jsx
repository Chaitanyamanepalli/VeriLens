import { Zap, Scale, Globe, FileText } from 'lucide-react'

export default function ModelSelectors({
  providersStatus,
  generatorProvider,
  generatorModel,
  verifierProvider,
  verifierModel,
  mode,
  onChangeGenerator,
  onChangeVerifier,
  onChangeMode,
}) {
  const providers = providersStatus?.providers || []

  const buildOptions = () => {
    const opts = []
    for (const p of providers) {
      for (const m of p.models || []) {
        opts.push({
          value: `${p.id}::${m}`,
          label: `${p.id === 'ollama' ? 'Ollama' : p.id === 'groq' ? 'Groq' : 'Mock'} – ${m}`,
          disabled: p.id === 'groq' && !p.configured,
        })
      }
    }
    if (!opts.length) {
      opts.push({ value: 'ollama::gemma3:4b', label: 'Ollama – gemma3:4b', disabled: false })
    }
    return opts
  }

  const options = buildOptions()

  return (
    <div className="flex flex-wrap items-center gap-3">
      {/* Generator Selector */}
      <div className="inline-flex items-center gap-2 bg-white border border-[#ECE8E3] rounded-xl px-3 py-1.5 text-xs shadow-soft">
        <Zap className="w-3.5 h-3.5 text-[#E98242]" />
        <span className="text-[#777777] font-medium">Generator :</span>
        <select
          aria-label="Generator model"
          value={`${generatorProvider}::${generatorModel}`}
          onChange={(e) => {
            const [prov, ...rest] = e.target.value.split('::')
            onChangeGenerator(prov, rest.join('::'))
          }}
          className="bg-transparent font-semibold text-[#252525] outline-none cursor-pointer"
        >
          {options.map((o) => (
            <option key={`gen-${o.value}`} value={o.value} disabled={o.disabled}>
              {o.label}{o.disabled ? ' (API Key Needed)' : ''}
            </option>
          ))}
        </select>
      </div>

      {/* Verifier Selector */}
      <div className="inline-flex items-center gap-2 bg-white border border-[#ECE8E3] rounded-xl px-3 py-1.5 text-xs shadow-soft">
        <Scale className="w-3.5 h-3.5 text-[#E98242]" />
        <span className="text-[#777777] font-medium">Verifier :</span>
        <select
          aria-label="Verifier model"
          value={`${verifierProvider}::${verifierModel}`}
          onChange={(e) => {
            const [prov, ...rest] = e.target.value.split('::')
            onChangeVerifier(prov, rest.join('::'))
          }}
          className="bg-transparent font-semibold text-[#252525] outline-none cursor-pointer"
        >
          {options.map((o) => (
            <option key={`ver-${o.value}`} value={o.value} disabled={o.disabled}>
              {o.label}{o.disabled ? ' (API Key Needed)' : ''}
            </option>
          ))}
        </select>
      </div>

      {/* Mode Selector */}
      <div className="inline-flex items-center gap-2 bg-white border border-[#ECE8E3] rounded-xl px-3 py-1.5 text-xs shadow-soft">
        {mode === 'web' ? (
          <Globe className="w-3.5 h-3.5 text-[#E98242]" />
        ) : (
          <FileText className="w-3.5 h-3.5 text-[#E98242]" />
        )}
        <span className="text-[#777777] font-medium">Mode :</span>
        <select
          aria-label="Verification mode"
          value={mode}
          onChange={(e) => onChangeMode(e.target.value)}
          className="bg-transparent font-semibold text-[#252525] outline-none cursor-pointer"
        >
          <option value="web">Web</option>
          <option value="pdf">PDF</option>
        </select>
      </div>
    </div>
  )
}
