/**
 * api/auth.ts — 认证相关 API
 *
 * 提供用户注册、登录、登出的接口调用。
 */

import client from './client'
import type { ApiResponse, TokenData, UserCreate, UserLogin, UserResponse } from '../types'

export const authApi = {
  /** 用户注册（返回用户信息，不返回 Token，注册后需重新登录） */
  signUp: (data: UserCreate) =>
    client.post<ApiResponse<UserResponse>>('/auth/sign-up', data).then((r) => r.data),

  /** 用户登录 */
  signIn: (data: UserLogin) =>
    client.post<ApiResponse<TokenData>>('/auth/sign-in', data).then((r) => r.data),

  /** 用户登出 */
  logOut: () =>
    client.post<ApiResponse>('/auth/log-out').then((r) => r.data),
}
