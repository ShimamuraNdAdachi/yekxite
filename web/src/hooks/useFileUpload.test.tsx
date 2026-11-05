// @vitest-environment jsdom
/**
 * hooks/useFileUpload.test.tsx — 上传流程（frontend-issues.md F4/F13）
 *
 * 覆盖三类此前"静默失败"的路径：
 * - 秒传证明返回值被忽略（现在必须给出可见错误且不刷新目录）
 * - 服务端未签发上传签名
 * - 上传前的大小预校验
 */

import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import { fireEvent } from '@testing-library/dom'
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest'
import { fileApi, loadUploadConfig } from '../api/file'
import { computeFileMd5, uploadChunkedEncrypted, uploadToOss } from '../utils/file'
import { useFileUpload } from './useFileUpload'
import type { MultipartUploadInfo, UploadConfig } from '../types'

vi.mock('../api/file', () => ({
  fileApi: {
    createUploadTask: vi.fn(),
    createUploadProof: vi.fn(),
    createEncryptedUploadTask: vi.fn(),
    getPartUrls: vi.fn(),
    completeMultipartUpload: vi.fn(),
    abortMultipartUpload: vi.fn(),
  },
  loadUploadConfig: vi.fn(),
}))

vi.mock('../utils/file', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../utils/file')>()
  return {
    ...actual,
    computeFileMd5: vi.fn().mockResolvedValue('file-hash'),
    computeProofHash: vi.fn().mockResolvedValue('proof-hash'),
    uploadToOss: vi.fn().mockResolvedValue(undefined),
    uploadChunkedEncrypted: vi.fn().mockResolvedValue(undefined),
  }
})

const createUploadTask = fileApi.createUploadTask as unknown as Mock
const createUploadProof = fileApi.createUploadProof as unknown as Mock
const createEncryptedUploadTask = fileApi.createEncryptedUploadTask as unknown as Mock
const getPartUrls = fileApi.getPartUrls as unknown as Mock
const completeMultipartUpload = fileApi.completeMultipartUpload as unknown as Mock
const abortMultipartUpload = fileApi.abortMultipartUpload as unknown as Mock
const uploadConfig = loadUploadConfig as unknown as Mock
const upload = uploadToOss as unknown as Mock
const chunkedUpload = uploadChunkedEncrypted as unknown as Mock
const md5 = computeFileMd5 as unknown as Mock

const config: UploadConfig = {
  chunk_size: 5,
  max_file_size: 1024,
  max_chunks: 10,
  allowed_types: [],
  disallowed_types: [],
}

const challenge = {
  challenge_token: 'token',
  offset: 0,
  length: 4,
  algorithm: 'sha256' as const,
  expires_at: '2026-01-01T00:00:00Z',
}

let onUploaded: Mock

function Harness({ encrypted = false }: { encrypted?: boolean }) {
  const { uploading, error, upload: startUpload } = useFileUpload({
    parentFolderId: undefined,
    encrypted,
    onUploaded,
  })
  return (
    <div>
      <span data-testid="error">{error}</span>
      <span data-testid="uploading">{String(uploading)}</span>
      <button type="button" onClick={() => void startUpload(new File(['abcd'], 'a.txt'))}>
        upload
      </button>
    </div>
  )
}

async function clickUpload(encrypted = false) {
  render(<Harness encrypted={encrypted} />)
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'upload' }))
  })
}

beforeEach(() => {
  vi.clearAllMocks()
  onUploaded = vi.fn()
  uploadConfig.mockResolvedValue(config)
})

// 未开启 vitest globals，Testing Library 的自动清理不会注册，需手动 cleanup
afterEach(() => cleanup())

