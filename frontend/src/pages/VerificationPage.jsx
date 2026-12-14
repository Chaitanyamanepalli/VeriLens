import { useEffect, useState } from 'react'
import { AlertCircle, ShieldAlert } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import PromptBar from '../components/workspace/PromptBar'
import ModelSelectors from '../components/workspace/ModelSelectors'
import ProgressTimeline from '../components/workspace/ProgressTimeline'
import AnswerXRay from '../components/workspace/AnswerXRay'
import TrustMeter from '../components/workspace/TrustMeter'
import ClaimXRayList from '../components/workspace/ClaimXRayList'
import ActionToolbar from '../components/workspace/ActionToolbar'
import ClaimInspector from '../components/inspector/ClaimInspector'
import PdfViewerModal from '../components/inspector/PdfViewerModal'
import {
  deleteDocument,
  getAnalysis,
  getAnalysisStatus,
  healClaim,
  reverifyClaim,
  startAnalysisJob,
  subscribeToAnalysisEvents,
  uploadPdfDocument,
} from '../api/endpoints'
import { exportAnalysisMarkdown } from '../utils/exportReport'
import { computeTrustScoreFromClaims } from '../utils/trustScore'

export default function VerificationPage({
  providersStatus,
  mode,
  onChangeMode,
  analysis,
  onChangeAnalysis,
}) {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const [prompt, setPrompt] = useState('')
  const [genProvider, setGenProvider] = useState('ollama')
  const [genModel, setGenModel] = useState('gemma3:4b')
  const [verProvider, setVerProvider] = useState('ollama')
  const [verModel, setVerModel] = useState('mistral:latest')
  const [useDemoFixture, setUseDemoFixture] = useState(false)

  const [uploadedDoc, setUploadedDoc] = useState(null)
  const [uploadingPdf, setUploadingPdf] = useState(false)
  const [deletingPdf, setDeletingPdf] = useState(false)

  const [loading, setLoading] = useState(false)
  const [liveEvents, setLiveEvents] = useState([])
  const [error, setError] = useState(null)

  const [selectedClaimId, setSelectedClaimId] = useState(null)
  const [inspectorTab, setInspectorTab] = useState('evidence')
  const [timelineTrigger, setTimelineTrigger] = useState(0)
  const [healing, setHealing] = useState(false)
  const [reverifying, setReverifying] = useState(false)
  const [pdfModalSource, setPdfModalSource] = useState(null)

  useEffect(() => {
    const paramId = searchParams.get('analysis')
    if (paramId && (!analysis || analysis.analysis_id !== paramId)) {
      getAnalysis(paramId)
        .then((loaded) => {
          onChangeAnalysis(loaded)
          if (loaded?.prompt) setPrompt(loaded.prompt)
        })
        .catch(() => {})
    }
  }, [searchParams])

  useEffect(() => {
    if (providersStatus) {
      setGenProvider(providersStatus.default_provider || 'ollama')
      setGenModel(providersStatus.default_generator_model || 'gemma3:4b')
      setVerProvider(providersStatus.default_provider || 'ollama')
      setVerModel(providersStatus.default_verifier_model || 'mistral:latest')
    }
  }, [providersStatus])

  useEffect(() => {
    if (analysis?.sentences?.length) {
      const exists = analysis.sentences.some((s) => s.id === selectedClaimId)
      if (!exists) {
        const prioritized =
          analysis.sentences.find((s) => s.status !== 'verified') || analysis.sentences[0]
        setSelectedClaimId(prioritized.id)
      }
    } else {
      setSelectedClaimId(null)
    }
  }, [analysis])

  const selectedClaim =
    analysis?.sentences?.find((c) => c.id === selectedClaimId) || null

  const handleUploadPdf = async (file) => {
    setError(null)
    setUploadingPdf(true)
    try {
      const doc = await uploadPdfDocument(file)
      setUploadedDoc(doc)
    } catch (err) {
      setError(err.message || 'Failed to upload PDF.')
    } finally {
      setUploadingPdf(false)
    }
  }

  const handleClearPdf = async () => {
    const docId = uploadedDoc?.document_id
    if (!docId) return
    setError(null)
    setDeletingPdf(true)
    try {
      await deleteDocument(docId)
      setUploadedDoc(null)
    } catch (err) {
      setError(err.message || 'Failed to delete uploaded PDF from server.')
    } finally {
      setDeletingPdf(false)
    }
  }

  const handleAnalyze = async () => {
    setError(null)
    setLoading(true)
    setLiveEvents([])
    const aid = crypto.randomUUID()
    const payload = {
      prompt: prompt.trim(),
      mode,
      document_id: mode === 'pdf' ? uploadedDoc?.document_id : null,
      options: {
        draft_sentence_target: 5,
        include_relationships: true,
        include_source_assessment: true,
        generator_provider: genProvider,
        generator_model: genModel,
        verifier_provider: verProvider,
        verifier_model: verModel,
        use_demo_fixture: mode === 'web' && useDemoFixture,
      },
    }

    let sseDoneResolve = null
    const sseDonePromise = new Promise((resolve) => {
      sseDoneResolve = resolve
    })

    const { unsubscribe, ready } = subscribeToAnalysisEvents(
      aid,
      (ev) => setLiveEvents((prev) => [...prev, ev]),
      () => sseDoneResolve?.(),
    )
    await ready

    try {
      await startAnalysisJob(payload, aid)

      // Poll status every 2.5s alongside SSE 'done' so completion/failure never times out
      while (true) {
        await Promise.race([
          sseDonePromise,
          new Promise((resolve) => setTimeout(resolve, 2500)),
        ])
        const job = await getAnalysisStatus(aid)
        if (job.status === 'completed') {
          break
        }
        if (job.status === 'failed') {
          throw new Error(job.error || 'Verification failed.')
        }
      }

      const res = await getAnalysis(aid)
      onChangeAnalysis(res)
      setSearchParams({ analysis: res.analysis_id }, { replace: true })
      if (res.agent_events?.length) {
        setLiveEvents(res.agent_events)
      }
    } catch (err) {
      setError(err.message || 'Verification failed. Check provider connectivity.')
    } finally {
      unsubscribe()
      setLoading(false)
    }
  }

  const handleHeal = async (claimId, correctedText) => {
    if (!analysis) return
    setHealing(true)
    setError(null)
    try {
      const res = await healClaim(analysis.analysis_id, claimId, correctedText)
      const updatedSentences = analysis.sentences.map((c) =>
        c.id === claimId ? res.claim : c,
      )
      const recomputed = computeTrustScoreFromClaims(updatedSentences)
      onChangeAnalysis({
        ...analysis,
        sentences: updatedSentences,
        overall_trust_score: res.overall_trust_score ?? recomputed.score,
        verified_count: res.verified_count ?? recomputed.verified,
        uncertain_count: res.uncertain_count ?? recomputed.uncertain,
        hallucinated_count: res.hallucinated_count ?? recomputed.hallucinated,
      })
    } catch (err) {
      setError(err.message || 'Unable to heal sentence.')
    } finally {
      setHealing(false)
    }
  }

  const handleReverify = async (claimId) => {
    if (!analysis) return
    setReverifying(true)
    setError(null)
    try {
      const res = await reverifyClaim(analysis.analysis_id, claimId, {
        verifier_provider: verProvider,
        verifier_model: verModel,
      })
      const updatedSentences = analysis.sentences.map((c) =>
        c.id === claimId ? res.claim : c,
      )
      onChangeAnalysis({
        ...analysis,
        sentences: updatedSentences,
        overall_trust_score: res.overall_trust_score,
        verified_count: res.verified_count,
        uncertain_count: res.uncertain_count,
        hallucinated_count: res.hallucinated_count,
      })
    } catch (err) {
      setError(err.message || 'Claim reverification failed.')
    } finally {
      setReverifying(false)
    }
  }

  const handleQuickToolbarHeal = () => {
    if (!selectedClaim) return
    if (selectedClaim.corrected_text) {
      handleHeal(selectedClaim.id, selectedClaim.corrected_text)
    } else {
      setInspectorTab('agent')
    }
  }

  return (
    <div className="space-y-5">
      <PromptBar
        prompt={prompt}
        onChangePrompt={setPrompt}
        onSubmit={handleAnalyze}
        loading={loading}
        mode={mode}
        presets={providersStatus?.demo_presets || []}
        useDemoFixture={useDemoFixture}
        onToggleDemoFixture={setUseDemoFixture}
        uploadedDoc={uploadedDoc}
        uploadingPdf={uploadingPdf}
        deletingPdf={deletingPdf}
        onUploadPdf={handleUploadPdf}
        onClearPdf={handleClearPdf}
      />

      <ModelSelectors
        providersStatus={providersStatus}
        generatorProvider={genProvider}
        generatorModel={genModel}
        verifierProvider={verProvider}
        verifierModel={verModel}
        mode={mode}
        onChangeGenerator={(p, m) => {
          setGenProvider(p)
          setGenModel(m)
        }}
        onChangeVerifier={(p, m) => {
          setVerProvider(p)
          setVerModel(m)
        }}
        onChangeMode={onChangeMode}
      />

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-2xl px-4 py-3 text-sm flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {analysis?.warnings?.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 text-amber-900 rounded-2xl px-4 py-3 text-xs space-y-1">
          {analysis.warnings.map((w, i) => (
            <div key={i} className="flex items-center gap-2">
              <ShieldAlert className="w-3.5 h-3.5 shrink-0 text-amber-700" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      <ProgressTimeline liveEvents={liveEvents} loading={loading} error={error} />

      {analysis ? (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Left/Center Main Workspace */}
          <div className="xl:col-span-8 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
              <div className="md:col-span-8">
                <AnswerXRay
                  analysis={analysis}
                  selectedClaimId={selectedClaimId}
                  onSelectClaim={setSelectedClaimId}
                  onRegenerate={handleAnalyze}
                  loading={loading}
                />
              </div>
              <div className="md:col-span-4">
                <TrustMeter analysis={analysis} />
              </div>
            </div>

            <ClaimXRayList
              analysis={analysis}
              selectedClaimId={selectedClaimId}
              onSelectClaim={setSelectedClaimId}
            />

            <ActionToolbar
              selectedClaim={selectedClaim}
              onHealClick={handleQuickToolbarHeal}
              onFocusTab={(tab) => {
                if (tab === 'timeline') {
                  setTimelineTrigger((c) => c + 1)
                } else {
                  setInspectorTab(tab)
                }
              }}
              onOpenGraph={() => navigate('/claims-graph')}
              onExport={() => exportAnalysisMarkdown(analysis)}
              healing={healing}
            />

            <p className="text-[11px] text-[#777777]">
              {analysis.limitation_notice}
            </p>
          </div>

          {/* Right Claim Inspector Panel */}
          <div className="xl:col-span-4">
            <ClaimInspector
              analysis={analysis}
              selectedClaim={selectedClaim}
              onSelectClaim={setSelectedClaimId}
              activeTab={inspectorTab}
              onChangeTab={setInspectorTab}
              onHealClaim={handleHeal}
              onReverifyClaim={handleReverify}
              onOpenPdfSource={(src) => setPdfModalSource(src)}
              healing={healing}
              reverifying={reverifying}
              timelineTrigger={timelineTrigger}
            />
          </div>
        </div>
      ) : (
        !loading && (
          <div className="bg-white border border-[#ECE8E3] rounded-2xl p-8 text-center shadow-soft max-w-3xl">
            <h3 className="font-bold text-base text-[#252525]">Ready for Claim-Level Verification</h3>
            <p className="text-sm text-[#777777] mt-1.5">
              Enter a prompt above or select a Demo Preset to generate an answer, decompose it into atomic claims, retrieve evidence, and inspect Defender, Skeptic, and Judge verdicts.
            </p>
          </div>
        )
      )}

      <PdfViewerModal source={pdfModalSource} onClose={() => setPdfModalSource(null)} />
    </div>
  )
}
