/**
 * hooks/useFileUpload.ts — 云盘文件上传流程
 *
 * 明文流程：上传前预校验 → 计算文件 MD5（秒传总开关开启时）→ 创建上传任务
 *      → 命中秒传则提交持有证明，否则凭签名直传 OSS → 回调刷新目录
 *
 * 加密流程（encrypted=true）：跳过 MD5 与秒传，创建分片上传任务
 *      → 客户端分块 AES-GCM 加密后凭预签名地址直传 OSS → 通知后端校验并落地
 *
 * 相比改造前（frontend-issues.md F4/F13）：
 * - 秒传证明的返回值被检查，失败会给出可见错误，而不是"转圈结束但文件没出现"
 * - 上传前按服务端配置做大小/类型预校验（config 获取失败时跳过，交给服务端判定）
 */

import { useCallback, useState } from 'react'
import { fileApi, loadUploadConfig } from '../api/file'
import {
  computeFileMd5,
  computeProofHash,
  uploadChunkedEncrypted,
  uploadToOss,
  validateUploadFile,
} from '../utils/file'
import { getErrorMessage } from '../utils/http'

/** 上传阶段，用于按钮文案 */
export type UploadPhase = 'idle' | 'hashing' | 'uploading' | 'encrypting'

/** 加密上传进度（字节） */
export interface UploadProgress {
  uploadedBytes: number
  totalBytes: number
}

interface UseFileUploadOptions {
  /** 目标父文件夹；根目录传 undefined */
  parentFolderId: string | undefined
  /** 是否客户端加密上传（分片 AES-GCM） */
  encrypted?: boolean
  /** 上传成功（含秒传）后的回调，通常是刷新目录 */
  onUploaded: () => void
}

export function useFileUpload({ parentFolderId, encrypted = false, onUploaded }: UseFileUploadOptions) {
  const [uploading, setUploading] = useState(false)
  const [phase, setPhase] = useState<UploadPhase>('idle')
  const [progress, setProgress] = useState<UploadProgress | null>(null)
  const [error, setError] = useState('')

  const clearError = useCallback(() => setError(''), [])

  /**
   * 加密分片上传：创建任务 → 分块加密直传 → 通知后端合并落地。
   *
   * 失败一律 throw，由调用方（upload）统一报错并跳过刷新——此处不能自己吞掉错误，
   * 否则调用方会在失败后仍执行 onUploaded()，出现「报错却刷新目录」的错乱状态。
   */
  const uploadEncrypted = useCallback(
    async (file: File) => {
      const taskRes = await fileApi.createEncryptedUploadTask({
        // 加密内容不做内容寻址去重，hash 仅作审计占位
        file_hash: '',
        file_size: file.size,
        file_name: file.name,
        parent_folder_id: parentFolderId,
      })
      if (!taskRes.success) {
        throw new Error(taskRes.message || '创建加密上传任务失败')
      }

      const uploadId = taskRes.data?.upload_id
      const multipart = taskRes.data?.signature?.multipart
      if (!uploadId || !multipart) {
        throw new Error(taskRes.message || '上传失败：服务端未返回加密分片参数')
      }

      setPhase('encrypting')
      await uploadChunkedEncrypted({
        file,
        uploadId,
        multipart,
        requestPartUrls: async (partNumbers) => {
          const res = await fileApi.getPartUrls({ upload_id: uploadId, part_numbers: partNumbers })
          if (!res.success || !res.data) {
            throw new Error(res.message || '申请分片上传地址失败')
          }
          return res.data.parts
        },
        complete: async (id) => {
          const res = await fileApi.completeMultipartUpload({ upload_id: id })
          if (!res.success) {
            throw new Error(res.message || '合并分片失败，请重新上传')
          }
        },
        abort: async (id) => {
          await fileApi.abortMultipartUpload({ upload_id: id })
        },
        onProgress: (uploadedBytes, totalBytes) => setProgress({ uploadedBytes, totalBytes }),
      })
      onUploaded()
    },
    [parentFolderId, onUploaded],
  )

  const upload = useCallback(
    async (file: File) => {
      setError('')
      setUploading(true)
      setProgress(null)
      setPhase('hashing')

      try {
        // 1. 预校验（大小上限 / 黑名单类型）
        const config = await loadUploadConfig()
        const validationError = validateUploadFile(file, config)
        if (validationError) {
          setError(validationError)
          return
        }

        // 2. 加密上传走分片路径：不计算明文 MD5，也不参与秒传去重
        if (encrypted) {
          await uploadEncrypted(file)
          return
        }

        // 3. 计算文件级 MD5（后端用于秒传去重与存储）。
        //    总开关关闭时跳过：服务端不会去重，空 hash 落库时会被归一为 NULL。
        //    配置获取失败（null）时按开启处理，保持旧行为。
        const instantUploadEnabled = config?.instant_upload_enabled !== false
        const fileHash = instantUploadEnabled ? await computeFileMd5(file) : ''

        // 4. 注册上传任务：命中已有内容时返回持有证明挑战，否则返回直传签名
        const taskRes = await fileApi.createUploadTask({
          file_hash: fileHash,
          file_size: file.size,
          file_name: file.name,
          parent_folder_id: parentFolderId,
        })
        if (!taskRes.success) {
          setError(taskRes.message || '创建上传任务失败')
          return
        }

        const challenge = taskRes.data?.challenge
        if (challenge) {
          // 秒传命中：读取本地文件同一区间算持有证明，证明拥有内容后才能复用已存在的 OSS 对象
          const proofHash = await computeProofHash(
            challenge.challenge_token,
            file,
            challenge.offset,
            challenge.length,
          )
          const proofRes = await fileApi.createUploadProof({
            challenge_token: challenge.challenge_token,
            proof_hash: proofHash,
          })
          // 证明可能因算法不一致或挑战过期（TTL 5 分钟）而失败，必须让用户看到
          if (!proofRes.success || !proofRes.data?.instant) {
            setError(proofRes.message || '秒传校验失败，请重新上传')
            return
          }
          onUploaded()
          return
        }

        const signature = taskRes.data?.signature
        if (!signature) {
          setError(taskRes.message || '上传失败：服务端未签发上传签名')
          return
        }

        // 5. 凭签名直传 OSS（文件字节不经过后端），完成后由 OSS 回调落地
        setPhase('uploading')
        await uploadToOss(signature, file)
        onUploaded()
      } catch (err: unknown) {
        setError(getErrorMessage(err, '上传失败'))
      } finally {
        setUploading(false)
        setPhase('idle')
        setProgress(null)
      }
    },
    [parentFolderId, encrypted, uploadEncrypted, onUploaded],
  )

  return { uploading, phase, progress, error, upload, clearError }
}
