/**
 * utils/fileDownload.test.ts — 加密文件下载解密
 *
 * 用真实 WebCrypto 加密一份明文再交给 downloadAndDecrypt 还原，
 * 只把网络（fetch）与落盘（File System Access API）替换为桩，
 * 以此验证分块 Range 计算与逐块解密顺序确实能还原原文。
 */

import { afterEach, describe, expect, it, vi } from 'vitest'
import { downloadAndDecrypt } from './file'
import { encryptChunk, importDataKey } from './crypto'
import type { EncryptionMetadata } from '../types'

const CHUNK_SIZE = 4
const CHUNK_COUNT = 3
const PLAINTEXT_SIZE = 10 // 4 + 4 + 2
const GCM_TAG_BYTES = 16

const DEK_B64 = btoa(String.fromCharCode(...Array.from({ length: 32 }, (_, i) => i)))
const CONTENT_NONCE = '0011223344556677'

function metadata(): EncryptionMetadata {
  return {
    algorithm: 'AES-256-GCM-CHUNKED',
    key: DEK_B64,
    content_nonce: CONTENT_NONCE,
    chunk_size: CHUNK_SIZE,
    chunk_count: CHUNK_COUNT,
    plaintext_size: PLAINTEXT_SIZE,
    ciphertext_size: PLAINTEXT_SIZE + GCM_TAG_BYTES * CHUNK_COUNT,
  }
}

/** 按生产布局把明文加密成密文分块，并拼接为 OSS 对象内容 */
async function encryptToCiphertext(
  plaintext: Uint8Array,
): Promise<{ ciphertext: Uint8Array; chunkLengths: number[] }> {
  const key = await importDataKey(DEK_B64)
  const nonce = new Uint8Array([0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77])
  const parts: Uint8Array[] = []
  for (let index = 0; index < CHUNK_COUNT; index += 1) {
    const start = index * CHUNK_SIZE
    const slice = plaintext.slice(start, Math.min(start + CHUNK_SIZE, plaintext.byteLength))
    parts.push(await encryptChunk(key, nonce, index, slice))
  }
  const chunkLengths = parts.map((part) => part.byteLength)
  const ciphertext = new Uint8Array(chunkLengths.reduce((sum, n) => sum + n, 0))
  let offset = 0
  for (const part of parts) {
    ciphertext.set(part, offset)
    offset += part.byteLength
  }
  return { ciphertext, chunkLengths }
}

/** 按 Range 请求头切出密文片段，模拟 OSS 支持 Range 的预签名 GET */
function rangeFetch(ciphertext: Uint8Array, receivedRanges: string[]) {
  return vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
    const range = (init?.headers as Record<string, string>).Range
    receivedRanges.push(range)
    const match = /^bytes=(\d+)-(\d+)$/.exec(range)
    if (!match) return Promise.resolve({ ok: false, status: 416, text: async () => 'bad range' })
    const start = Number(match[1])
    const end = Number(match[2])
    return Promise.resolve({
      ok: true,
      arrayBuffer: async () => ciphertext.slice(start, end + 1).buffer,
    })
  })
}

interface Harness {
  writes: Uint8Array[]
  picker: ReturnType<typeof vi.fn>
  close: ReturnType<typeof vi.fn>
}

/** 安装 showSaveFilePicker 桩（模拟 Chromium 流式落盘路径） */
function installSavePicker(): Harness {
  const writes: Uint8Array[] = []
  const close = vi.fn().mockResolvedValue(undefined)
  const createWritable = vi.fn().mockResolvedValue({
    write: vi.fn().mockImplementation(async (data: Uint8Array) => {
      writes.push(data)
    }),
    close,
  })
  const picker = vi.fn().mockResolvedValue({ createWritable })
  vi.stubGlobal('window', { showSaveFilePicker: picker })
  return { writes, picker, close }
}

function plaintext(size = PLAINTEXT_SIZE): Uint8Array {
  return Uint8Array.from({ length: size }, (_, i) => (i * 7 + 1) % 256)
}

/** 安装回退路径（<a download>）所需的 document / URL 桩，返回可断言的锚点 */
function installBlobDownload() {
  const created: { download?: string; href?: string } = {}
  const anchor = {
    set download(value: string) {
      created.download = value
    },
    set href(value: string) {
      created.href = value
    },
    click: vi.fn(),
    remove: vi.fn(),
  }
  vi.stubGlobal('document', {
    createElement: vi.fn().mockReturnValue(anchor),
    body: { appendChild: vi.fn() },
  })
  vi.stubGlobal('URL', {
    createObjectURL: vi.fn().mockReturnValue('blob:mock'),
    revokeObjectURL: vi.fn(),
  })
  return { anchor, created }
}

/** 浏览器拒绝写入本地文件时 File System Access API 抛出的错误 */
function notAllowedError(): DOMException {
  return new DOMException(
    'The request is not allowed by the user agent or the platform in the current context.',
    'NotAllowedError',
  )
}

afterEach(() => vi.unstubAllGlobals())

