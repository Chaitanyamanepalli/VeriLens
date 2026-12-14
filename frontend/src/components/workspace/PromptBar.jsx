import { Sparkles, Play, X, Upload, FileText, FlaskConical, AlertTriangle } from 'lucide-react'

export default function PromptBar({
  prompt,
  onChangePrompt,
  onSubmit,
  loading,
  mode,
  presets = [],
  useDemoFixture,
  onToggleDemoFixture,
  uploadedDoc,
  uploadingPdf,
  deletingPdf,
  onUploadPdf,
  onClearPdf,
}) {
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (!loading && prompt.trim().length >= 3) onSubmit()
    }
  }

  return (
    <section className="space-y-4">
      {/* Hero Header matching UI Reference */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-[#252525]">
            AI Answers, <span className="text-[#E98242]">Fact-Checked.</span>
          </h1>
          <p className="text-sm sm:text-base text-[#777777] mt-1.5 max-w-2xl">
            Generate an answer, break it into atomic claims, verify with real evidence, and see how trustworthy it really is.
          </p>
        </div>

        {/* Minimal Decorative Verification Graphic */}
        <div className="hidden md:flex items-center justify-center bg-white border border-[#ECE8E3] rounded-2xl px-4 py-3 shadow-soft shrink-0">
          <div className="flex items-center gap-3">
            <div className="space-y-1.5">
              <div className="h-2 w-20 rounded-full bg-emerald-200" />
              <div className="h-2 w-16 rounded-full bg-amber-200" />
              <div className="h-2 w-12 rounded-full bg-rose-200" />
            </div>
            <img
              src="/verilens-logo.png"
              alt="VeriLens"
              className="w-11 h-11 object-contain"
            />
          </div>
        </div>
      </div>

      {/* Prompt Input Card */}
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-2 pl-4 shadow-soft flex flex-col sm:flex-row items-stretch sm:items-center gap-2 focus-within:border-[#E98242] transition-colors">
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <Sparkles className="w-5 h-5 text-[#E98242] shrink-0" />
          <input
            type="text"
            value={prompt}
            onChange={(e) => onChangePrompt(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              mode === 'pdf'
                ? 'Ask a question to verify strictly against your uploaded PDF...'
                : 'Ask a factual question to generate and X-Ray verify...'
            }
            maxLength={2000}
            aria-label="Prompt input"
            className="w-full py-2.5 text-sm sm:text-base text-[#252525] placeholder-[#777777]/70 bg-transparent outline-none"
          />
          {prompt && (
            <button
              type="button"
              onClick={() => onChangePrompt('')}
              className="p-1.5 text-[#777777] hover:text-[#252525] rounded-lg"
              aria-label="Clear prompt"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={onSubmit}
          disabled={loading || prompt.trim().length < 3 || (mode === 'pdf' && !uploadedDoc)}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-[#E98242] hover:bg-[#d87334] disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm shadow-sm transition-colors shrink-0"
        >
          <Play className="w-4 h-4 fill-current" />
          <span>{loading ? 'Verifying...' : 'Verify Answer'}</span>
        </button>
      </div>

      {/* PDF Upload Strip when in PDF Mode */}
      {mode === 'pdf' && (
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 shadow-soft">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#FFF4ED] text-[#E98242] flex items-center justify-center">
              <FileText className="w-5 h-5" />
            </div>
            {uploadedDoc ? (
              <div>
                <div className="text-sm font-semibold text-[#252525]">{uploadedDoc.filename}</div>
                <div className="text-xs text-[#777777]">
                  {uploadedDoc.page_count} pages • {uploadedDoc.chunk_count} indexed chunks • Isolated PDF Grounding
                </div>
              </div>
            ) : (
              <div>
                <div className="text-sm font-semibold text-[#252525]">Reference PDF Required</div>
                <div className="text-xs text-[#777777]">
                  Upload a text-based PDF (max 15 MB). Claims will be checked strictly against this file.
                </div>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2">
            <label className="cursor-pointer inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-[#E98242] text-[#E98242] hover:bg-[#FFF4ED] text-xs font-semibold transition-colors">
              <Upload className="w-4 h-4" />
              <span>{uploadingPdf ? 'Extracting PDF...' : uploadedDoc ? 'Replace PDF' : 'Upload PDF'}</span>
              <input
                type="file"
                accept=".pdf,application/pdf"
                className="hidden"
                disabled={uploadingPdf}
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  if (file) onUploadPdf(file)
                  e.target.value = ''
                }}
              />
            </label>
            {uploadedDoc && (
              <button
                type="button"
                onClick={onClearPdf}
                disabled={deletingPdf}
                className="px-3 py-2 rounded-xl border border-[#ECE8E3] text-xs text-[#777777] hover:text-[#252525] disabled:opacity-50"
              >
                {deletingPdf ? 'Removing...' : 'Remove'}
              </button>
            )}
          </div>
        </div>
      )}

      {mode === 'pdf' && uploadedDoc?.extraction_warnings?.length > 0 && (
        <div
          role="alert"
          className="bg-amber-50 border border-amber-200 text-amber-900 rounded-2xl px-4 py-3 text-xs space-y-1 shadow-soft"
        >
          <div className="font-semibold flex items-center gap-2 text-amber-800">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>PDF Extraction Warning — some pages may contain unreadable or image-only text:</span>
          </div>
          <ul className="list-disc pl-6 space-y-0.5 text-amber-800">
            {uploadedDoc.extraction_warnings.map((warn, idx) => (
              <li key={idx}>{warn}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Demo Presets & Fixture Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-[#777777]">Demo Presets:</span>
          {presets.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => onChangePrompt(p.prompt)}
              className="text-xs px-3 py-1 rounded-full bg-white border border-[#ECE8E3] hover:border-[#E98242] text-[#252525] transition-colors"
              title={p.description}
            >
              {p.title}
            </button>
          ))}
        </div>

        {mode === 'web' && (
          <label className="inline-flex items-center gap-2 text-xs text-[#777777] cursor-pointer select-none bg-white border border-[#ECE8E3] px-3 py-1 rounded-full">
            <input
              type="checkbox"
              checked={useDemoFixture}
              onChange={(e) => onToggleDemoFixture(e.target.checked)}
              className="accent-[#E98242]"
            />
            <FlaskConical className="w-3.5 h-3.5 text-[#E98242]" />
            <span>Use Demo Fixture Evidence</span>
          </label>
        )}
      </div>
    </section>
  )
}
