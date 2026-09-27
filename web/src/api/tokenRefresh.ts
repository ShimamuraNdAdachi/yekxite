/**
 * api/tokenRefresh.ts — access_token 的静默续期
 *
 * 拦截器（api/client.ts）在遇到 401 时调用 refreshAccessToken()，这里负责：
 * 1. 用 refresh_token 调用 POST /auth/refresh（后端接口见 docs/zh/api.md）
 * 2. 单飞：并发 401 只发一次刷新请求，其余请求共用同一个 Promise
 * 3. 成功后把新 access_token 写回 store
 *
 * 这里使用**独立的 axios 实例**而不是 api/client.ts：
 * - 刷新请求是公开接口，不需要也不应该带 Authorization 头
 * - 若复用 client，刷新自身的 401 会再次进入 401 分支，导致递归
 */

import axios from 'axios'
import { useAuthStore } from '../store/authStore'
import type { ApiResponse, RefreshTokenData } from '../types'

const refreshClient = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

/** 进行中的刷新请求；非空表示已有一次刷新在飞，后来者直接复用 */
let refreshInFlight: Promise<string | null> | null = null

/**
 * 刷新 access_token 并写入 store。
 *
 * - 成功：返回新的 access_token
 * - 失败（无 refresh_token / 网络错误 / 后端返回 401）：返回 null，由拦截器决定是否登出
 *
 * 不在此处抛异常：调用方（响应拦截器）需要区分"刷新失败"与"请求本身的错误"。
 */
export function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) {
    return refreshInFlight
  }

  const { refreshToken } = useAuthStore.getState()
  if (!refreshToken) {
    return Promise.resolve(null)
  }

  refreshInFlight = refreshClient
    .post<ApiResponse<RefreshTokenData>>('/auth/refresh', { refresh_token: refreshToken })
    .then((res) => {
      const accessToken = res.data?.data?.access_token
      if (!accessToken) {
        return null
      }
      // 续期期间会话可能已经更换（登出 / 换账号登录）：此时写入旧会话的令牌会把新会话顶掉，
      // 因此以"发起刷新时使用的 refresh_token 是否仍是当前值"为准，丢弃过期结果。
      if (useAuthStore.getState().refreshToken !== refreshToken) {
        return null
      }
      useAuthStore.getState().setToken(accessToken)
      return accessToken
    })
    .catch(() => null)
    .finally(() => {
      refreshInFlight = null
    })

  return refreshInFlight
}
