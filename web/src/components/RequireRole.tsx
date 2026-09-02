/**
 * components/RequireRole.tsx — 基于角色的路由守卫组件
 *
 * 包裹需要特定角色才能访问的路由：
 * - 未登录 → 重定向到 /login
 * - 已登录但角色不符 → 重定向到首页 /
 */

import { Navigate } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import type { UserRole } from '../types'

export default function RequireRole({
  role,
  children,
}: {
  role: UserRole
  children: React.ReactNode
}) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const user = useAuthStore((s) => s.user)

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (user?.role !== role) {
    return <Navigate to="/" replace />
  }

  return <>{children}</>
}
