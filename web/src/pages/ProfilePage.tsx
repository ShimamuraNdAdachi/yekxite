/**
 * pages/ProfilePage.tsx — 个人资料页（需登录）
 *
 * 展示当前登录用户的基本信息：用户名、昵称、邮箱、角色、注册时间等。
 * 用户信息由 hooks/useCurrentUser 统一加载（应用启动时已发起请求），
 * 这里只消费 store 状态并处理加载失败的重试（frontend-issues.md F1/F3）。
 */

import { Link } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { useCurrentUser } from '../hooks/useCurrentUser'
import ErrorAlert from '../components/ErrorAlert'
import Spinner from '../components/Spinner'

export default function ProfilePage() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const { user, status, retry } = useCurrentUser()

  // 未登录提示
  if (!isAuthenticated) {
    return (
      <div className="text-center py-16">
        <p className="text-gray-400 text-lg">Please login to view profile</p>
        <Link to="/login" className="text-purple-600 hover:text-purple-700 font-medium mt-2 inline-block">
          Go to Login
        </Link>
      </div>
    )
  }

  // 加载失败：给出可见提示与重试，而不是永远转圈
  if (!user && status === 'error') {
    return (
      <div className="max-w-xl mx-auto mt-8">
        <ErrorAlert message="加载用户信息失败" onRetry={retry} />
      </div>
    )
  }

  // 加载中
  if (!user) {
    return <Spinner label="正在加载用户信息…" />
  }

  return (
    <div className="max-w-xl mx-auto">
      <h1 className="text-3xl font-bold text-gray-900 mb-8">Profile</h1>

      {/* 用户信息卡片 */}
      <div className="bg-white border border-gray-200 rounded-xl p-8 space-y-4">
        <ProfileRow label="Username" value={user.user_name} />
        <ProfileRow label="Nickname" value={user.nick_name} />
        <ProfileRow label="Email" value={user.email} />
        <ProfileRow label="Role" value={user.role} />
        <ProfileRow label="Joined" value={new Date(user.created_at).toLocaleDateString()} />
        {user.updated_at && (
          <ProfileRow label="Last Updated" value={new Date(user.updated_at).toLocaleDateString()} />
        )}
      </div>
    </div>
  )
}

/** 信息行组件：左侧标签 + 右侧值 */
function ProfileRow({ label, value }: { label: string; value?: string }) {
  return (
    <div className="flex justify-between items-center py-2 border-b border-gray-100 last:border-0">
      <span className="text-sm text-gray-500">{label}</span>
      <span className="text-sm text-gray-900 font-medium">{value || '-'}</span>
    </div>
  )
}
