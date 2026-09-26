/**
 * hooks/useCurrentUser.ts — 当前用户信息的统一加载入口
 *
 * 背景（frontend-issues.md F1）：此前只有 ProfilePage 会拉取 getMe，
 * 于是"登录/刷新后 user 为 null"，Admin 入口与 /admin/users 永久不可达。
 * 现在改为应用启动时（main.tsx）调用 ensureCurrentUser()，把用户信息写入 store，
 * 所有依赖 user 的组件（Navbar / RequireRole / ProfilePage）共享同一份状态与加载进度。
 */

import { useCallback } from 'react'
import { userApi } from '../api/user'
import { useAuthStore, type UserStatus } from '../store/authStore'
import type { UserPublic } from '../types'

/** 同一时刻只允许一个 getMe 请求在飞 */
let inFlight: Promise<void> | null = null

/**
 * 确保 store 中有当前用户信息。
 *
 * - 未持有 token：直接返回（未登录无需用户信息）
 * - 已有 user 或正在加载：复用现有结果 / 在途请求
 * - force=true：忽略缓存强制重新拉取（错误重试按钮使用）
 *
 * 结果写入前会校验 token 是否仍是发起请求时的那一个：换账号登录/登出后，
 * 旧请求的结果（甚至 401）都不会污染新会话。
 * 永不 reject：失败只反映在 userStatus='error' 上，调用方无需 try/catch。
 */
export function ensureCurrentUser(force = false): Promise<void> {
  const state = useAuthStore.getState()
  const token = state.token
  if (!token) return Promise.resolve()
  if (!force && (state.user || state.userStatus === 'loading')) {
    return inFlight ?? Promise.resolve()
  }

  state.setUserStatus('loading')
  inFlight = userApi
    .getMe()
    .then((res) => {
      const current = useAuthStore.getState()
      if (current.token !== token) return // 会话已更换，丢弃结果
      if (res.success && res.data) current.setUser(res.data)
      else current.setUserStatus('error')
    })
    .catch(() => {
      // 401 由 client.ts 拦截器统一登出；其余失败保留登录态但标记加载失败
      const current = useAuthStore.getState()
      if (current.token === token) current.setUserStatus('error')
    })
    .finally(() => {
      inFlight = null
    })

  return inFlight
}

/** 读取当前用户信息及其加载状态；retry 用于加载失败后重试 */
export function useCurrentUser(): {
  user: UserPublic | null
  status: UserStatus
  retry: () => void
} {
  const user = useAuthStore((s) => s.user)
  const status = useAuthStore((s) => s.userStatus)

  const retry = useCallback(() => {
    void ensureCurrentUser(true)
  }, [])

  return { user, status, retry }
}
