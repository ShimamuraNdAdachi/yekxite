import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  buildOssUploadFormData,
  computeFileMd5,
  formatSize,
  uploadChunkedEncrypted,
  uploadToOss,
  validateUploadFile,
} from './file'
import type { MultipartUploadInfo, PartUrl, UploadConfig, UploadSignature } from '../types'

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

  it('203 回调失败虽然是 2xx 也要抛出，避免「显示成功但没入库」', async () => {
    const callbackBody = '{"success":false,"message":"Invalid OSS callback signature"}'
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 203,
        text: vi.fn().mockResolvedValue(callbackBody),
      }),
    )

    await expect(uploadToOss(signature, new Blob(['x']))).rejects.toMatchObject({
      status: 203,
      body: callbackBody,
    })
  })
})

/**
 * 加密分片上传：客户端加密是真实执行的（不 mock crypto），
 * 只把网络请求（fetch）与后端接口（requestPartUrls/complete/abort）替换为桩，
 * 这样才能验证"上传到 OSS 的字节确实是密文"。
 */
describe('uploadChunkedEncrypted', () => {
  afterEach(() => vi.unstubAllGlobals())

  // 32 字节 DEK 的 base64（AES-GCM 要求 256 位）
  const DEK_B64 = btoa(String.fromCharCode(...Array.from({ length: 32 }, (_, i) => i)))
  const CHUNK_SIZE = 4

  function partUrl(partNumber: number): PartUrl {
    return {
      part_number: partNumber,
      url: `https://bucket.oss-cn-hangzhou.aliyuncs.com/obj?partNumber=${partNumber}`,
      method: 'PUT',
      headers: { 'x-oss-forbid-overwrite': 'true' },
      expires_at: '2026-01-01T00:00:00Z',
    }
  }

  function multipart(overrides: Partial<MultipartUploadInfo> = {}): MultipartUploadInfo {
    const chunkCount = overrides.chunk_count ?? 3
    const plaintextSize = overrides.plaintext_size ?? 10
    return {
      algorithm: 'AES-256-GCM-CHUNKED',
      key: DEK_B64,
      content_nonce: '0011223344556677',
      chunk_size: CHUNK_SIZE,
      chunk_count: chunkCount,
      plaintext_size: plaintextSize,
      ciphertext_size: plaintextSize + 16 * chunkCount,
      part_url_batch_size: 2,
      next_part_number: 3,
      part_urls: [partUrl(1), partUrl(2)],
      ...overrides,
    }
  }

  function makeFile(size = 10): File {
    return new File([new Uint8Array(size).fill(9)], 'secret.bin')
  }

  function deps(overrides: Partial<Parameters<typeof uploadChunkedEncrypted>[0]> = {}) {
    return {
      file: makeFile(),
      uploadId: '7',
      multipart: multipart(),
      requestPartUrls: vi.fn().mockResolvedValue([partUrl(3)]),
      complete: vi.fn().mockResolvedValue(undefined),
      abort: vi.fn().mockResolvedValue(undefined),
      ...overrides,
    }
  }

  it('逐块加密 PUT 到预签名地址，完成后通知后端合并', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetchMock)
    // 2 块：首批 part_urls 已覆盖 1..2
    const params = deps({
      file: makeFile(8),
      multipart: multipart({ chunk_count: 2, plaintext_size: 8 }),
    })

    await uploadChunkedEncrypted(params)

    // 2 块 -> 2 次 PUT，全部走首批返回的地址（无需追加申请）
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(params.requestPartUrls).not.toHaveBeenCalled()
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([partUrl(1).url, partUrl(2).url])

    // 每块请求体是密文：明文分块大小 + GCM tag
    const bodies = fetchMock.mock.calls.map(([, init]) => (init as RequestInit).body as Uint8Array)
    expect(bodies.map((body) => body.byteLength)).toEqual([CHUNK_SIZE + 16, CHUNK_SIZE + 16])
    // 密文必须与明文不同
    expect(bodies[0].slice(0, 4)).not.toEqual(new Uint8Array(4).fill(9))

    const [, firstInit] = fetchMock.mock.calls[0]
    expect((firstInit as RequestInit).method).toBe('PUT')
    expect((firstInit as RequestInit).headers).toEqual({ 'x-oss-forbid-overwrite': 'true' })

    expect(params.complete).toHaveBeenCalledWith('7')
    expect(params.abort).not.toHaveBeenCalled()
  })

  it('末块不足 chunk_size 时按其明文长度加密', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetchMock)
    const params = deps({
      file: makeFile(10),
      multipart: multipart({ chunk_count: 3, plaintext_size: 10, next_part_number: 3 }),
    })

    await uploadChunkedEncrypted(params)

    const bodies = fetchMock.mock.calls.map(([, init]) => (init as RequestInit).body as Uint8Array)
    expect(bodies.map((body) => body.byteLength)).toEqual([CHUNK_SIZE + 16, CHUNK_SIZE + 16, 2 + 16])
  })

  it('首批地址不足时按批向后端申请', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetchMock)
    const requestPartUrls = vi
      .fn()
      .mockResolvedValueOnce([partUrl(3), partUrl(4)])
      .mockResolvedValueOnce([partUrl(5)])
    const params = deps({
      file: makeFile(18),
      multipart: multipart({ chunk_count: 5, plaintext_size: 18 }),
      requestPartUrls,
    })

    await uploadChunkedEncrypted(params)

    expect(fetchMock).toHaveBeenCalledTimes(5)
    expect(requestPartUrls).toHaveBeenNthCalledWith(1, [3, 4])
    expect(requestPartUrls).toHaveBeenNthCalledWith(2, [5])
    expect(params.complete).toHaveBeenCalledWith('7')
  })

  it('进度回调单调递增且最终为 100%', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true }))
    const ratios: number[] = []
    const params = deps({ onProgress: (uploaded, total) => ratios.push(uploaded / total) })

    await uploadChunkedEncrypted(params)

    expect(ratios).toHaveLength(3)
    expect(ratios).toEqual([...ratios].sort((a, b) => a - b))
    expect(ratios[ratios.length - 1]).toBe(1)
  })

  it('任一分片失败即中止整次上传并抛出错误', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true })
      .mockResolvedValueOnce({
        ok: false,
        status: 403,
        text: vi.fn().mockResolvedValue('<Error><Code>AccessDenied</Code></Error>'),
      })
    vi.stubGlobal('fetch', fetchMock)
    const params = deps()

    await expect(uploadChunkedEncrypted(params)).rejects.toMatchObject({ status: 403 })

    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(params.abort).toHaveBeenCalledWith('7')
    expect(params.complete).not.toHaveBeenCalled()
  })

  it('后端无法提供分片地址时报错并中止', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true }))
    const params = deps({ requestPartUrls: vi.fn().mockResolvedValue([]) })

    await expect(uploadChunkedEncrypted(params)).rejects.toThrow('分片地址缺失')
    expect(params.abort).toHaveBeenCalledWith('7')
    expect(params.complete).not.toHaveBeenCalled()
  })

  it('complete 失败时不吞错（避免"转圈结束但文件没出现"）', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true }))
    const params = deps({ complete: vi.fn().mockRejectedValue(new Error('合并分片失败，请重新上传')) })

    await expect(uploadChunkedEncrypted(params)).rejects.toThrow('合并分片失败')
  })
})
