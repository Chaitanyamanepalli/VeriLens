import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import AnswerXRay from '../components/workspace/AnswerXRay'
import TrustMeter from '../components/workspace/TrustMeter'
import ClaimInspector from '../components/inspector/ClaimInspector'
import ClaimsGraphPage from '../pages/ClaimsGraphPage'
import Sidebar from '../components/layout/Sidebar'
import SignInPage from '../pages/auth/SignInPage'
import SignUpPage from '../pages/auth/SignUpPage'
import { AuthProvider } from '../context/AuthContext'
import { AdminRoute, ProtectedRoute } from '../components/auth/ProtectedRoute'
import { computeTrustScoreFromClaims } from '../utils/trustScore'

const SAMPLE_ANALYSIS = {
  analysis_id: 'a1',
  prompt: 'Did Chandrayaan-3 land on the Moon?',
  mode: 'web',
  provider: 'ollama',
  model: 'gemma3:4b',
  evidence_origin: 'fixture',
  overall_trust_score: 65.0,
  verified_count: 1,
  uncertain_count: 0,
  hallucinated_count: 1,
  total_duration_ms: 1250,
  limitation_notice: 'VeriLens evaluates evidence retrieved by the system; it does not guarantee absolute truth.',
  relationships: [],
  agent_events: [],
  sentences: [
    {
      id: 'claim-001',
      order: 1,
      original_text: 'Chandrayaan-3 landed on August 23, 2023.',
      resolved_claim: 'Chandrayaan-3 landed on August 23, 2023.',
      current_text: 'Chandrayaan-3 landed on August 23, 2023.',
      is_factual: true,
      is_healed: false,
      healed_reverified: false,
      status: 'verified',
      confidence: 92,
      evidence_relationship: 'supports',
      verdict_rationale: 'ISRO confirms August 23, 2023.',
      defender_summary: 'Supported by ISRO.',
      skeptic_summary: 'No contradiction found.',
      sources: [
        {
          id: 'ev-001',
          title: 'ISRO Mission',
          url: 'https://www.isro.gov.in/c3',
          snippet: 'Chandrayaan-3 landed on August 23, 2023.',
          publisher: 'isro.gov.in',
          source_quality: 'high',
          source_signals: ['official / primary source'],
        },
      ],
      corrected_text: null,
      duration_ms: 300,
    },
    {
      id: 'claim-002',
      order: 2,
      original_text: 'India was the second country to land on the Moon.',
      resolved_claim: 'India was the second country to land on the Moon.',
      current_text: 'India was the second country to land on the Moon.',
      is_factual: true,
      is_healed: false,
      healed_reverified: false,
      status: 'hallucinated',
      confidence: 90,
      evidence_relationship: 'contradicts',
      verdict_rationale: 'India was the fourth country, not second.',
      defender_summary: 'Achieved soft landing.',
      skeptic_summary: 'Contradicted: fourth country, not second.',
      sources: [
        {
          id: 'ev-002',
          title: 'The Hindu',
          url: 'https://www.thehindu.com/c3',
          snippet: 'India became the fourth country to achieve a soft landing on the Moon.',
          publisher: 'thehindu.com',
          source_quality: 'high',
          source_signals: ['established publisher'],
        },
      ],
      corrected_text: 'India was the fourth country to land on the Moon.',
      duration_ms: 350,
    },
  ],
}