describe('downloadAndDecrypt', () => {
  it('按分块 Range 拉取并流式落盘，还原出原文', async () => {
    const original = plaintext()
    const { ciphertext, chunkLengths } = await encryptToCiphertext(original)
    const ranges: string[] = []
    vi.stubGlobal('fetch', rangeFetch(ciphertext, ranges))
    const { writes, picker, close } = installSavePicker()

    await downloadAndDecrypt(metadata(), 'https://bucket/obj', 'secret.bin')

    // Range 起点按密文块步长推进（明文块 + 16 字节 tag）
    expect(ranges).toEqual([
      `bytes=0-${chunkLengths[0] - 1}`,
      `bytes=${chunkLengths[0]}-${chunkLengths[0] + chunkLengths[1] - 1}`,
      `bytes=${chunkLengths[0] + chunkLengths[1]}-${ciphertext.byteLength - 1}`,
    ])
    expect(ranges[0]).toBe('bytes=0-19')
    expect(ranges[2]).toBe('bytes=40-57')

    // 落盘的每一块都是明文（不含 GCM tag）
    expect(writes.map((chunk) => chunk.byteLength)).toEqual([CHUNK_SIZE, CHUNK_SIZE, 2])
    const restored = new Uint8Array(PLAINTEXT_SIZE)
    let offset = 0
    for (const chunk of writes) {
      restored.set(chunk, offset)
      offset += chunk.byteLength
    }
    expect(Array.from(restored)).toEqual(Array.from(original))

    // 保存对话框使用原文件名，且写入流被关闭
    expect(picker).toHaveBeenCalledWith({ suggestedName: 'secret.bin' })
    expect(close).toHaveBeenCalledTimes(1)
  })

  it('用户在保存对话框中取消时不报错、不拉取任何数据', async () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('window', {
      showSaveFilePicker: vi.fn().mockRejectedValue(new DOMException('cancelled', 'AbortError')),
    })

    await expect(downloadAndDecrypt(metadata(), 'https://bucket/obj', 'secret.bin')).resolves.toBeUndefined()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('密文分块长度异常时抛错（避免把残缺文件落盘）', async () => {
    const original = plaintext()
    const { ciphertext } = await encryptToCiphertext(original)
    const ranges: string[] = []
    // 每块都少返回 1 字节
    const fetchMock = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
      ranges.push((init?.headers as Record<string, string>).Range)
      return Promise.resolve({
        ok: true,
        arrayBuffer: async () => ciphertext.slice(0, 10).buffer,
      })
    })
    vi.stubGlobal('fetch', fetchMock)
    installSavePicker()

    await expect(downloadAndDecrypt(metadata(), 'https://bucket/obj', 'secret.bin')).rejects.toThrow(
      '密文分块长度异常',
    )
  })

  it('不支持 File System Access API 时回退为整份解密后触发下载', async () => {
    const original = plaintext()
    const { ciphertext } = await encryptToCiphertext(original)
    const ranges: string[] = []
    vi.stubGlobal('fetch', rangeFetch(ciphertext, ranges))
    vi.stubGlobal('window', {}) // 没有 showSaveFilePicker
    const { anchor, created } = installBlobDownload()

    await downloadAndDecrypt(metadata(), 'https://bucket/obj', 'secret.bin')

    expect(ranges).toHaveLength(CHUNK_COUNT)
    expect(created.download).toBe('secret.bin')
    expect(anchor.click).toHaveBeenCalledTimes(1)
  })

  it('createWritable 被浏览器拒绝（NotAllowedError）时回退为整份下载', async () => {
    const original = plaintext()
    const { ciphertext } = await encryptToCiphertext(original)
    const ranges: string[] = []
    vi.stubGlobal('fetch', rangeFetch(ciphertext, ranges))
    vi.stubGlobal('window', {
      showSaveFilePicker: vi.fn().mockResolvedValue({
        createWritable: vi.fn().mockRejectedValue(notAllowedError()),
      }),
    })
    const { anchor, created } = installBlobDownload()

    await expect(
      downloadAndDecrypt(metadata(), 'https://bucket/obj', 'secret.bin'),
    ).resolves.toBeUndefined()

    expect(ranges).toHaveLength(CHUNK_COUNT)
    expect(created.download).toBe('secret.bin')
    expect(anchor.click).toHaveBeenCalledTimes(1)
  })

  it('保存对话框被环境拒绝（SecurityError）时回退为整份下载', async () => {
    const original = plaintext()
    const { ciphertext } = await encryptToCiphertext(original)
    vi.stubGlobal('fetch', rangeFetch(ciphertext, []))
    vi.stubGlobal('window', {
      showSaveFilePicker: vi
        .fn()
        .mockRejectedValue(new DOMException('must be handling a user gesture', 'SecurityError')),
    })
    const { anchor } = installBlobDownload()

    await downloadAndDecrypt(metadata(), 'https://bucket/obj', 'secret.bin')

    expect(anchor.click).toHaveBeenCalledTimes(1)
  })

  it('写入失败时放弃半成品，不提交截断文件', async () => {
    const original = plaintext()
    const { ciphertext } = await encryptToCiphertext(original)
    vi.stubGlobal('fetch', rangeFetch(ciphertext, []))
    const abort = vi.fn().mockResolvedValue(undefined)
    const close = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('window', {
      showSaveFilePicker: vi.fn().mockResolvedValue({
        createWritable: vi.fn().mockResolvedValue({
          write: vi.fn().mockRejectedValue(new Error('disk full')),
          close,
          abort,
        }),
      }),
    })

    await expect(
      downloadAndDecrypt(metadata(), 'https://bucket/obj', 'secret.bin'),
    ).rejects.toThrow('disk full')

    expect(abort).toHaveBeenCalledTimes(1)
    expect(close).not.toHaveBeenCalled()
  })
})
