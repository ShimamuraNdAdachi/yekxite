/**
 * pages/ProfilePage.tsx — 个人资料页（需登录）
 *
 * 展示当前登录用户的基本信息：用户名、昵称、邮箱、角色、注册时间等。
 * 如果 store 中已有用户数据则直接展示，否则通过 API 获取。
 */

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { userApi } from '../api/user'
import { useAuthStore } from '../store/authStore'

export default function ProfilePage() {
  const { user, setUser, isAuthenticated } = useAuthStore()
  // 如果 store 中已有用户信息则直接使用，否则显示 loading
  const [loading, setLoading] = useState(!user)

  // 如果 store 中没有用户信息，从服务端获取
  useEffect(() => {
    if (user || !isAuthenticated) return
    userApi
      .getMe()
      .then((res) => {
        if (res.success && res.data) setUser(res.data)
      })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [user, setUser, isAuthenticated])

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

  // 加载中
  if (loading || !user) {
    return (
      <div className="flex justify-center py-20">
        <div className="animate-spin h-8 w-8 border-4 border-purple-500 border-t-transparent rounded-full" />
      </div>
    )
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
