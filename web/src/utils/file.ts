/**
 * utils/file.ts — 文件相关的纯工具函数
 *
 * 供云盘上传流程复用：字节格式化、文件 MD5 计算、OSS 直传表单构造。
 */

import SparkMD5 from 'spark-md5'
import {
  GCM_TAG_BYTES,
  ciphertextLength,
  decryptChunk,
  encryptChunk,
  hexToBytes,
  importDataKey,
  plaintextLengthOfChunk,
} from './crypto'
import type {
  EncryptionMetadata,
  MultipartUploadInfo,
  PartUrl,
  UploadConfig,
  UploadSignature,
} from '../types'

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

/**
 * OSS 回调失败时返回的状态码。
 *
 * 文件字节本身已上传成功，但服务端回调（落地元数据）没有返回 200，OSS 改用 203
 * 并把回调服务的响应体带回来。203 属于 2xx，只判断 `res.ok` 会把它当成上传成功，
 * 表现为「前端显示成功、文件列表里却没有」。
 */
export const OSS_CALLBACK_FAILED_STATUS = 203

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

/**
 * 上传前预校验（frontend-issues.md F13）：返回错误文案，通过则返回 null。
 *
 * 只做"提前拦截"，最终准入仍由服务端决定；config 为 null 时不做任何校验。
 * 说明：`allowed_types` 暂不在前端强制 —— 后端 `/drive/file/upload/config` 目前返回占位白名单
 * （["video/mp4","application/zip"]）且服务端并不校验，强制会挡住正常上传。
 * 黑名单 `disallowed_types` 语义明确，配置非空时即生效。
 */
export function validateUploadFile(
  file: { size: number; type: string },
  config: UploadConfig | null,
): string | null {
  if (!config) return null

  if (config.max_file_size > 0 && file.size > config.max_file_size) {
    return `文件过大：${formatSize(file.size)}，超出上限 ${formatSize(config.max_file_size)}`
  }

  if (file.type && config.disallowed_types?.includes(file.type)) {
    return `不支持的文件类型：${file.type}`
  }

  return null
}

/**
 * 凭后端签发的 OSS 直传签名，将文件直接上传到 OSS（明文路径）。
 *
 * - strategy='put'：以原始字节 PUT，请求头由后端签发的 headers 提供
 * - strategy='form'：走 PostObject 表单，Content-Type 由浏览器按 boundary 生成
 *
 * strategy='multipart'（客户端加密分片上传）不经过本函数，见 uploadChunkedEncrypted。
 */
export async function uploadToOss(signature: UploadSignature, file: Blob): Promise<void> {
  const body = signature.strategy === 'put' ? file : buildOssUploadFormData(signature, file)

  const res = await fetch(signature.upload_url, {
    method: signature.method,
    headers: signature.headers,
    body,
  })
  // 203 代表回调失败，虽然是 2xx 也必须当成失败：此时元数据没有入库
  if (!res.ok || res.status === OSS_CALLBACK_FAILED_STATUS) {
    const responseBody = await res.text().catch(() => '')
    throw new OssUploadError(res.status, responseBody)
  }
}

/** 加密分片上传所需的外部依赖（由调用方接上 API 层，便于测试注入） */
export interface ChunkedEncryptUploadParams {
  file: File
  /** 上传任务加密 ID（后端 UploadTask.id 的 hashids 字符串） */
  uploadId: string
  multipart: MultipartUploadInfo
  /** 申请一批分片上传地址（超出首批时调用） */
  requestPartUrls: (partNumbers: number[]) => Promise<PartUrl[]>
  /** 全部分片上传完成后通知后端校验并落地 */
  complete: (uploadId: string) => Promise<void>
  /** 失败时中止上传并清理 OSS 已上传分片（best-effort） */
  abort: (uploadId: string) => Promise<void>
  onProgress?: (uploadedBytes: number, totalBytes: number) => void
}

/**
 * 分块加密并直传 OSS（strategy='multipart'）。
 *
 * 每块：切片 → AES-GCM 加密 → PUT 到后端签发的分片地址；同时只持有一个密文分块，
 * 内存占用与分块大小同阶。任一块失败即中止整次上传并清理 OSS 分片。
 */
export async function uploadChunkedEncrypted(params: ChunkedEncryptUploadParams): Promise<void> {
  const { file, uploadId, multipart, requestPartUrls, complete, abort, onProgress } = params
  const key = await importDataKey(multipart.key)
  const contentNonce = hexToBytes(multipart.content_nonce)
  const { chunk_size: chunkSize, chunk_count: chunkCount, ciphertext_size: totalBytes } = multipart
  const batchSize = Math.max(1, multipart.part_url_batch_size)

  // 首批地址已随建任务返回；不足时按批向后端申请
  let buffered: PartUrl[] = [...multipart.part_urls]
  let nextPartNumber = multipart.next_part_number

  const takePartUrl = async (partNumber: number): Promise<PartUrl> => {
    for (;;) {
      const found = buffered.find((part) => part.part_number === partNumber)
      if (found) return found

      const numbers: number[] = []
      for (let n = nextPartNumber; n <= chunkCount && numbers.length < batchSize; n += 1) {
        numbers.push(n)
      }
      if (numbers.length === 0) {
        throw new Error(`分片地址缺失：part ${partNumber}`)
      }
      const fetched = await requestPartUrls(numbers)
      nextPartNumber += numbers.length
      buffered = buffered.concat(fetched)
      if (fetched.length === 0) {
        throw new Error(`分片地址缺失：part ${partNumber}`)
      }
    }
  }

  let uploadedBytes = 0
  try {
    for (let index = 0; index < chunkCount; index += 1) {
      const partNumber = index + 1
      const start = index * chunkSize
      const plaintext = new Uint8Array(
        await file.slice(start, Math.min(start + chunkSize, file.size)).arrayBuffer(),
      )
      const ciphertext = await encryptChunk(key, contentNonce, index, plaintext)
      const partUrl = await takePartUrl(partNumber)

      const res = await fetch(partUrl.url, {
        method: partUrl.method,
        headers: partUrl.headers,
        body: ciphertext,
      })
      if (!res.ok) {
        const responseBody = await res.text().catch(() => '')
        throw new OssUploadError(res.status, responseBody)
      }

      uploadedBytes += ciphertext.byteLength
      onProgress?.(uploadedBytes, totalBytes)
    }
  } catch (err) {
    await abort(uploadId).catch(() => undefined)
    throw err
  }

  await complete(uploadId)
}

