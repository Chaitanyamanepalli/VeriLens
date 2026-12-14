export function computeTrustScoreFromClaims(claims = []) {
  const factual = claims.filter((c) => c.is_factual !== false)
  const target = factual.length > 0 ? factual : claims
  if (!target.length) {
    return { score: 0, verified: 0, uncertain: 0, hallucinated: 0 }
  }

  let verified = 0
  let uncertain = 0
  let hallucinated = 0
  let sum = 0

  for (const c of target) {
    const conf = Number(c.confidence ?? 0)
    if (c.status === 'verified') {
      verified += 1
      sum += conf
    } else if (c.status === 'uncertain') {
      uncertain += 1
      sum += conf * 0.5
    } else {
      hallucinated += 1
      sum += Math.max(0, 100 - conf) * 0.2
    }
  }

  return {
    score: Math.round((sum / target.length) * 10) / 10,
    verified,
    uncertain,
    hallucinated,
  }
}

export function getStatusMeta(status) {
  if (status === 'verified') {
    return {
      label: 'Supported',
      shortLabel: 'Verified',
      pillClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      spanClass: 'bg-emerald-100/80 text-emerald-950 border-b-2 border-emerald-500 hover:bg-emerald-200/80',
      dotColor: '#16A34A',
    }
  }
  if (status === 'hallucinated') {
    return {
      label: 'Contradicted',
      shortLabel: 'Hallucinated',
      pillClass: 'bg-rose-50 text-rose-700 border-rose-200',
      spanClass: 'bg-rose-100/85 text-rose-950 border-b-2 border-rose-500 hover:bg-rose-200/85',
      dotColor: '#DC2626',
    }
  }
  return {
    label: 'Uncertain',
    shortLabel: 'Uncertain',
    pillClass: 'bg-amber-50 text-amber-700 border-amber-200',
    spanClass: 'bg-amber-100/85 text-amber-950 border-b-2 border-amber-500 hover:bg-amber-200/85',
    dotColor: '#D97706',
  }
}

export function getQualityMeta(quality) {
  if (quality === 'high') return 'bg-emerald-50 text-emerald-700 border-emerald-200'
  if (quality === 'low') return 'bg-rose-50 text-rose-700 border-rose-200'
  if (quality === 'document evidence') return 'bg-orange-50 text-[#E98242] border-orange-200'
  return 'bg-amber-50 text-amber-700 border-amber-200'
}

export function getReliabilityLabel(score) {
  if (score >= 80) return { text: 'High Support', color: 'text-emerald-700 bg-emerald-50 border-emerald-200' }
  if (score >= 50) return { text: 'Mixed Support', color: 'text-amber-700 bg-amber-50 border-amber-200' }
  return { text: 'Low Support', color: 'text-rose-700 bg-rose-50 border-rose-200' }
}
