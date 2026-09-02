/**
 * pages/AdminUsersPage.tsx — 用户管理页（仅 admin）
 *
 * 分页展示所有用户，并允许 admin 修改用户角色（admin / user / guest）。
 */

import { useEffect, useState } from 'react'
import { userApi } from '../api/user'
import type { UserAdminItem, UserRole } from '../types'

const ROLE_OPTIONS: UserRole[] = ['admin', 'user', 'guest']
const PAGE_SIZE = 10

export default function AdminUsersPage() {
  const [users, setUsers] = useState<UserAdminItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)

  const fetchUsers = () => {
    setLoading(true)
    userApi
      .listUsers(page, PAGE_SIZE)
      .then((res) => {
        if (res.success && res.data) {
          setUsers(res.data.items)
          setTotal(res.data.total)
        }
      })
      .catch(() => setError('Failed to load users'))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchUsers()
  }, [page])

  const handleRoleChange = async (userId: string, role: UserRole) => {
    setError('')
    try {
      const res = await userApi.updateUserRole(userId, role)
      if (res.success && res.data) {
        setUsers((prev) => prev.map((u) => (u.id === userId ? res.data! : u)))
      } else {
        setError(res.message || 'Update failed')
      }
    } catch {
      setError('Update failed')
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div>
      <h1 className="text-3xl font-bold text-gray-900 mb-8">User Management</h1>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm mb-4">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-20">
          <div className="animate-spin h-8 w-8 border-4 border-purple-500 border-t-transparent rounded-full" />
        </div>
      ) : (
        <>
          <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 text-gray-500 text-left">
                <tr>
                  <th className="px-4 py-3 font-medium">User</th>
                  <th className="px-4 py-3 font-medium">Email</th>
                  <th className="px-4 py-3 font-medium">Role</th>
                  <th className="px-4 py-3 font-medium">Joined</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 text-gray-900">
                      <div className="font-medium">{u.nick_name || u.user_name || '-'}</div>
                      {u.nick_name && <div className="text-xs text-gray-400">{u.user_name}</div>}
                    </td>
                    <td className="px-4 py-3 text-gray-600">{u.email || '-'}</td>
                    <td className="px-4 py-3">
                      <select
                        value={u.role}
                        onChange={(e) => handleRoleChange(u.id, e.target.value as UserRole)}
                        className="border border-gray-300 rounded-lg px-2 py-1 text-sm bg-white"
                      >
                        {ROLE_OPTIONS.map((role) => (
                          <option key={role} value={role}>
                            {role}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3 text-gray-500">
                      {new Date(u.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* 分页 */}
          <div className="flex items-center justify-between mt-4 text-sm">
            <span className="text-gray-500">
              Page {page} of {totalPages} ({total} users)
            </span>
            <div className="flex gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="px-3 py-1.5 rounded-lg border border-gray-300 text-gray-600 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-gray-50"
              >
                Prev
              </button>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="px-3 py-1.5 rounded-lg border border-gray-300 text-gray-600 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-gray-50"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
