/**
 * api/user.ts — 用户相关 API
 *
 * 提供当前用户信息的查询接口。
 */

import client from './client'
import type { ApiResponse, UserPublic } from '../types'

export const userApi = {
  /** 获取当前登录用户的公开信息 */
  getMe: () =>
    client.post<ApiResponse<UserPublic>>('/user/me').then((r) => r.data),
}
