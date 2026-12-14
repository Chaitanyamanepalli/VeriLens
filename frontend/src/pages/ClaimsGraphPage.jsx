import { useState } from 'react'
import { Share2, ArrowRight } from 'lucide-react'
import { getStatusMeta } from '../utils/trustScore'

const EDGE_COLORS = {
  dependency: { stroke: '#E98242', dash: undefined, label: 'Dependency' },
  contradiction: { stroke: '#DC2626', dash: '6 4', label: 'Contradiction' },
  shared_evidence: { stroke: '#4F46E5', dash: '2 4', label: 'Shared Evidence' },
}

export default function ClaimsGraphPage({ analysis }) {
  const [selectedId, setSelectedId] = useState(null)

  if (!analysis) {
    return (
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-8 text-center text-sm text-[#777777]">
        Run a verification on the main workspace first to inspect its Claim Dependency & Relationship Graph.
      </div>
    )
  }

  const claims = analysis.sentences || []
  const edges = analysis.relationships || []
  const activeClaimId = selectedId || claims[0]?.id || null

  // Circular layout coordinates inside 760x340 SVG viewBox
  const cx = 380
  const cy = 170
  const rx = claims.length <= 2 ? 170 : 240
  const ry = claims.length <= 2 ? 40 : 115

  const positions = {}
  claims.forEach((c, idx) => {
    const angle = (2 * Math.PI * idx) / Math.max(1, claims.length) - Math.PI / 2
    positions[c.id] = {
      x: Math.round(cx + rx * Math.cos(angle)),
      y: Math.round(cy + ry * Math.sin(angle)),
    }
  })

  const filteredEdges = activeClaimId
    ? edges.filter((e) => e.source_claim_id === activeClaimId || e.target_claim_id === activeClaimId)
    : edges

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <Share2 className="w-6 h-6 text-[#E98242]" />
          Claims Dependency & Relationship Graph
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Interactive visualization of atomic claims and typed edges (Dependency, Contradiction, Shared Evidence). Click a node to inspect connected claims.
        </p>
      </div>

      {/* Interactive SVG Node-Link Graph */}
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-bold text-sm text-[#252525]">Interactive Claim Network</h2>
          <div className="flex flex-wrap items-center gap-3 text-xs text-[#777777]">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-4 h-0.5 bg-[#E98242] inline-block" /> Dependency
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-4 h-0.5 border-t-2 border-dashed border-rose-600 inline-block" /> Contradiction
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-4 h-0.5 border-t-2 border-dotted border-indigo-600 inline-block" /> Shared Evidence
            </span>
          </div>
        </div>

        <div className="bg-[#FAF9F7] border border-[#ECE8E3] rounded-xl overflow-hidden">
          <svg viewBox="0 0 760 340" className="w-full h-72 sm:h-80">
            <defs>
              <marker id="arrow-dep" markerWidth="8" markerHeight="8" refX="18" refY="4" orient="auto">
                <path d="M0,0 L8,4 L0,8 Z" fill="#E98242" />
              </marker>
              <marker id="arrow-con" markerWidth="8" markerHeight="8" refX="18" refY="4" orient="auto">
                <path d="M0,0 L8,4 L0,8 Z" fill="#DC2626" />
              </marker>
            </defs>

            {/* Edges */}
            {edges.map((edge) => {
              const p1 = positions[edge.source_claim_id]
              const p2 = positions[edge.target_claim_id]
              if (!p1 || !p2) return null
              const style = EDGE_COLORS[edge.type] || EDGE_COLORS.dependency
              const highlighted =
                !activeClaimId ||
                edge.source_claim_id === activeClaimId ||
                edge.target_claim_id === activeClaimId
              const marker =
                edge.type === 'dependency'
                  ? 'url(#arrow-dep)'
                  : edge.type === 'contradiction'
                  ? 'url(#arrow-con)'
                  : undefined

              return (
                <g key={edge.id} opacity={highlighted ? 0.95 : 0.25}>
                  <line
                    x1={p1.x}
                    y1={p1.y}
                    x2={p2.x}
                    y2={p2.y}
                    stroke={style.stroke}
                    strokeWidth={highlighted ? 2.5 : 1.5}
                    strokeDasharray={style.dash}
                    markerEnd={marker}
                  />
                </g>
              )
            })}

            {/* Nodes */}
            {claims.map((c) => {
              const pos = positions[c.id]
              const meta = getStatusMeta(c.status)
              const isSelected = c.id === activeClaimId
              return (
                <g
                  key={c.id}
                  transform={`translate(${pos.x}, ${pos.y})`}
                  onClick={() => setSelectedId(c.id)}
                  className="cursor-pointer"
                >
                  <circle
                    r={isSelected ? 26 : 22}
                    fill="#FFFFFF"
                    stroke={isSelected ? '#E98242' : meta.dotColor}
                    strokeWidth={isSelected ? 4 : 2.5}
                  />
                  <text
                    textAnchor="middle"
                    dy="4"
                    fontSize="12"
                    fontWeight="700"
                    fill="#252525"
                  >
                    C{c.order}
                  </text>
                  <text
                    textAnchor="middle"
                    y="38"
                    fontSize="10"
                    fontWeight="600"
                    fill="#777777"
                  >
                    {meta.shortLabel} ({c.confidence}%)
                  </text>
                </g>
              )
            })}
          </svg>
        </div>
      </div>

      {/* Claim Node Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {claims.map((c) => {
          const meta = getStatusMeta(c.status)
          const isSelected = c.id === activeClaimId
          return (
            <button
              key={c.id}
              type="button"
              onClick={() => setSelectedId(c.id)}
              className={`text-left bg-white border rounded-2xl p-4 shadow-soft space-y-2 transition-colors ${
                isSelected ? 'border-[#E98242] ring-2 ring-[#E98242]/20' : 'border-[#ECE8E3]'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className={`px-2 py-0.5 rounded-md text-xs font-bold border ${meta.pillClass}`}>
                  C{c.order} ({c.id})
                </span>
                <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${meta.pillClass}`}>
                  {meta.label} • {c.confidence}%
                </span>
              </div>
              <p className="text-sm font-medium text-[#252525]">{c.resolved_claim}</p>
            </button>
          )
        })}
      </div>

      {/* Typed Edges */}
      <div className="bg-white border border-[#ECE8E3] rounded-2xl p-5 shadow-card space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-bold text-sm text-[#252525]">
            Relationship Edges ({filteredEdges.length} shown of {edges.length} total)
          </h2>
          {selectedId && (
            <button
              type="button"
              onClick={() => setSelectedId(null)}
              className="text-xs text-[#E98242] font-semibold hover:underline"
            >
              Show All Edges
            </button>
          )}
        </div>
        {filteredEdges.length ? (
          <div className="space-y-2.5">
            {filteredEdges.map((e) => (
              <div key={e.id} className="border border-[#ECE8E3] rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 bg-[#FAF9F7]">
                <div className="flex items-center gap-2 text-xs font-bold text-[#252525]">
                  <span className="px-2 py-0.5 rounded bg-white border border-[#ECE8E3]">{e.source_claim_id}</span>
                  <ArrowRight className="w-4 h-4 text-[#E98242]" />
                  <span className="px-2 py-0.5 rounded bg-white border border-[#ECE8E3]">{e.target_claim_id}</span>
                  <span className="ml-2 px-2 py-0.5 rounded-full bg-[#FFF4ED] text-[#E98242] uppercase text-[10px]">
                    {e.type.replace('_', ' ')}
                  </span>
                </div>
                <p className="text-xs text-[#777777]">{e.explanation} ({e.confidence}%)</p>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-[#777777]">
            No cross-claim dependencies, contradictions, or shared-evidence edges were detected for the selected view.
          </p>
        )}
      </div>
    </div>
  )
}