/** File System Access API 的最小类型（DOM lib 未收录） */
interface WritableFileStreamLike {
  write(data: Uint8Array): Promise<void>
  close(): Promise<void>
  /** 放弃写入，不提交半成品文件（旧实现没有此方法，故可选） */
  abort?(): Promise<void>
}

interface SaveFileHandleLike {
  createWritable(): Promise<WritableFileStreamLike>
}

type ShowSaveFilePicker = (options?: { suggestedName?: string }) => Promise<SaveFileHandleLike>

/** 是否支持流式落盘（Chromium 系的 File System Access API） */
function getSaveFilePicker(): ShowSaveFilePicker | undefined {
  return (window as unknown as { showSaveFilePicker?: ShowSaveFilePicker }).showSaveFilePicker
}

/** 流式落盘目标的三种结果：可用、用户取消、当前环境不可用（需回退） */
type SaveTarget =
  | { status: 'ready'; writable: WritableFileStreamLike }
  | { status: 'cancelled' }
  | { status: 'unavailable' }

/**
 * 打开流式落盘目标；不可用时返回 unavailable 由调用方回退。
 *
 * 除浏览器不支持外，站点被禁止“文件编辑”、页面处于受限上下文（iframe / 内嵌
 * WebView）或用户手势已失效时，showSaveFilePicker / createWritable 会抛出
 * NotAllowedError / SecurityError。这类环境无法补偿，回退到整份下载即可。
 */
async function openSaveTarget(fileName: string): Promise<SaveTarget> {
  const picker = getSaveFilePicker()
  if (!picker) return { status: 'unavailable' }

  let handle: SaveFileHandleLike
  try {
    handle = await picker({ suggestedName: fileName })
  } catch (err) {
    // 用户主动取消保存：正常结束，不回退到内存下载路径
    if (err instanceof DOMException && err.name === 'AbortError') return { status: 'cancelled' }
    console.warn('流式落盘不可用，回退为整份下载：', err)
    return { status: 'unavailable' }
  }

  try {
    return { status: 'ready', writable: await handle.createWritable() }
  } catch (err) {
    console.warn('流式落盘不可用，回退为整份下载：', err)
    return { status: 'unavailable' }
  }
}

/** 触发浏览器下载（回退路径：需要把整个明文载入内存） */
function triggerBlobDownload(blob: Blob, fileName: string): void {
  const objectUrl = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = objectUrl
  anchor.download = fileName
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(objectUrl)
}

/**
 * 下载并就地解密加密文件。
 *
 * 优先用 File System Access API 分块流式落盘（内存有界）；浏览器不支持、站点被
 * 禁止“文件编辑”或上下文受限（createWritable 抛 NotAllowedError/SecurityError）时，
 * 回退为累积全部明文后触发下载（内存占用等于文件大小）。
 */
export async function downloadAndDecrypt(
  meta: EncryptionMetadata,
  url: string,
  fileName: string,
): Promise<void> {
  const key = await importDataKey(meta.key)
  const contentNonce = hexToBytes(meta.content_nonce)
  const { chunk_size: chunkSize, chunk_count: chunkCount, plaintext_size: plaintextSize } = meta
  const ciphertextChunkSize = chunkSize + GCM_TAG_BYTES

  const fetchChunk = async (index: number): Promise<Uint8Array<ArrayBuffer>> => {
    const plaintextLength = plaintextLengthOfChunk(index, chunkCount, chunkSize, plaintextSize)
    const length = ciphertextLength(plaintextLength)
    const start = index * ciphertextChunkSize
    const res = await fetch(url, {
      headers: { Range: `bytes=${start}-${start + length - 1}` },
    })
    if (!res.ok) {
      const responseBody = await res.text().catch(() => '')
      throw new OssUploadError(res.status, responseBody)
    }
    const buffer = await res.arrayBuffer()
    if (buffer.byteLength !== length) {
      throw new Error(`密文分块长度异常：期望 ${length}，实际 ${buffer.byteLength}`)
    }
    return new Uint8Array(buffer)
  }

  const target = await openSaveTarget(fileName)
  if (target.status === 'cancelled') return
  if (target.status === 'ready') {
    const { writable } = target
    try {
      for (let index = 0; index < chunkCount; index += 1) {
        const plaintext = await decryptChunk(key, contentNonce, index, await fetchChunk(index))
        await writable.write(plaintext)
      }
      await writable.close()
    } catch (err) {
      // 解密/写入失败时放弃半成品，避免把截断文件提交到用户选的路径
      try {
        await writable.abort?.()
      } catch {
        // 忽略 abort 自身的失败
      }
      throw err
    }
    return
  }

  const parts: Uint8Array<ArrayBuffer>[] = []
  for (let index = 0; index < chunkCount; index += 1) {
    parts.push(await decryptChunk(key, contentNonce, index, await fetchChunk(index)))
  }
  triggerBlobDownload(new Blob(parts, { type: 'application/octet-stream' }), fileName)
}
