/**
 * hooks/useFileUpload.ts — 云盘文件上传流程
 *
 * 流程：上传前预校验 → 计算文件 MD5 → 创建上传任务
 *      → 命中秒传则提交持有证明，否则凭签名直传 OSS → 回调刷新目录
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
  uploadToOss,
  validateUploadFile,
} from '../utils/file'
import { getErrorMessage } from '../utils/http'

/** 上传阶段，用于按钮文案 */
export type UploadPhase = 'idle' | 'hashing' | 'uploading'

interface UseFileUploadOptions {
  /** 目标父文件夹；根目录传 undefined */
  parentFolderId: string | undefined
  /** 上传成功（含秒传）后的回调，通常是刷新目录 */
  onUploaded: () => void
}

export function useFileUpload({ parentFolderId, onUploaded }: UseFileUploadOptions) {
  const [uploading, setUploading] = useState(false)
  const [phase, setPhase] = useState<UploadPhase>('idle')
  const [error, setError] = useState('')

  const clearError = useCallback(() => setError(''), [])

  const upload = useCallback(
    async (file: File) => {
      setError('')
      setUploading(true)
      setPhase('hashing')

      try {
        // 1. 预校验（大小上限 / 黑名单类型）
        const validationError = validateUploadFile(file, await loadUploadConfig())
        if (validationError) {
          setError(validationError)
          return
        }

        // 2. 计算文件级 MD5（后端用于秒传去重与存储）
        const fileHash = await computeFileMd5(file)

        // 3. 注册上传任务：命中已有内容时返回持有证明挑战，否则返回直传签名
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

        // 4. 凭签名直传 OSS（文件字节不经过后端），完成后由 OSS 回调落地
        setPhase('uploading')
        await uploadToOss(signature, file)
        onUploaded()
      } catch (err: unknown) {
        setError(getErrorMessage(err, '上传失败'))
      } finally {
        setUploading(false)
        setPhase('idle')
      }
    },
    [parentFolderId, onUploaded],
  )

  return { uploading, phase, error, upload, clearError }
}
