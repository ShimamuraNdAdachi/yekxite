/**
 * pages/LoginPage.tsx — 登录页面
 *
 * 支持使用用户名或邮箱登录。
 * 登录成功后保存 Token 到 Zustand store，并在后台拉取用户信息后跳转到首页。
 * 错误文案统一由 utils/http.ts 的 getErrorMessage 提取。
 */

import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { authApi } from '../api/auth'
import { useAuthStore } from '../store/authStore'
import { ensureCurrentUser } from '../hooks/useCurrentUser'
import { getErrorMessage } from '../utils/http'
import ErrorAlert from '../components/ErrorAlert'

export default function LoginPage() {
  const [identifier, setIdentifier] = useState('')   // 用户名或邮箱
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const setAuth = useAuthStore((s) => s.setAuth)
  const navigate = useNavigate()

  // 提交登录表单
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await authApi.signIn({
        unique_identifier: identifier,
        password,
      })
      if (res.success && res.data) {
        setAuth(res.data)          // 持久化 Token 并更新状态
        // 后台拉取用户信息（不阻塞跳转）：Admin 入口与角色守卫依赖它（F1）
        void ensureCurrentUser()
        navigate('/')              // 跳转到首页
      } else {
        setError(res.message || 'Login failed')
      }
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Login failed'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-md mx-auto mt-20">
      <h1 className="text-3xl font-bold text-center mb-8 text-gray-900">Login</h1>
      <form onSubmit={handleSubmit} className="bg-white p-8 rounded-xl shadow-sm border border-gray-200 space-y-5">
        {/* 错误提示区域 */}
        <ErrorAlert message={error} />

        {/* 用户名/邮箱输入 */}
        <div>
          <label htmlFor="login-identifier" className="block text-sm font-medium text-gray-700 mb-1">
            Username or Email
          </label>
          <input
            id="login-identifier"
            type="text"
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition"
            placeholder="Enter username or email"
            autoComplete="username"
            required
          />
        </div>

        {/* 密码输入 */}
        <div>
          <label htmlFor="login-password" className="block text-sm font-medium text-gray-700 mb-1">
            Password
          </label>
          <input
            id="login-password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition"
            placeholder="Enter password"
            autoComplete="current-password"
            required
          />
        </div>

        {/* 提交按钮 */}
        <button
          type="submit"
          disabled={loading}
          className="w-full bg-purple-600 hover:bg-purple-700 text-white font-medium py-2.5 rounded-lg transition-colors disabled:opacity-50"
        >
          {loading ? 'Logging in...' : 'Login'}
        </button>

        {/* 跳转注册页 */}
        <p className="text-center text-sm text-gray-500">
          Don't have an account?{' '}
          <Link to="/register" className="text-purple-600 hover:text-purple-700 font-medium">
            Register
          </Link>
        </p>
      </form>
    </div>
  )
}
