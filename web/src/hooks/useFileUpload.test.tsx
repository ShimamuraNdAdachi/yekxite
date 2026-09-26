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
import { uploadToOss } from '../utils/file'
import { useFileUpload } from './useFileUpload'
import type { UploadConfig } from '../types'

vi.mock('../api/file', () => ({
  fileApi: { createUploadTask: vi.fn(), createUploadProof: vi.fn() },
  loadUploadConfig: vi.fn(),
}))

vi.mock('../utils/file', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../utils/file')>()
  return {
    ...actual,
    computeFileMd5: vi.fn().mockResolvedValue('file-hash'),
    computeProofHash: vi.fn().mockResolvedValue('proof-hash'),
    uploadToOss: vi.fn().mockResolvedValue(undefined),
  }
})

const createUploadTask = fileApi.createUploadTask as unknown as Mock
const createUploadProof = fileApi.createUploadProof as unknown as Mock
const uploadConfig = loadUploadConfig as unknown as Mock
const upload = uploadToOss as unknown as Mock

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

function Harness() {
  const { uploading, error, upload: startUpload } = useFileUpload({
    parentFolderId: undefined,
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

async function clickUpload() {
  render(<Harness />)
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
