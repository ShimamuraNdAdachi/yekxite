/**
 * components/RequireRole.tsx — 基于角色的路由守卫组件
 *
 * 包裹需要特定角色才能访问的路由：
 * - 未登录 → 重定向到 /login
 * - 已登录但用户信息尚未加载完 → 渲染加载态（而非直接重定向，否则 admin 也进不来）
 * - 加载失败 → 展示错误与重试
 * - 已登录但角色不符 → 重定向到首页 /
 */

import { Navigate } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { useCurrentUser } from '../hooks/useCurrentUser'
import Spinner from './Spinner'
import ErrorAlert from './ErrorAlert'
import type { UserRole } from '../types'

export default function RequireRole({
  role,
  children,
}: {
  role: UserRole
  children: React.ReactNode
}) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const { user, status, retry } = useCurrentUser()

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  // 用户信息未知时不能判定角色：frontend-issues.md F1
  if (!user && (status === 'idle' || status === 'loading')) {
    return <Spinner label="正在加载用户信息…" />
  }

  if (!user && status === 'error') {
    return (
      <div className="max-w-xl mx-auto mt-8">
        <ErrorAlert message="加载用户信息失败，无法校验访问权限" onRetry={retry} />
      </div>
    )
  }

  if (user?.role !== role) {
    return <Navigate to="/" replace />
  }

  return <>{children}</>
}
