/**
 * api/user.ts — 用户相关 API
 *
 * 提供当前用户信息的查询接口。
 */

import client from './client'
import type { ApiResponse, UserPublic, UserAdminItem, Page, RoleUpdate } from '../types'

export const userApi = {
  /** 获取当前登录用户的公开信息 */
  getMe: () =>
    client.post<ApiResponse<UserPublic>>('/user/me').then((r) => r.data),

  /** 管理端：分页列出用户 */
  listUsers: (page = 1, pageSize = 10) =>
    client
      .get<ApiResponse<Page<UserAdminItem>>>('/admin/users', {
        params: { page, page_size: pageSize },
      })
      .then((r) => r.data),

  /** 管理端：修改用户角色 */
  updateUserRole: (id: string, role: RoleUpdate['role']) =>
    client
      .post<ApiResponse<UserAdminItem>>(`/admin/users/${id}/role`, { role })
      .then((r) => r.data),
}
