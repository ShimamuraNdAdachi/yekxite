/**
 * components/ProtectedRoute.tsx — 路由鉴权守卫组件
 *
 * 包裹需要登录才能访问的路由。如果未登录则重定向到 /login 页面。
 * 使用 replace 导航方式，防止用户按返回键回到受保护页面。
 */

import { Navigate } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'

export default function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

  // 未登录时重定向到登录页
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  // 已登录则渲染子组件
  return <>{children}</>
}