describe('useFileUpload', () => {
  it('秒传证明失败时展示服务端文案，且不刷新目录', async () => {
    createUploadTask.mockResolvedValue({ success: true, data: { challenge } })
    createUploadProof.mockResolvedValue({ success: false, message: '持有证明校验失败' })

    await clickUpload()

    await waitFor(() => expect(screen.getByTestId('error').textContent).toBe('持有证明校验失败'))
    expect(onUploaded).not.toHaveBeenCalled()
    expect(screen.getByTestId('uploading').textContent).toBe('false')
  })

  it('秒传成功（instant=true）时刷新目录', async () => {
    createUploadTask.mockResolvedValue({ success: true, data: { challenge } })
    createUploadProof.mockResolvedValue({ success: true, data: { instant: true } })

    await clickUpload()

    await waitFor(() => expect(onUploaded).toHaveBeenCalledTimes(1))
    expect(screen.getByTestId('error').textContent).toBe('')
  })

  it('未签发上传签名时报错，且不发起 OSS 直传', async () => {
    createUploadTask.mockResolvedValue({ success: true, data: {} })

    await clickUpload()

    await waitFor(() =>
      expect(screen.getByTestId('error').textContent).toContain('未签发上传签名'),
    )
    expect(upload).not.toHaveBeenCalled()
    expect(onUploaded).not.toHaveBeenCalled()
  })

  it('直传成功后刷新目录', async () => {
    createUploadTask.mockResolvedValue({
      success: true,
      data: {
        signature: {
          upload_url: 'https://oss',
          method: 'POST',
          object_key: 'k',
          expire_at: '2026-01-01T00:00:00Z',
          strategy: 'form',
          headers: {},
          form_data: {},
        },
      },
    })

    await clickUpload()

    await waitFor(() => expect(onUploaded).toHaveBeenCalledTimes(1))
    expect(upload).toHaveBeenCalledTimes(1)
  })

  it('秒传总开关关闭时不计算 MD5，直接走普通上传', async () => {
    uploadConfig.mockResolvedValue({ ...config, instant_upload_enabled: false })
    createUploadTask.mockResolvedValue({
      success: true,
      data: {
        upload_id: '1',
        signature: {
          upload_url: 'https://oss',
          method: 'POST',
          object_key: 'k',
          expire_at: '2026-01-01T00:00:00Z',
          strategy: 'form',
          headers: {},
          form_data: {},
        },
      },
    })

    await clickUpload()

    await waitFor(() => expect(onUploaded).toHaveBeenCalledTimes(1))
    // 关闭秒传后计算 MD5 是纯浪费（大文件尤其明显），hash 传空由后端归一为 NULL
    expect(md5).not.toHaveBeenCalled()
    expect(createUploadTask).toHaveBeenCalledWith(
      expect.objectContaining({ file_hash: '' }),
    )
    expect(upload).toHaveBeenCalledTimes(1)
  })

  it('超出大小上限时在上传前拦截', async () => {
    uploadConfig.mockResolvedValue({ ...config, max_file_size: 2 })

    await clickUpload()

    await waitFor(() => expect(screen.getByTestId('error').textContent).toContain('文件过大'))
    expect(createUploadTask).not.toHaveBeenCalled()
  })

  it('OSS 直传失败时展示错误且不刷新目录', async () => {
    const { OssUploadError } = await import('../utils/file')
    createUploadTask.mockResolvedValue({
      success: true,
      data: {
        signature: {
          upload_url: 'https://oss',
          method: 'POST',
          object_key: 'k',
          expire_at: '2026-01-01T00:00:00Z',
          strategy: 'form',
          headers: {},
          form_data: {},
        },
      },
    })
    upload.mockRejectedValueOnce(new OssUploadError(403, ''))

    await clickUpload()

    await waitFor(() => expect(screen.getByTestId('error').textContent).toContain('403'))
    expect(onUploaded).not.toHaveBeenCalled()
  })
})

