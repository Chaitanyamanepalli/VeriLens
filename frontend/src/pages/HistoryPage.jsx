import { useEffect, useState } from 'react'
import {
  History,
  Trash2,
  ArrowUpRight,
  Clock,
  Search,
  Star,
  Pencil,
  Check,
  X,
  Download,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import {
  bulkDeleteAnalyses,
  deleteAnalysis,
  getAnalysis,
  listAnalyses,
  renameAnalysis,
  toggleFavoriteAnalysis,
} from '../api/endpoints'
import { exportAnalysisMarkdown } from '../utils/exportReport'

export default function HistoryPage({ onLoadAnalysis }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [modeFilter, setModeFilter] = useState('')
  const [verdictFilter, setVerdictFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [favoritesOnly, setFavoritesOnly] = useState(false)
  const [sortOrder, setSortOrder] = useState('newest')

  const [selectedIds, setSelectedIds] = useState([])
  const [editingId, setEditingId] = useState(null)
  const [editTitle, setEditTitle] = useState('')
  const [error, setError] = useState(null)
  const navigate = useNavigate()

  const load = () => {
    setLoading(true)
    setError(null)
    const params = {
      limit: 100,
      sort: sortOrder,
      favorites_only: favoritesOnly,
    }
    if (search.trim()) params.search = search.trim()
    if (modeFilter) params.mode = modeFilter
    if (verdictFilter) params.verdict = verdictFilter
    if (dateFrom) params.date_from = dateFrom
    if (dateTo) params.date_to = dateTo

    listAnalyses(params)
      .then((res) => {
        setItems(res)
        setSelectedIds([])
      })
      .catch((err) => setError(err.message || 'Failed to load history'))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [modeFilter, verdictFilter, dateFrom, dateTo, favoritesOnly, sortOrder])

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    load()
  }

  const handleOpen = async (id) => {
    const full = await getAnalysis(id)
    onLoadAnalysis(full)
    navigate(`/verify?analysis=${id}`)
  }

  const handleExport = async (id) => {
    try {
      const full = await getAnalysis(id)
      exportAnalysisMarkdown(full)
    } catch (err) {
      setError(err.message || 'Failed to export report')
    }
  }

  const handleDelete = async (id) => {
    await deleteAnalysis(id)
    setItems((prev) => prev.filter((x) => x.analysis_id !== id))
    setSelectedIds((prev) => prev.filter((x) => x !== id))
  }

  const handleBulkDelete = async () => {
    if (!selectedIds.length) return
    if (!window.confirm(`Delete ${selectedIds.length} selected analyses permanently?`)) return
    await bulkDeleteAnalyses(selectedIds)
    load()
  }

  const handleToggleFavorite = async (item) => {
    const next = !item.is_favorite
    await toggleFavoriteAnalysis(item.analysis_id, next)
    setItems((prev) =>
      prev.map((x) => (x.analysis_id === item.analysis_id ? { ...x, is_favorite: next } : x)),
    )
  }

  const handleStartRename = (item) => {
    setEditingId(item.analysis_id)
    setEditTitle(item.title || item.prompt.slice(0, 80))
  }

  const handleSaveRename = async (id) => {
    if (!editTitle.trim()) return
    await renameAnalysis(id, editTitle.trim())
    setItems((prev) =>
      prev.map((x) => (x.analysis_id === id ? { ...x, title: editTitle.trim() } : x)),
    )
    setEditingId(null)
  }

  const toggleSelect = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
            <History className="w-6 h-6 text-[#E98242]" />
            Verification History
          </h1>
          <p className="text-sm text-[#777777] mt-1">
            Search, filter, favorite, rename, export, or bulk-manage your private verification history.
          </p>
        </div>
        {selectedIds.length > 0 && (
          <button
            type="button"
            onClick={handleBulkDelete}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-red-600 text-white text-xs font-semibold hover:bg-red-700"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Delete Selected ({selectedIds.length})
          </button>
        )}
      </div>

      {/* Filters Toolbar */}
      <form
        onSubmit={handleSearchSubmit}
        className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft flex flex-wrap items-center gap-3 text-xs"
      >
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-[#777777] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search prompts or titles..."
            className="w-full pl-9 pr-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7] focus:outline-none focus:border-[#E98242]"
          />
        </div>
        <select
          value={modeFilter}
          onChange={(e) => setModeFilter(e.target.value)}
          className="px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7]"
          aria-label="Filter by mode"
        >
          <option value="">All Modes</option>
          <option value="web">Web Mode</option>
          <option value="pdf">PDF Mode</option>
        </select>
        <select
          value={verdictFilter}
          onChange={(e) => setVerdictFilter(e.target.value)}
          className="px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7]"
          aria-label="Filter by verdict"
        >
          <option value="">All Verdicts</option>
          <option value="verified">Fully Verified</option>
          <option value="uncertain">Needs Review</option>
          <option value="hallucinated">Hallucinations Found</option>
        </select>
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          className="px-2.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7]"
          aria-label="From date"
        />
        <input
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
          className="px-2.5 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7]"
          aria-label="To date"
        />
        <select
          value={sortOrder}
          onChange={(e) => setSortOrder(e.target.value)}
          className="px-3 py-2 rounded-xl border border-[#ECE8E3] bg-[#FAF9F7]"
          aria-label="Sort order"
        >
          <option value="newest">Newest First</option>
          <option value="oldest">Oldest First</option>
        </select>
        <button
          type="button"
          onClick={() => setFavoritesOnly((f) => !f)}
          className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border font-semibold ${
            favoritesOnly
              ? 'border-[#E98242] bg-[#FFF4ED] text-[#E98242]'
              : 'border-[#ECE8E3] bg-[#FAF9F7] text-[#555555]'
          }`}
        >
          <Star className={`w-3.5 h-3.5 ${favoritesOnly ? 'fill-[#E98242]' : ''}`} />
          Favorites
        </button>
        <button
          type="submit"
          className="px-3.5 py-2 rounded-xl bg-[#E98242] text-white font-semibold hover:bg-[#d87334]"
        >
          Apply
        </button>
      </form>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 text-sm text-[#777777]">
          Loading saved analyses...
        </div>
      ) : items.length === 0 ? (
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-8 text-center text-sm text-[#777777]">
          No verification runs match your current filters.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.analysis_id}
              className="bg-white border border-[#ECE8E3] rounded-2xl p-4 shadow-soft flex flex-col sm:flex-row sm:items-center justify-between gap-4"
            >
              <div className="flex items-start gap-3 min-w-0 flex-1">
                <input
                  type="checkbox"
                  checked={selectedIds.includes(item.analysis_id)}
                  onChange={() => toggleSelect(item.analysis_id)}
                  className="mt-1 rounded border-[#ECE8E3] text-[#E98242] focus:ring-[#E98242]"
                  aria-label={`Select ${item.title || item.prompt}`}
                />
                <div className="space-y-1 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-2 py-0.5 rounded-md text-[11px] font-semibold uppercase bg-[#FFF4ED] text-[#E98242]">
                      {item.mode}
                    </span>
                    <span className="text-xs text-[#777777]">
                      {item.provider}/{item.model}
                    </span>
                    <span className="text-xs text-[#777777] flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {(item.total_duration_ms / 1000).toFixed(2)}s
                    </span>
                    <span className="text-[11px] text-[#777777]">
                      {new Date(item.created_at).toLocaleString()}
                    </span>
                  </div>

                  {editingId === item.analysis_id ? (
                    <div className="flex items-center gap-2 pt-0.5">
                      <input
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        className="flex-1 px-2.5 py-1 rounded-lg border border-[#E98242] text-sm font-semibold"
                      />
                      <button
                        type="button"
                        onClick={() => handleSaveRename(item.analysis_id)}
                        className="p-1 text-emerald-700 hover:bg-emerald-50 rounded"
                        aria-label="Confirm rename"
                      >
                        <Check className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="p-1 text-[#777777] hover:bg-neutral-100 rounded"
                        aria-label="Cancel rename"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  ) : (
                    <p className="font-semibold text-sm text-[#252525] truncate">
                      {item.title || item.prompt}
                    </p>
                  )}

                  {item.title && item.title !== item.prompt && (
                    <p className="text-xs text-[#777777] truncate">{item.prompt}</p>
                  )}

                  <div className="flex flex-wrap items-center gap-3 text-xs text-[#777777]">
                    <span>
                      Score: <strong className="text-[#252525]">{item.overall_trust_score}%</strong>
                    </span>
                    <span className="text-emerald-700">{item.verified_count} Verified</span>
                    <span className="text-amber-700">{item.uncertain_count} Uncertain</span>
                    <span className="text-rose-700">{item.hallucinated_count} Contradicted</span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={() => handleToggleFavorite(item)}
                  className="p-2 rounded-xl border border-[#ECE8E3] hover:border-[#E98242]"
                  title={item.is_favorite ? 'Remove favorite' : 'Favorite analysis'}
                >
                  <Star
                    className={`w-4 h-4 ${
                      item.is_favorite ? 'text-[#E98242] fill-[#E98242]' : 'text-[#777777]'
                    }`}
                  />
                </button>
                <button
                  type="button"
                  onClick={() => handleStartRename(item)}
                  className="p-2 rounded-xl border border-[#ECE8E3] text-[#777777] hover:border-[#E98242]"
                  title="Rename analysis"
                >
                  <Pencil className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => handleExport(item.analysis_id)}
                  className="p-2 rounded-xl border border-[#ECE8E3] text-[#777777] hover:border-[#E98242]"
                  title="Export Markdown report"
                >
                  <Download className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => handleOpen(item.analysis_id)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334]"
                >
                  <span>Open</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => handleDelete(item.analysis_id)}
                  className="p-2 rounded-xl border border-[#ECE8E3] text-[#777777] hover:text-rose-600 hover:border-rose-200"
                  aria-label="Delete analysis"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
