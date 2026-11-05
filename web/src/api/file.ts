/**
 * api/file.ts — 文件相关 API
 *
 * 文件通过 OSS 直传上传（STS 临时凭证），后端仅签发上传签名：
 * 1. 获取上传配置（大小上限、允许类型等），用于上传前预校验
 * 2. 创建上传任务（注册文件元信息，返回 upload_id（加密 ID）+ OSS 直传签名；若秒传命中则返回持有证明挑战）
 * 3. 客户端凭签名直传 OSS（文件字节不经过后端）
 * 4. OSS 回调后端落地 FileEntity + DriveFile
 */

import client from './client'
import type {
  ApiResponse,
  DownloadURL,
  FileUploadBasicData,
  PartUrl,
  UploadConfig,
  UploadTaskResult,
} from '../types'

/** 上传配置在会话内缓存：配置只在服务端变更，无需每次上传都请求 */
let uploadConfigPromise: Promise<UploadConfig | null> | null = null

/**
 * 获取上传配置（带缓存）。
 *
 * 配置获取失败时返回 null：预校验只是"提前拦截"，真正的准入判定仍在服务端，
 * 不应因为配置接口不可用而让用户完全无法上传。
 */
export function loadUploadConfig(): Promise<UploadConfig | null> {
  if (!uploadConfigPromise) {
    uploadConfigPromise = client
      .get<ApiResponse<UploadConfig>>('/drive/file/upload/config')
      .then((r) => (r.data.success && r.data.data ? r.data.data : null))
      .catch(() => null)
  }
  return uploadConfigPromise
}

export const fileApi = {
  /** 创建上传任务，返回 upload_id（加密 ID）+ OSS 直传签名；命中已有内容时返回持有证明挑战 */
  createUploadTask: (data: FileUploadBasicData) =>
    client
      .post<ApiResponse<UploadTaskResult>>('/drive/file/upload/task', data)
      .then((r) => r.data),

  /** 提交秒传持有证明，通过后完成绑定 */
  createUploadProof: (data: { challenge_token: string; proof_hash: string }) =>
    client
      .post<ApiResponse<{ instant: boolean }>>('/drive/file/upload/proof', data)
      .then((r) => r.data),

  /** 创建加密分片上传任务，返回加密参数与首批分片上传地址 */
  createEncryptedUploadTask: (data: FileUploadBasicData) =>
    client
      .post<ApiResponse<UploadTaskResult>>('/drive/file/upload/multipart/task', data)
      .then((r) => r.data),

  /** 按批申请分片上传地址 */
  getPartUrls: (data: { upload_id: string; part_numbers: number[] }) =>
    client
      .post<ApiResponse<{ parts: PartUrl[] }>>('/drive/file/upload/multipart/part-urls', data)
      .then((r) => r.data),

  /** 通知后端校验并合并分片（幂等） */
  completeMultipartUpload: (data: { upload_id: string }) =>
    client
      .post<ApiResponse<{ file_id?: number | null; instant: boolean }>>(
        '/drive/file/upload/multipart/complete',
        data,
      )
      .then((r) => r.data),

  /** 中止分片上传并清理 OSS 已上传分片（幂等） */
  abortMultipartUpload: (data: { upload_id: string }) =>
    client
      .post<ApiResponse<{ aborted: boolean }>>('/drive/file/upload/multipart/abort', data)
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
