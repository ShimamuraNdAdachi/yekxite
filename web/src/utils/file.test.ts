import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  buildOssUploadFormData,
  computeFileMd5,
  formatSize,
  uploadToOss,
  validateUploadFile,
} from './file'
import type { UploadConfig, UploadSignature } from '../types'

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

describe('validateUploadFile', () => {
  const config: UploadConfig = {
    chunk_size: 5,
    max_file_size: 1024,
    max_chunks: 10,
    allowed_types: ['video/mp4'],
    disallowed_types: ['application/x-msdownload'],
  }

  it('配置缺失时不做任何校验', () => {
    expect(validateUploadFile({ size: 10 ** 9, type: 'text/plain' }, null)).toBeNull()
  })

  it('超出大小上限时返回错误文案', () => {
    expect(validateUploadFile({ size: 2048, type: 'text/plain' }, config)).toContain('文件过大')
  })

  it('命中黑名单类型时返回错误文案', () => {
    expect(
      validateUploadFile({ size: 10, type: 'application/x-msdownload' }, config),
    ).toContain('不支持的文件类型')
  })

  it('allowed_types 不参与前端拦截，正常文件放行', () => {
    // 后端当前返回的 allowed_types 是占位白名单，前端不做强制
    expect(validateUploadFile({ size: 10, type: 'text/plain' }, config)).toBeNull()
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

  it('strategy=put 时以原始字节 PUT 并带上签发的请求头', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetchMock)
    const putSignature: UploadSignature = {
      ...signature,
      method: 'PUT',
      strategy: 'put',
      headers: { 'x-oss-forbid-overwrite': 'true' },
      form_data: {},
    }
    const file = new Blob(['x'])

    await uploadToOss(putSignature, file)

    const [, init] = fetchMock.mock.calls[0]
    expect(init.method).toBe('PUT')
    expect(init.body).toBe(file)
    expect(init.headers).toEqual({ 'x-oss-forbid-overwrite': 'true' })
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
