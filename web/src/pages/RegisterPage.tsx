/**
 * pages/RegisterPage.tsx — 注册页面
 *
 * 用户注册表单，必填项有用户名和密码，昵称和邮箱为可选。
 * 注册接口只返回用户信息（不返回 Token），注册成功后跳转到登录页。
 */

import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { authApi } from '../api/auth'

const PASSWORD_MIN_LENGTH = 3
const PASSWORD_MAX_LENGTH = 20

// 密码强度检测：仅用于提示，不做强制校验
function isWeakPassword(pw: string): boolean {
  const hasLower = /[a-z]/.test(pw)
  const hasUpper = /[A-Z]/.test(pw)
  const hasDigit = /\d/.test(pw)
  const hasSymbol = /[^a-zA-Z0-9]/.test(pw)
  const classes = [hasLower, hasUpper, hasDigit, hasSymbol].filter(Boolean).length
  return classes < 2
}

export default function RegisterPage() {
  const [userName, setUserName] = useState('')
  const [password, setPassword] = useState('')
  const [nickName, setNickName] = useState('')
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  // 提交注册表单
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (password.length < PASSWORD_MIN_LENGTH || password.length > PASSWORD_MAX_LENGTH) {
      setError(`密码长度需在 ${PASSWORD_MIN_LENGTH}-${PASSWORD_MAX_LENGTH} 位之间`)
      return
    }
    setError('')
    setLoading(true)
    try {
      // 空字符串转为 undefined，避免向后端发送空值
      const res = await authApi.signUp({
        user_name: userName,
        password,
        nick_name: nickName || undefined,
        email: email || undefined,
      })
      if (res.success && res.data) {
        navigate('/login')     // 注册成功跳转登录页
      } else {
        setError(res.message || 'Registration failed')
      }
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Registration failed'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-md mx-auto mt-16">
      <h1 className="text-3xl font-bold text-center mb-8 text-gray-900">Register</h1>
      <form onSubmit={handleSubmit} className="bg-white p-8 rounded-xl shadow-sm border border-gray-200 space-y-5">
        {/* 错误提示 */}
        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
            {error}
          </div>
        )}

        {/* 用户名（必填） */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Username <span className="text-red-500">*</span>
          </label>
          <input
            type="text"
            value={userName}
            onChange={(e) => setUserName(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition"
            placeholder="1-15 chars, start with letter"
            required
          />
        </div>

        {/* 密码（必填） */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Password <span className="text-red-500">*</span>
          </label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition"
            placeholder="6-20 characters"
            required
          />
          {password.length > 0 && isWeakPassword(password) && (
            <p className="text-amber-600 text-xs mt-1">密码强度较弱，建议使用字母、数字和符号组合</p>
          )}
        </div>

        {/* 昵称（可选） */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Nickname</label>
          <input
            type="text"
            value={nickName}
            onChange={(e) => setNickName(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition"
            placeholder="Optional display name"
          />
        </div>

        {/* 邮箱（可选） */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition"
            placeholder="Optional email address"
          />
        </div>

        {/* 提交按钮 */}
        <button
          type="submit"
          disabled={loading}
          className="w-full bg-purple-600 hover:bg-purple-700 text-white font-medium py-2.5 rounded-lg transition-colors disabled:opacity-50"
        >
          {loading ? 'Registering...' : 'Register'}
        </button>

        {/* 跳转登录页 */}
        <p className="text-center text-sm text-gray-500">
          Already have an account?{' '}
          <Link to="/login" className="text-purple-600 hover:text-purple-700 font-medium">
            Login
          </Link>
        </p>
      </form>
    </div>
  )
}
