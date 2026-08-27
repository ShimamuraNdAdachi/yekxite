/**
 * api/folder.ts — 文件夹相关 API
 *
 * 提供云盘文件夹的创建和内容查询接口。
 */

import client from './client'
import type { ApiResponse, DirectoryContent, FolderCreate, FolderShow } from '../types'

export const folderApi = {
  /** 创建新文件夹 */
  createFolder: (data: FolderCreate) =>
    client.post<ApiResponse<FolderShow>>('/drive/folder/create-folder', data).then((r) => r.data),

  /** 获取指定文件夹的内容（子文件夹、文件、面包屑导航） */
  getFolderItems: (folderId: string) =>
    client
      .get<ApiResponse<DirectoryContent>>(`/drive/folder/${folderId}/items`)
      .then((r) => r.data),

  /** 获取指定文件夹的元数据 */
  getFolderData: (folderId: string) =>
    client
      .get<ApiResponse<FolderShow>>('/drive/folder/get-data', { params: { folder_id: folderId } })
      .then((r) => r.data),

  /** 软删除指定文件夹 */
  deleteFolder: (folderId: string) =>
    client
      .get<ApiResponse>('/drive/folder/delete', { params: { folder_id: folderId } })
      .then((r) => r.data),
}
