import { useEffect, useState } from 'react'
import { Bell, CheckCheck, Trash2, CheckCircle2, Loader2 } from 'lucide-react'
import {
  deleteNotification,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../api/endpoints'

export default function NotificationsPage({ onCountChange }) {
  const [data, setData] = useState({ unread_count: 0, items: [] })
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const res = await listNotifications(100)
      setData(res)
      onCountChange?.(res.unread_count)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleMarkRead = async (id) => {
    await markNotificationRead(id)
    load()
  }

  const handleMarkAll = async () => {
    await markAllNotificationsRead()
    load()
  }

  const handleDelete = async (id) => {
    await deleteNotification(id)
    load()
  }

  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
            <Bell className="w-6 h-6 text-[#E98242]" />
            Notifications
          </h1>
          <p className="text-sm text-[#777777] mt-1">
            Verification completions, PDF processing events, usage warnings, and security alerts.
          </p>
        </div>
        {data.unread_count > 0 && (
          <button
            type="button"
            onClick={handleMarkAll}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334]"
          >
            <CheckCheck className="w-4 h-4" />
            Mark All Read ({data.unread_count})
          </button>
        )}
      </div>

      {loading ? (
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-6 flex items-center gap-2 text-sm text-[#777777]">
          <Loader2 className="w-4 h-4 animate-spin text-[#E98242]" />
          Loading notifications...
        </div>
      ) : data.items.length === 0 ? (
        <div className="bg-white border border-[#ECE8E3] rounded-2xl p-8 text-center text-sm text-[#777777]">
          You have no notifications right now.
        </div>
      ) : (
        <div className="space-y-2.5">
          {data.items.map((n) => (
            <div
              key={n.id}
              className={`rounded-2xl border p-4 flex items-start justify-between gap-4 transition-colors ${
                n.is_read
                  ? 'bg-white border-[#ECE8E3]'
                  : 'bg-[#FFF9F4] border-[#E98242]/50 shadow-soft'
              }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  {!n.is_read && <span className="w-2 h-2 rounded-full bg-[#E98242]" />}
                  <span className="text-sm font-bold text-[#252525]">{n.title}</span>
                  <span className="text-[11px] px-2 py-0.5 rounded-full bg-[#FAF9F7] border border-[#ECE8E3] text-[#777777]">
                    {n.type}
                  </span>
                </div>
                <p className="text-xs text-[#555555]">{n.message}</p>
                <div className="text-[11px] text-[#777777]">
                  {new Date(n.created_at).toLocaleString()}
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {!n.is_read && (
                  <button
                    type="button"
                    onClick={() => handleMarkRead(n.id)}
                    className="p-1.5 rounded-lg border border-[#ECE8E3] hover:border-[#E98242] text-emerald-700"
                    title="Mark as read"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleDelete(n.id)}
                  className="p-1.5 rounded-lg border border-[#ECE8E3] hover:border-red-300 text-red-600"
                  title="Delete notification"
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
