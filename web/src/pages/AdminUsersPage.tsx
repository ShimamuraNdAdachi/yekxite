/**
 * pages/AdminUsersPage.tsx — 用户管理页（仅 admin）
 *
 * 分页展示所有用户，并允许 admin 修改用户角色（admin / user / guest）。
 * 加载失败展示错误与重试；角色修改失败保留服务端返回的文案（frontend-issues.md F8）。
 */

import { useEffect, useState } from 'react'
import { userApi } from '../api/user'
import { getErrorMessage } from '../utils/http'
import ErrorAlert from '../components/ErrorAlert'
import Spinner from '../components/Spinner'
import type { UserAdminItem, UserRole } from '../types'

const ROLE_OPTIONS: UserRole[] = ['admin', 'user', 'guest']
const PAGE_SIZE = 10

export default function AdminUsersPage() {
  const [users, setUsers] = useState<UserAdminItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    let cancelled = false

    userApi
      .listUsers(page, PAGE_SIZE)
      .then((res) => {
        if (cancelled) return
        if (res.success && res.data) {
          setUsers(res.data.items)
          setTotal(res.data.total)
          setError('')
        } else {
          setError(res.message || 'Failed to load users')
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(getErrorMessage(err, 'Failed to load users'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [page, reloadToken])

  const retry = () => {
    setError('')
    setLoading(true)
    setReloadToken((token) => token + 1)
  }

  const handleRoleChange = async (userId: string, role: UserRole) => {
    setError('')
    try {
      const res = await userApi.updateUserRole(userId, role)
      if (res.success && res.data) {
        const updated = res.data
        setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)))
      } else {
        setError(res.message || 'Update failed')
      }
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Update failed'))
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div>
      <h1 className="text-3xl font-bold text-gray-900 mb-8">User Management</h1>

      <ErrorAlert message={error} onRetry={retry} />

      {loading ? (
        <Spinner label="正在加载用户列表…" />
      ) : (
        <>
          <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 text-gray-500 text-left">
                <tr>
                  <th scope="col" className="px-4 py-3 font-medium">User</th>
                  <th scope="col" className="px-4 py-3 font-medium">Email</th>
                  <th scope="col" className="px-4 py-3 font-medium">Role</th>
                  <th scope="col" className="px-4 py-3 font-medium">Joined</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {users.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-gray-400">
                      No users
                    </td>
                  </tr>
                ) : (
                  users.map((u) => (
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
                          aria-label={`${u.nick_name || u.user_name || u.id} 的角色`}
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
                  ))
                )}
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
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="px-3 py-1.5 rounded-lg border border-gray-300 text-gray-600 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-gray-50"
              >
                Prev
              </button>
              <button
                type="button"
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
