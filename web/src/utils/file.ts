/**
 * utils/file.ts — 文件相关的纯工具函数
 *
 * 供云盘上传流程复用：字节格式化、文件 MD5 计算、OSS 直传表单构造。
 */

import SparkMD5 from 'spark-md5'
import type { UploadSignature } from '../types'

/** 分块读取文件时的单块大小（5MB），避免大文件一次性载入内存 */
const MD5_CHUNK_SIZE = 5 * 1024 * 1024

/** 将字节数格式化为人类可读的文件大小 */
export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`
}

/** 分块读取文件并增量计算其 MD5，避免大文件一次性载入内存 */
export async function computeFileMd5(file: Blob): Promise<string> {
  const spark = new SparkMD5.ArrayBuffer()
  let offset = 0
  while (offset < file.size) {
    const buffer = await file.slice(offset, offset + MD5_CHUNK_SIZE).arrayBuffer()
    spark.append(buffer)
    offset += MD5_CHUNK_SIZE
  }
  return spark.end()
}

/**
 * 计算秒传持有证明哈希：sha256(challenge_token + file[offset, offset+length))。
 * 服务端在签发挑战时已从 OSS 读取同一区间并预计算，此处需与之一致。
 */
export async function computeProofHash(
  challengeToken: string,
  file: Blob,
  offset: number,
  length: number,
): Promise<string> {
  const slice = await file.slice(offset, offset + length).arrayBuffer()
  const tokenBytes = new TextEncoder().encode(challengeToken)
  const combined = new Uint8Array(tokenBytes.length + slice.byteLength)
  combined.set(tokenBytes, 0)
  combined.set(new Uint8Array(slice), tokenBytes.length)

  const digest = await crypto.subtle.digest('SHA-256', combined)
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
}

/**
 * 构造 OSS PostObject 直传的 multipart 表单。
 * key 必须放在 file 之前，file 必须是最后一个字段（OSS 硬性要求）。
 */
export function buildOssUploadFormData(signature: UploadSignature, file: Blob): FormData {
  const formData = new FormData()
  formData.append('key', signature.object_key)
  Object.entries(signature.form_data).forEach(([key, value]) => formData.append(key, value))
  formData.append('file', file)
  return formData
}

/** OSS 直传失败错误：携带 HTTP 状态码与 OSS 返回的错误体（便于排查 403 等原因） */
export class OssUploadError extends Error {
  readonly status: number
  readonly body: string

  constructor(status: number, body: string) {
    super(`OSS upload failed: ${status}`)
    this.name = 'OssUploadError'
    this.status = status
    this.body = body
  }
}

/** 凭后端签发的 OSS 直传签名，将文件直接上传到 OSS */
export async function uploadToOss(signature: UploadSignature, file: Blob): Promise<void> {
  const formData = buildOssUploadFormData(signature, file)

  const res = await fetch(signature.upload_url, {
    method: signature.method,
    body: formData,
  })
  if (!res.ok) {
    const body = await res.text().catch(() => '')
    throw new OssUploadError(res.status, body)
  }
}
