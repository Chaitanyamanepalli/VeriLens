import { useEffect, useState } from 'react'
import { Users, Search, Trash2, Shield, Ban, CheckCircle2 } from 'lucide-react'
import { deleteAdminUser, listAdminUsers, updateAdminUser } from '../../api/endpoints'
import { useAuth } from '../../context/AuthContext'

export default function AdminUsersPage() {
  const { user: currentAdmin } = useAuth()
  const [users, setUsers] = useState([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)

  const load = async () => {
    setErr(null)
    try {
      const list = await listAdminUsers({ search, status: statusFilter })
      setUsers(list)
    } catch (e) {
      setErr(e.message || 'Failed to load users')
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter])

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    load()
  }

  const toggleActive = async (target) => {
    setMsg(null)
    setErr(null)
    try {
      await updateAdminUser(target.id, { is_active: !target.is_active })
      setMsg(`Updated account status for ${target.email}.`)
      load()
    } catch (e) {
      setErr(e.message)
    }
  }

  const toggleRole = async (target) => {
    setMsg(null)
    setErr(null)
    const nextRole = target.role === 'admin' ? 'user' : 'admin'
    try {
      await updateAdminUser(target.id, { role: nextRole })
      setMsg(`Changed ${target.email} role to ${nextRole}.`)
      load()
    } catch (e) {
      setErr(e.message)
    }
  }

  const handleDelete = async (target) => {
    if (!window.confirm(`Permanently delete ${target.email} and all owned data?`)) return
    setMsg(null)
    setErr(null)
    try {
      await deleteAdminUser(target.id)
      setMsg(`Deleted user ${target.email}.`)
      load()
    } catch (e) {
      setErr(e.message)
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-[#252525] flex items-center gap-2.5">
          <Users className="w-6 h-6 text-[#E98242]" />
          User Management
        </h1>
        <p className="text-sm text-[#777777] mt-1">
          Search registered users, manage roles, activate or suspend accounts, and review resource usage.
        </p>
      </div>

      {msg && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs text-emerald-900">{msg}</div>}
      {err && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">{err}</div>}

      <form onSubmit={handleSearchSubmit} className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-[#777777] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name or email..."
            className="w-full pl-9 pr-3 py-2 rounded-xl border border-[#ECE8E3] bg-white text-xs focus:outline-none focus:border-[#E98242]"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-xl border border-[#ECE8E3] bg-white text-xs"
        >
          <option value="all">All Statuses</option>
          <option value="active">Active Only</option>
          <option value="inactive">Suspended Only</option>
          <option value="unverified">Unverified Only</option>
        </select>
        <button
          type="submit"
          className="px-4 py-2 rounded-xl bg-[#E98242] text-white text-xs font-semibold hover:bg-[#d87334]"
        >
          Search
        </button>
      </form>

      <div className="bg-white border border-[#ECE8E3] rounded-2xl shadow-card overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-[#ECE8E3] text-[#777777] bg-[#FAF9F7]">
              <th className="py-3 px-4 font-semibold">User</th>
              <th className="py-3 px-4 font-semibold">Role</th>
              <th className="py-3 px-4 font-semibold">Status</th>
              <th className="py-3 px-4 font-semibold">Usage</th>
              <th className="py-3 px-4 font-semibold">Joined</th>
              <th className="py-3 px-4 text-right font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#ECE8E3]">
            {users.map((u) => {
              const isSelf = u.id === currentAdmin?.id
              return (
                <tr key={u.id} className="hover:bg-[#FAF9F7]">
                  <td className="py-3 px-4">
                    <div className="font-semibold text-[#252525]">{u.full_name}</div>
                    <div className="text-[#777777]">{u.email}</div>
                  </td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full border border-[#ECE8E3] bg-[#FAF9F7] font-semibold uppercase text-[11px]">
                      {u.role}
                    </span>
                  </td>
                  <td className="py-3 px-4 space-x-1">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                      }`}
                    >
                      {u.is_active ? 'Active' : 'Suspended'}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        u.is_verified ? 'bg-blue-50 text-blue-700' : 'bg-amber-50 text-amber-700'
                      }`}
                    >
                      {u.is_verified ? 'Verified' : 'Unverified'}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-[#555555]">
                    {u.analyses_count} analyses &bull; {u.pdfs_count} PDFs
                  </td>
                  <td className="py-3 px-4 text-[#777777]">
                    {new Date(u.created_at).toLocaleDateString()}
                  </td>
                  <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                    <button
                      type="button"
                      disabled={isSelf}
                      onClick={() => toggleRole(u)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#ECE8E3] hover:border-[#E98242] disabled:opacity-40"
                      title="Toggle admin/user role"
                    >
                      <Shield className="w-3.5 h-3.5" />
                      {u.role === 'admin' ? 'Demote' : 'Make Admin'}
                    </button>
                    <button
                      type="button"
                      disabled={isSelf}
                      onClick={() => toggleActive(u)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#ECE8E3] hover:border-[#E98242] disabled:opacity-40"
                    >
                      {u.is_active ? <Ban className="w-3.5 h-3.5 text-amber-600" /> : <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />}
                      {u.is_active ? 'Suspend' : 'Activate'}
                    </button>
                    <button
                      type="button"
                      disabled={isSelf}
                      onClick={() => handleDelete(u)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-red-200 text-red-600 hover:bg-red-50 disabled:opacity-40"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
