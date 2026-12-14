export function exportAnalysisMarkdown(analysis) {
  if (!analysis) return
  const lines = [
    `# VeriLens Verification Report`,
    ``,
    `- **Analysis ID**: \`${analysis.analysis_id}\``,
    `- **Prompt**: ${analysis.prompt}`,
    `- **Grounding Mode**: ${analysis.mode.toUpperCase()} (${analysis.evidence_origin})`,
    `- **Generator**: ${analysis.provider} / ${analysis.model}`,
    `- **Verifier**: ${analysis.verifier_provider} / ${analysis.verifier_model}`,
    `- **Evidence Support Score**: ${analysis.overall_trust_score}%`,
    `- **Counts**: ${analysis.verified_count} Verified, ${analysis.uncertain_count} Uncertain, ${analysis.hallucinated_count} Hallucinated`,
    `- **Duration**: ${analysis.total_duration_ms} ms`,
    ``,
    `> ${analysis.limitation_notice}`,
    ``,
    `## Claims Breakdown`,
    ``,
  ]

  for (const c of analysis.sentences || []) {
    lines.push(`### C${c.order}: ${c.current_text}`)
    lines.push(`- **Status**: ${c.status} (${c.confidence}% evidence confidence estimate)`)
    if (c.is_healed) {
      lines.push(`- **Healed**: Yes (reverified: ${c.healed_reverified ? 'Yes' : 'No'})`)
      lines.push(`- **Original Text**: ${c.original_text}`)
    }
    lines.push(`- **Resolved Claim**: ${c.resolved_claim}`)
    lines.push(`- **Judge Rationale**: ${c.verdict_rationale}`)
    lines.push(`- **Defender**: ${c.defender_summary}`)
    lines.push(`- **Skeptic**: ${c.skeptic_summary}`)
    if (c.sources?.length) {
      lines.push(`- **Evidence**:`)
      for (const s of c.sources) {
        const ref = s.url ? s.url : `PDF Page ${s.page_number}, Chunk ${s.chunk_id}`
        lines.push(`  - [${s.id}] **${s.title}** (${s.source_quality}) — ${ref}`)
      }
    }
    lines.push(``)
  }

  const blob = new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `verilens-report-${analysis.analysis_id.slice(0, 8)}.md`
  a.click()
  URL.revokeObjectURL(url)
}
