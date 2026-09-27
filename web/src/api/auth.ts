/**
 * api/auth.ts — 认证相关 API
 *
 * 提供用户注册、登录、登出、刷新访问令牌的接口调用。
 */

import client from './client'
import type {
  ApiResponse,
  RefreshTokenData,
  TokenData,
  UserCreate,
  UserLogin,
  UserResponse,
} from '../types'

export const authApi = {
  /** 用户注册（返回用户信息，不返回 Token，注册后需重新登录） */
  signUp: (data: UserCreate) =>
    client.post<ApiResponse<UserResponse>>('/auth/sign-up', data).then((r) => r.data),

  /** 用户登录 */
  signIn: (data: UserLogin) =>
    client.post<ApiResponse<TokenData>>('/auth/sign-in', data).then((r) => r.data),

  /**
   * 用 refresh_token 换取新的 access_token。
   *
   * 注意：静默续期走 api/tokenRefresh.ts 里的独立实例（避免与 client 拦截器递归），
   * 这个方法是给需要显式刷新的业务代码用的。
   */
  refresh: (refreshToken: string) =>
    client
      .post<ApiResponse<RefreshTokenData>>('/auth/refresh', { refresh_token: refreshToken })
      .then((r) => r.data),

  /** 用户登出 */
  logOut: () =>
    client.post<ApiResponse>('/auth/log-out').then((r) => r.data),
}