describe('VeriLens Core Workspace Components', () => {
  it('computes trust score without rewarding confident hallucinations', () => {
    const res = computeTrustScoreFromClaims(SAMPLE_ANALYSIS.sentences)
    expect(res.verified).toBe(1)
    expect(res.hallucinated).toBe(1)
    expect(res.score).toBeLessThan(60)
  })

  it('renders clickable X-Ray spans and selects claim on click', () => {
    const onSelect = vi.fn()
    render(
      <MemoryRouter>
        <AnswerXRay
          analysis={SAMPLE_ANALYSIS}
          selectedClaimId="claim-001"
          onSelectClaim={onSelect}
          onRegenerate={() => {}}
          loading={false}
        />
      </MemoryRouter>,
    )
    const span = screen.getByText('India was the second country to land on the Moon.')
    fireEvent.click(span)
    expect(onSelect).toHaveBeenCalledWith('claim-002')
  })

  it('displays TrustMeter score and reliability badge', () => {
    render(<TrustMeter analysis={SAMPLE_ANALYSIS} />)
    expect(screen.getByText('65%')).toBeInTheDocument()
    expect(screen.getByText('Mixed Support')).toBeInTheDocument()
  })

  it('allows switching ClaimInspector tabs and applying verified fix', () => {
    const onHeal = vi.fn()
    render(
      <ClaimInspector
        analysis={SAMPLE_ANALYSIS}
        selectedClaim={SAMPLE_ANALYSIS.sentences[1]}
        onSelectClaim={() => {}}
        activeTab="agent"
        onChangeTab={() => {}}
        onHealClaim={onHeal}
        onReverifyClaim={() => {}}
        onOpenPdfSource={() => {}}
        healing={false}
        reverifying={false}
      />,
    )
    const applyBtn = screen.getByText('Apply Verified Fix')
    fireEvent.click(applyBtn)
    expect(onHeal).toHaveBeenCalledWith(
      'claim-002',
      'India was the fourth country to land on the Moon.',
    )
  })

  it('expands timeline accordion when timelineTrigger increments and renders SVG Claims Graph', () => {
    const withEvents = {
      ...SAMPLE_ANALYSIS,
      agent_events: [
        {
          id: 'ev1',
          stage: 'judging',
          role: 'judge',
          status: 'completed',
          duration_ms: 120,
          summary: 'Verified C1 against ISRO',
        },
      ],
      relationships: [
        {
          id: 'rel-001',
          source_claim_id: 'claim-001',
          target_claim_id: 'claim-002',
          type: 'shared_evidence',
          explanation: 'Both reference Chandrayaan-3 landing sources.',
          confidence: 95,
        },
      ],
    }
    const { container } = render(
      <ClaimInspector
        analysis={withEvents}
        selectedClaim={withEvents.sentences[0]}
        onSelectClaim={() => {}}
        activeTab="evidence"
        onChangeTab={() => {}}
        onHealClaim={() => {}}
        onReverifyClaim={() => {}}
        onOpenPdfSource={() => {}}
        healing={false}
        reverifying={false}
        timelineTrigger={1}
      />,
    )
    expect(screen.getByText(/Verified C1 against ISRO/)).toBeInTheDocument()

    render(<ClaimsGraphPage analysis={withEvents} />)
    expect(screen.getByText('Interactive Claim Network')).toBeInTheDocument()
    expect(container).toBeTruthy()
  })
})

describe('VeriLens SaaS Auth & Navigation Guards', () => {
  it('redirects unauthenticated users from ProtectedRoute to Sign In page', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <AuthProvider skipInitialRefresh>
          <Routes>
            <Route path="/signin" element={<SignInPage />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <div>Private Dashboard</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(screen.getByText('Sign in to VeriLens')).toBeInTheDocument()
    expect(screen.queryByText('Private Dashboard')).not.toBeInTheDocument()
  })

  it('redirects non-admin users from AdminRoute away from admin console', () => {
    render(
      <MemoryRouter initialEntries={['/admin']}>
        <AuthProvider skipInitialRefresh>
          <Routes>
            <Route path="/signin" element={<div>Sign In Redirect</div>} />
            <Route
              path="/admin"
              element={
                <AdminRoute>
                  <div>Secret Admin Panel</div>
                </AdminRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(screen.queryByText('Secret Admin Panel')).not.toBeInTheDocument()
    expect(screen.getByText('Sign In Redirect')).toBeInTheDocument()
  })

  it('renders SignUp password strength indicator on typing and hides admin nav in Sidebar for non-admins', () => {
    render(
      <MemoryRouter>
        <AuthProvider skipInitialRefresh>
          <SignUpPage />
          <Sidebar activeMode="web" onSelectMode={() => {}} mobileOpen={false} onCloseMobile={() => {}} />
        </AuthProvider>
      </MemoryRouter>,
    )
    const pwInput = screen.getByLabelText('Password')
    fireEvent.change(pwInput, { target: { value: 'StrongPass123!' } })
    expect(screen.getByText(/Strength:/)).toBeInTheDocument()
    expect(screen.getByText('Dashboard')).toBeInTheDocument()
    expect(screen.getByText('My Profile')).toBeInTheDocument()
    expect(screen.queryByText('Admin Overview')).not.toBeInTheDocument()
  })
})
