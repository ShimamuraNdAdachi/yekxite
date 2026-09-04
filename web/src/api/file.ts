/**
 * api/file.ts — 文件相关 API
 *
 * 文件通过 OSS 直传上传（STS 临时凭证），后端仅签发上传签名：
 * 1. 获取上传配置（分片大小、允许类型等）
 * 2. 创建上传任务（注册文件元信息，返回 upload_id + OSS 直传签名；若秒传命中则返回 instant）
 * 3. 客户端凭签名直传 OSS（文件字节不经过后端）
 * 4. OSS 回调后端落地 FileEntity + DriveFile
 */

import client from './client'
import type {
  ApiResponse,
  DownloadURL,
  DriveFileShow,
  FileUploadBasicData,
  UploadConfig,
  UploadTaskResult,
} from '../types'

export const fileApi = {
  /** 获取服务端上传配置（分片大小、允许的文件类型等） */
  getUploadConfig: () =>
    client.get<ApiResponse<UploadConfig>>('/drive/file/upload/config').then((r) => r.data),

  /** 创建上传任务，返回 upload_id + OSS 直传签名；命中已有内容时返回持有证明挑战 */
  createUploadTask: (data: FileUploadBasicData) =>
    client
      .post<ApiResponse<UploadTaskResult>>('/drive/file/upload/task', data)
      .then((r) => r.data),

  /** 提交秒传持有证明，通过后完成绑定 */
  createUploadProof: (data: { challenge_token: string; proof_hash: string }) =>
    client
      .post<ApiResponse<{ instant: boolean }>>('/drive/file/upload/proof', data)
      .then((r) => r.data),

  /** 获取文件元数据 */
  getFileData: (fileId: string) =>
    client
      .get<ApiResponse<DriveFileShow>>('/drive/file/get-data', { params: { file_id: fileId } })
      .then((r) => r.data),

  /** 获取文件的预签名下载链接（OSS） */
  getDownloadUrl: (fileId: string) =>
    client
      .get<ApiResponse<DownloadURL>>('/drive/file/download-url', {
        params: { file_id: fileId },
      })
      .then((r) => r.data),

  /** 软删除指定文件 */
  deleteFile: (fileId: string) =>
    client
      .get<ApiResponse>('/drive/file/delete', { params: { file_id: fileId } })
      .then((r) => r.data),
}
