import { useEffect, useState } from 'react'
import { X, FileText, ChevronLeft, ChevronRight } from 'lucide-react'
import { getDocumentDetail } from '../../api/endpoints'

export default function PdfViewerModal({ source, onClose }) {
  const [doc, setDoc] = useState(null)
  const [activePage, setActivePage] = useState(source?.page_number || 1)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!source?.document_id) return
    setLoading(true)
    setActivePage(source.page_number || 1)
    getDocumentDetail(source.document_id)
      .then((data) => setDoc(data))
      .finally(() => setLoading(false))
  }, [source])

  if (!source) return null

  const pageChunks = (doc?.chunks || []).filter((c) => c.page_number === activePage)

  const highlightText = (text, snippet) => {
    if (!snippet) return text
    const probe = snippet.slice(0, 60).trim()
    const idx = text.toLowerCase().indexOf(probe.toLowerCase())
    if (idx === -1) return text
    const before = text.slice(0, idx)
    const match = text.slice(idx, idx + snippet.length)
    const after = text.slice(idx + snippet.length)
    return (
      <>
        {before}
        <mark className="bg-[#FFF4ED] border-b-2 border-[#E98242] text-[#252525] px-0.5 rounded">
          {match}
        </mark>
        {after}
      </>
    )
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
      <div className="bg-white border border-[#ECE8E3] rounded-2xl max-w-3xl w-full max-h-[85vh] flex flex-col shadow-xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#ECE8E3]">
          <div className="flex items-center gap-2.5">
            <FileText className="w-5 h-5 text-[#E98242]" />
            <div>
              <h3 className="font-bold text-sm text-[#252525]">{doc?.filename || source.title}</h3>
              <p className="text-xs text-[#777777]">
                Page {activePage} of {doc?.page_count || '?'} • Evidence Chunk {source.chunk_id}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={activePage <= 1}
              onClick={() => setActivePage((p) => Math.max(1, p - 1))}
              className="p-1.5 rounded-lg border border-[#ECE8E3] disabled:opacity-40"
              aria-label="Previous PDF page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-xs font-semibold px-2">Page {activePage}</span>
            <button
              type="button"
              disabled={doc && activePage >= doc.page_count}
              onClick={() => setActivePage((p) => p + 1)}
              className="p-1.5 rounded-lg border border-[#ECE8E3] disabled:opacity-40"
              aria-label="Next PDF page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg border border-[#ECE8E3] text-[#777777] hover:text-[#252525] ml-2"
              aria-label="Close PDF viewer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="p-5 overflow-y-auto space-y-4 bg-[#FAF9F7] flex-1">
          {loading ? (
            <div className="text-sm text-[#777777]">Loading extracted PDF page...</div>
          ) : pageChunks.length ? (
            pageChunks.map((chunk) => (
              <div
                key={chunk.id}
                className={`p-4 rounded-xl border bg-white text-sm leading-relaxed ${
                  chunk.id === source.chunk_id ? 'border-[#E98242] ring-2 ring-[#E98242]/20' : 'border-[#ECE8E3]'
                }`}
              >
                <div className="text-[11px] font-semibold text-[#777777] mb-1.5">
                  Chunk {chunk.chunk_index + 1} (Page {chunk.page_number})
                </div>
                <p className="text-[#252525]">
                  {chunk.id === source.chunk_id ? highlightText(chunk.text, source.snippet) : chunk.text}
                </p>
              </div>
            ))
          ) : (
            <div className="text-sm text-[#777777]">No extractable text chunks on page {activePage}.</div>
          )}
        </div>
      </div>
    </div>
  )
}
