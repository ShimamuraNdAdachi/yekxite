/**
 * components/Navbar.tsx — 顶部导航栏组件
 *
 * 根据登录状态显示不同的导航项和操作按钮：
 * - 未登录：显示 Home / Login / Register
 * - 已登录：显示 Home / My Articles / Drive / 用户名 / Logout
 * - 当前页面高亮显示
 *
 * 状态订阅全部使用 selector（frontend-issues.md F12）：zustand v5 默认无浅比较，
 * 取整个 store 会让 Navbar 在任何一次 store 写入时重渲染。
 */

import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { authApi } from '../api/auth'

// 导航项定义：auth 表示需要登录；adminOnly 表示仅 admin 可见
type NavItem = { to: string; label: string; auth?: boolean; adminOnly?: boolean }
const navItems: NavItem[] = [
  { to: '/', label: 'Home' },
  { to: '/my-articles', label: 'My Articles', auth: true },
  { to: '/drive', label: 'Drive', auth: true },
  { to: '/admin/users', label: 'Admin', auth: true, adminOnly: true },
]

export default function Navbar() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const user = useAuthStore((s) => s.user)
  const logout = useAuthStore((s) => s.logout)
  const location = useLocation()
  const navigate = useNavigate()

  // 处理登出：调用服务端接口，清除本地状态，跳转到登录页
  const handleLogout = async () => {
    try {
      await authApi.logOut()
    } catch {
      // 即使服务端报错也不影响前端登出
    }
    logout()
    navigate('/login')
  }

  return (
    <nav className="bg-gray-900 text-white px-6 py-3 flex items-center justify-between shadow-md">
      {/* 左侧：Logo + 导航项 */}
      <div className="flex items-center gap-6">
        <Link to="/" className="text-xl font-bold tracking-tight text-purple-400">
          yekxite
        </Link>
        <div className="flex gap-4">
          {navItems.map((item) => {
            // 需要登录的导航项在未登录时隐藏
            if (item.auth && !isAuthenticated) return null
            // 仅 admin 可见的导航项在非 admin 时隐藏
            if (item.adminOnly && user?.role !== 'admin') return null
            const isActive = location.pathname === item.to
            return (
              <Link
                key={item.to}
                to={item.to}
                className={`text-sm transition-colors ${
                  isActive ? 'text-purple-300 font-semibold' : 'text-gray-300 hover:text-white'
                }`}
              >
                {item.label}
              </Link>
            )
          })}
        </div>
      </div>

      {/* 右侧：用户操作区 */}
      <div className="flex items-center gap-4">
        {isAuthenticated ? (
          <>
            {/* 已登录：显示用户名链接和登出按钮 */}
            <Link to="/profile" className="text-sm text-gray-300 hover:text-white transition-colors">
              {user?.nick_name || user?.user_name || 'Profile'}
            </Link>
            <button
              onClick={handleLogout}
              className="text-sm bg-red-600 hover:bg-red-700 px-3 py-1 rounded transition-colors"
            >
              Logout
            </button>
          </>
        ) : (
          /* 未登录：显示登录和注册链接 */
          <div className="flex gap-3">
            <Link
              to="/login"
              className="text-sm text-gray-300 hover:text-white transition-colors"
            >
              Login
            </Link>
            <Link
              to="/register"
              className="text-sm bg-purple-600 hover:bg-purple-700 px-3 py-1 rounded transition-colors"
            >
              Register
            </Link>
          </div>
        )}
      </div>
    </nav>
  )
}
