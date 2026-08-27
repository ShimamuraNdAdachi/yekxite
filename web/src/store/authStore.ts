/**
 * store/authStore.ts — 认证状态管理（基于 Zustand）
 *
 * 管理用户的登录状态、Token 及用户信息。
 * Token 持久化到 localStorage，页面刷新后仍保持登录状态。
 *
 * 主要方法：
 * - setAuth: 登录成功后保存 Token 到 localStorage 并更新状态
 * - setUser: 从服务端获取用户信息后更新状态
 * - logout: 清除 Token、用户信息，回到未登录状态
 */

import { create } from 'zustand'
import type { TokenData, UserPublic } from '../types'

interface AuthState {
  token: string | null          // 当前 access_token
  user: UserPublic | null       // 当前用户公开信息
  isAuthenticated: boolean      // 是否已登录
  setAuth: (tokenData: TokenData) => void
  setUser: (user: UserPublic) => void
  logout: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  // 初始化时从 localStorage 恢复 Token
  token: localStorage.getItem('access_token'),
  user: null,
  isAuthenticated: !!localStorage.getItem('access_token'),

  // 登录/注册成功后调用：持久化 Token 并更新状态
  setAuth: (tokenData: TokenData) => {
    localStorage.setItem('access_token', tokenData.access_token)
    localStorage.setItem('refresh_token', tokenData.refresh_token)
    set({ token: tokenData.access_token, isAuthenticated: true })
  },

  // 获取用户信息后调用
  setUser: (user: UserPublic) => {
    set({ user })
  },

  // 退出登录：清除本地 Token 和内存状态
  logout: () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    set({ token: null, user: null, isAuthenticated: false })
  },
}))