/** 加密分片上传分支：跳过 MD5 与秒传，交由 uploadChunkedEncrypted 完成 */
describe('useFileUpload（加密上传）', () => {
  const multipart: MultipartUploadInfo = {
    algorithm: 'AES-256-GCM-CHUNKED',
    key: 'a2V5',
    content_nonce: '0011223344556677',
    chunk_size: 4,
    chunk_count: 2,
    plaintext_size: 8,
    ciphertext_size: 40,
    part_url_batch_size: 2,
    next_part_number: 3,
    part_urls: [],
  }

  function encryptedTaskResult() {
    return {
      success: true,
      data: {
        upload_id: '5',
        signature: {
          upload_url: 'https://oss',
          method: 'PUT',
          object_key: 'k',
          expire_at: '2026-01-01T00:00:00Z',
          strategy: 'multipart',
          headers: {},
          form_data: {},
          multipart,
        },
      },
    }
  }

  it('走加密分支：不计算明文 MD5，也不走秒传/明文建任务', async () => {
    createEncryptedUploadTask.mockResolvedValue(encryptedTaskResult())

    await clickUpload(true)

    await waitFor(() => expect(onUploaded).toHaveBeenCalledTimes(1))
    // 回归：加密分支曾在 MD5 之后，导致加了密的文件仍被整份读一遍算 MD5（大文件很贵）
    expect(md5).not.toHaveBeenCalled()
    expect(createUploadTask).not.toHaveBeenCalled()
    expect(upload).not.toHaveBeenCalled()
    expect(chunkedUpload).toHaveBeenCalledTimes(1)

    // 建任务时 file_hash 为空（加密内容不做内容寻址去重）
    expect(createEncryptedUploadTask).toHaveBeenCalledWith(
      expect.objectContaining({ file_hash: '', file_size: 4, parent_folder_id: undefined }),
    )
    expect(screen.getByTestId('error').textContent).toBe('')
  })

  it('把 requestPartUrls/complete/abort 接到后端接口上', async () => {
    createEncryptedUploadTask.mockResolvedValue(encryptedTaskResult())
    getPartUrls.mockResolvedValue({
      success: true,
      data: { parts: [{ part_number: 3, url: 'https://oss/3', method: 'PUT', headers: {}, expires_at: '' }] },
    })
    completeMultipartUpload.mockResolvedValue({ success: true, data: { instant: false } })
    abortMultipartUpload.mockResolvedValue({ success: true, data: { aborted: true } })

    await clickUpload(true)
    await waitFor(() => expect(chunkedUpload).toHaveBeenCalledTimes(1))
    const params = chunkedUpload.mock.calls[0][0]

    const parts = await params.requestPartUrls([3])
    expect(getPartUrls).toHaveBeenCalledWith({ upload_id: '5', part_numbers: [3] })
    expect(parts).toHaveLength(1)

    await params.complete('5')
    expect(completeMultipartUpload).toHaveBeenCalledWith({ upload_id: '5' })

    await params.abort('5')
    expect(abortMultipartUpload).toHaveBeenCalledWith({ upload_id: '5' })
  })

  it('申请分片地址失败时抛出可读错误（不静默）', async () => {
    createEncryptedUploadTask.mockResolvedValue(encryptedTaskResult())
    getPartUrls.mockResolvedValue({ success: false, message: '任务已过期' })

    await clickUpload(true)
    await waitFor(() => expect(chunkedUpload).toHaveBeenCalledTimes(1))
    const params = chunkedUpload.mock.calls[0][0]

    await expect(params.requestPartUrls([3])).rejects.toThrow('任务已过期')
  })

  it('合并分片失败时抛出可读错误', async () => {
    createEncryptedUploadTask.mockResolvedValue(encryptedTaskResult())
    completeMultipartUpload.mockResolvedValue({ success: false, message: '分片校验失败' })

    await clickUpload(true)
    await waitFor(() => expect(chunkedUpload).toHaveBeenCalledTimes(1))
    const params = chunkedUpload.mock.calls[0][0]

    await expect(params.complete('5')).rejects.toThrow('分片校验失败')
  })

  it('服务端未返回加密分片参数时报错且不刷新目录', async () => {
    createEncryptedUploadTask.mockResolvedValue({ success: true, data: { upload_id: '5' } })

    await clickUpload(true)

    await waitFor(() =>
      expect(screen.getByTestId('error').textContent).toContain('服务端未返回加密分片参数'),
    )
    expect(chunkedUpload).not.toHaveBeenCalled()
    // 回归：此分支曾只 setError 后 return，导致调用方仍执行 onUploaded()（报错却刷新目录）
    expect(onUploaded).not.toHaveBeenCalled()
    expect(screen.getByTestId('uploading').textContent).toBe('false')
  })

  it('创建加密任务失败时展示服务端文案', async () => {
    createEncryptedUploadTask.mockResolvedValue({ success: false, message: '加密上传已被服务端关闭' })

    await clickUpload(true)

    await waitFor(() =>
      expect(screen.getByTestId('error').textContent).toBe('加密上传已被服务端关闭'),
    )
    expect(chunkedUpload).not.toHaveBeenCalled()
    expect(onUploaded).not.toHaveBeenCalled()
    expect(screen.getByTestId('uploading').textContent).toBe('false')
  })

  it('加密上传过程中失败时不刷新目录', async () => {
    createEncryptedUploadTask.mockResolvedValue(encryptedTaskResult())
    chunkedUpload.mockRejectedValueOnce(new Error('分片上传失败'))

    await clickUpload(true)

    await waitFor(() => expect(screen.getByTestId('error').textContent).toContain('分片上传失败'))
    expect(onUploaded).not.toHaveBeenCalled()
    expect(screen.getByTestId('uploading').textContent).toBe('false')
  })
})
