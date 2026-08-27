import { afterEach, describe, expect, it, vi } from 'vitest'
import { buildOssUploadFormData, computeFileMd5, formatSize, uploadToOss } from './file'
import type { UploadSignature } from '../types'

const signature: UploadSignature = {
  upload_url: 'https://bucket.oss-cn-hangzhou.aliyuncs.com',
  method: 'POST',
  object_key: 'user/1/drive_file/abc123',
  expire_at: '2026-01-01T00:00:00Z',
  strategy: 'form',
  headers: {},
  form_data: {
    policy: 'policy-value',
    'x-oss-signature': 'sig-value',
    'x-oss-security-token': 'token-value',
  },
}

describe('formatSize', () => {
  it('按数量级格式化字节数', () => {
    expect(formatSize(0)).toBe('0 B')
    expect(formatSize(1023)).toBe('1023 B')
    expect(formatSize(1024)).toBe('1.0 KB')
    expect(formatSize(1024 * 1024)).toBe('1.0 MB')
    expect(formatSize(1024 * 1024 * 1024)).toBe('1.0 GB')
  })
})

describe('computeFileMd5', () => {
  it('计算文件 MD5（分块增量）', async () => {
    const file = new Blob(['abc'])
    // 'abc' 的 MD5
    await expect(computeFileMd5(file)).resolves.toBe('900150983cd24fb0d6963f7d28e17f72')
  })
})

describe('buildOssUploadFormData', () => {
  it('key 在最前、file 在最后、form_data 逐项透传', () => {
    const file = new Blob(['hello'])
    const fd = buildOssUploadFormData(signature, file)

    const entries = Array.from(fd.entries())
    expect(entries[0]).toEqual(['key', signature.object_key])
    expect(entries[entries.length - 1][0]).toBe('file')
    expect(fd.get('policy')).toBe('policy-value')
    expect(fd.get('x-oss-signature')).toBe('sig-value')
    expect(fd.get('x-oss-security-token')).toBe('token-value')
  })
})

describe('uploadToOss', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('以签名 method POST 到 upload_url，并携带 FormData', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetchMock)

    await uploadToOss(signature, new Blob(['x']))

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe(signature.upload_url)
    expect(init.method).toBe('POST')
    expect(init.body).toBeInstanceOf(FormData)
  })

  it('非 2xx 响应抛出 OssUploadError 并携带状态码与错误体', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 403,
        text: vi.fn().mockResolvedValue('<Error><Code>AccessDenied</Code></Error>'),
      }),
    )

    await expect(uploadToOss(signature, new Blob(['x']))).rejects.toMatchObject({
      status: 403,
      body: '<Error><Code>AccessDenied</Code></Error>',
    })
  })
})
