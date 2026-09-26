/**
 * store/authStore.ts — 认证状态管理（基于 Zustand）
 *
 * 管理用户的登录状态、Token 及用户信息。
 * access_token 持久化到 localStorage，页面刷新后仍保持登录状态。
 *
 * 主要方法：
 * - setAuth: 登录成功后保存 Token 并更新状态（用户信息需另行加载，见 hooks/useCurrentUser）
 * - setUser / setUserStatus: 由当前用户加载流程写入
 * - logout: 清除 Token、用户信息，回到未登录状态
 */

import { create } from 'zustand'
import type { TokenData, UserPublic } from '../types'

const ACCESS_TOKEN_KEY = 'access_token'

/**
 * 历史版本写入过 refresh_token，但后端没有 refresh 接口
 * （api/routes/auth.py 只有 sign-up / sign-in / log-out），存了也无处使用。
 * 这里不再写入，并在登出时顺带清理旧数据（frontend-issues.md F10）。
 */
const LEGACY_REFRESH_TOKEN_KEY = 'refresh_token'

/** 当前用户信息的加载状态 */
export type UserStatus = 'idle' | 'loading' | 'ready' | 'error'

interface AuthState {
  token: string | null          // 当前 access_token
  user: UserPublic | null       // 当前用户公开信息
  isAuthenticated: boolean      // 是否已登录（仅代表持有 token）
  userStatus: UserStatus        // 用户信息的加载状态
  setAuth: (tokenData: TokenData) => void
  setUser: (user: UserPublic) => void
  setUserStatus: (status: UserStatus) => void
  logout: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  // 初始化时从 localStorage 恢复 Token
  token: localStorage.getItem(ACCESS_TOKEN_KEY),
  user: null,
  isAuthenticated: !!localStorage.getItem(ACCESS_TOKEN_KEY),
  userStatus: 'idle',

  // 登录/注册成功后调用：持久化 Token 并更新状态
  setAuth: (tokenData: TokenData) => {
    localStorage.setItem(ACCESS_TOKEN_KEY, tokenData.access_token)
    // 换人登录必须清空上一位用户的信息，等待重新拉取
    set({ token: tokenData.access_token, isAuthenticated: true, user: null, userStatus: 'idle' })
  },

  // 获取到用户信息后调用
  setUser: (user: UserPublic) => {
    set({ user, userStatus: 'ready' })
  },

  setUserStatus: (userStatus: UserStatus) => {
    set({ userStatus })
  },

  // 退出登录：清除本地 Token 和内存状态
  logout: () => {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(LEGACY_REFRESH_TOKEN_KEY)
    set({ token: null, user: null, isAuthenticated: false, userStatus: 'idle' })
  },
}))
