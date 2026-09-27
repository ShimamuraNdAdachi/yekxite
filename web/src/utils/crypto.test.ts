/**
 * utils/crypto.test.ts — 客户端分块加密契约
 *
 * 这些断言锁死前后端逐字节必须一致的加密布局：
 * 分块数量、密文长度、IV/AAD 组装方式、AAD 版本魔数。
 * 一旦改动，后端 backend/app/utils 的对应实现与已上传文件将无法解密。
 */

import { describe, expect, it } from 'vitest'
import {
  CONTENT_NONCE_BYTES,
  GCM_TAG_BYTES,
  IV_BYTES,
  base64ToBytes,
  buildChunkAad,
  buildChunkIv,
  chunkCount,
  ciphertextLength,
  decryptChunk,
  encryptChunk,
  hexToBytes,
  importDataKey,
  plaintextLengthOfChunk,
} from './crypto'

const CHUNK = 1024

function bytesToBase64(bytes: Uint8Array): string {
  let binary = ''
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return btoa(binary)
}

function randomKeyBase64(): string {
  return bytesToBase64(crypto.getRandomValues(new Uint8Array(32)))
}

function randomNonce(): Uint8Array<ArrayBuffer> {
  return crypto.getRandomValues(new Uint8Array(CONTENT_NONCE_BYTES))
}

/** Node 的 getRandomValues 单次上限 65536 字节，大缓冲需分片填充 */
function randomBytes(length: number): Uint8Array<ArrayBuffer> {
  const bytes = new Uint8Array(length)
  for (let offset = 0; offset < length; offset += 65536) {
    crypto.getRandomValues(bytes.subarray(offset, Math.min(offset + 65536, length)))
  }
  return bytes
}

/** 大缓冲逐元素比较代价过高，改用摘要比对 */
async function digestHex(bytes: Uint8Array<ArrayBuffer>): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', bytes)
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('')
}

/** 按加密布局分块加密整份明文（与 uploadChunkedEncrypted 的循环同构） */
async function encryptAll(
  plaintext: Uint8Array<ArrayBuffer>,
  chunkSize: number,
): Promise<{ key: CryptoKey; nonce: Uint8Array<ArrayBuffer>; chunks: Uint8Array<ArrayBuffer>[] }> {
  const key = await importDataKey(randomKeyBase64())
  const nonce = randomNonce()
  const count = chunkCount(plaintext.byteLength, chunkSize)
  const chunks: Uint8Array<ArrayBuffer>[] = []
  for (let index = 0; index < count; index += 1) {
    const start = index * chunkSize
    const slice = plaintext.slice(start, Math.min(start + chunkSize, plaintext.byteLength))
    chunks.push(await encryptChunk(key, nonce, index, slice))
  }
  return { key, nonce, chunks }
}

async function decryptAll(
  key: CryptoKey,
  nonce: Uint8Array<ArrayBuffer>,
  chunks: Uint8Array<ArrayBuffer>[],
): Promise<Uint8Array<ArrayBuffer>> {
  const parts: Uint8Array<ArrayBuffer>[] = []
  for (let index = 0; index < chunks.length; index += 1) {
    parts.push(await decryptChunk(key, nonce, index, chunks[index]))
  }
  const total = parts.reduce((sum, part) => sum + part.byteLength, 0)
  const merged = new Uint8Array(total)
  let offset = 0
  for (const part of parts) {
    merged.set(part, offset)
    offset += part.byteLength
  }
  return merged
}

describe('chunkCount', () => {
  it('空文件按 1 块处理（否则会产生 0 块无密文可存）', () => {
    expect(chunkCount(0, CHUNK)).toBe(1)
  })

  it('整除边界不多出空块', () => {
    expect(chunkCount(1, CHUNK)).toBe(1)
    expect(chunkCount(CHUNK, CHUNK)).toBe(1)
    expect(chunkCount(CHUNK + 1, CHUNK)).toBe(2)
    expect(chunkCount(CHUNK * 3, CHUNK)).toBe(3)
    expect(chunkCount(CHUNK * 3 + 1, CHUNK)).toBe(4)
  })
})

describe('ciphertextLength', () => {
  it('每块恰好增加一个 GCM tag', () => {
    expect(GCM_TAG_BYTES).toBe(16)
    expect(ciphertextLength(0)).toBe(16)
    expect(ciphertextLength(1)).toBe(17)
    expect(ciphertextLength(5 * 1024 * 1024)).toBe(5 * 1024 * 1024 + 16)
  })
})

describe('plaintextLengthOfChunk', () => {
  it('末块取剩余字节，其余块为满块', () => {
    // 2500 字节 / 1024 = 3 块 -> 1024, 1024, 452
    expect(plaintextLengthOfChunk(0, 3, CHUNK, 2500)).toBe(CHUNK)
    expect(plaintextLengthOfChunk(1, 3, CHUNK, 2500)).toBe(CHUNK)
    expect(plaintextLengthOfChunk(2, 3, CHUNK, 2500)).toBe(2500 - 2 * CHUNK)
    // 单块文件
    expect(plaintextLengthOfChunk(0, 1, CHUNK, 10)).toBe(10)
  })
})

describe('buildChunkIv', () => {
  it('前 8 字节为 content_nonce，后 4 字节为大端 chunk_index', () => {
    const nonce = hexToBytes('0102030405060708')
    const iv = buildChunkIv(nonce, 2)

    expect(iv.byteLength).toBe(IV_BYTES)
    expect(Array.from(iv.subarray(0, CONTENT_NONCE_BYTES))).toEqual(Array.from(nonce))
    expect(new DataView(iv.buffer).getUint32(CONTENT_NONCE_BYTES, false)).toBe(2)
  })

  it('随 index 变化，保证每块 IV 唯一', () => {
    const nonce = randomNonce()
    const ivs = [0, 1, 2, 1024].map((index) => Array.from(buildChunkIv(nonce, index)).join(','))
    expect(new Set(ivs).size).toBe(ivs.length)
  })
})

describe('buildChunkAad', () => {
  it('长度为 16 字节且以版本魔数 "ykx1" 开头', () => {
    const aad = buildChunkAad(randomNonce(), 0)
    expect(aad.byteLength).toBe(16)
    expect(Array.from(aad.subarray(0, 4))).toEqual([0x79, 0x6b, 0x78, 0x31])
  })

  it('绑定分块位置：不同 index 的 AAD 不同', () => {
    const nonce = randomNonce()
    expect(Array.from(buildChunkAad(nonce, 1))).not.toEqual(Array.from(buildChunkAad(nonce, 2)))
  })
})

describe('base64ToBytes / hexToBytes', () => {
  it('base64 往返一致', () => {
    const bytes = new Uint8Array([0, 1, 127, 128, 255])
    expect(Array.from(base64ToBytes(bytesToBase64(bytes)))).toEqual(Array.from(bytes))
  })

  it('hex 解析为字节', () => {
    expect(Array.from(hexToBytes('00ff10'))).toEqual([0, 255, 16])
  })

  it('奇数长度 hex 直接抛错（避免静默截断）', () => {
    expect(() => hexToBytes('abc')).toThrow('invalid hex string')
  })
})

describe('importDataKey', () => {
  it('导入的 AES-GCM 密钥不可导出（不泄露 DEK 材料）', async () => {
    const key = await importDataKey(randomKeyBase64())
    expect(key.algorithm.name).toBe('AES-GCM')
    expect(key.extractable).toBe(false)
    await expect(crypto.subtle.exportKey('raw', key)).rejects.toBeTruthy()
  })

  it('非法长度（20 字节）的密钥导入失败', async () => {
    // AES-GCM 只接受 128/192/256 位，20 字节必须被拒绝
    await expect(importDataKey(bytesToBase64(new Uint8Array(20)))).rejects.toBeTruthy()
  })
})

describe('分块加解密往返', () => {
  it('单字节明文往返', async () => {
    const plaintext = new Uint8Array([0x42])
    const { key, nonce, chunks } = await encryptAll(plaintext, CHUNK)

    expect(chunks).toHaveLength(1)
    expect(chunks[0].byteLength).toBe(1 + GCM_TAG_BYTES)
    expect(Array.from(await decryptAll(key, nonce, chunks))).toEqual(Array.from(plaintext))
  })

  it('多分块（含不足整块的末块）往返', async () => {
    const plaintext = randomBytes(CHUNK * 2 + 452)
    const { key, nonce, chunks } = await encryptAll(plaintext, CHUNK)

    expect(chunks).toHaveLength(3)
    expect(chunks[0].byteLength).toBe(CHUNK + GCM_TAG_BYTES)
    expect(chunks[1].byteLength).toBe(CHUNK + GCM_TAG_BYTES)
    expect(chunks[2].byteLength).toBe(452 + GCM_TAG_BYTES)
    expect(Array.from(await decryptAll(key, nonce, chunks))).toEqual(Array.from(plaintext))
  })

  it('5 MiB 全满块往返（生产分块大小）', async () => {
    const chunkSize = 5 * 1024 * 1024
    const plaintext = randomBytes(chunkSize)
    const { key, nonce, chunks } = await encryptAll(plaintext, chunkSize)

    expect(chunks).toHaveLength(1)
    expect(chunks[0].byteLength).toBe(chunkSize + GCM_TAG_BYTES)
    const decrypted = await decryptAll(key, nonce, chunks)
    expect(decrypted.byteLength).toBe(chunkSize)
    expect(await digestHex(decrypted)).toBe(await digestHex(plaintext))
  })

  it('相同明文两次加密产生不同密文（IV 随机）', async () => {
    const plaintext = new Uint8Array([1, 2, 3, 4])
    const first = await encryptAll(plaintext, CHUNK)
    const second = await encryptAll(plaintext, CHUNK)
    expect(Array.from(first.chunks[0])).not.toEqual(Array.from(second.chunks[0]))
  })
})

describe('分块绑定的完整性保护', () => {
  it('用错误的 chunk_index 解密失败（防分块重排）', async () => {
    const plaintext = randomBytes(CHUNK * 2)
    const { key, nonce, chunks } = await encryptAll(plaintext, CHUNK)

    await expect(decryptChunk(key, nonce, 1, chunks[0])).rejects.toBeTruthy()
    await expect(decryptChunk(key, nonce, 0, chunks[1])).rejects.toBeTruthy()
  })

  it('错误的 content_nonce 解密失败', async () => {
    const plaintext = randomBytes(CHUNK)
    const { key, chunks } = await encryptAll(plaintext, CHUNK)

    await expect(decryptChunk(key, randomNonce(), 0, chunks[0])).rejects.toBeTruthy()
  })

  it('错误的密钥解密失败', async () => {
    const plaintext = randomBytes(CHUNK)
    const { nonce, chunks } = await encryptAll(plaintext, CHUNK)

    const otherKey = await importDataKey(randomKeyBase64())
    await expect(decryptChunk(otherKey, nonce, 0, chunks[0])).rejects.toBeTruthy()
  })

  it('密文被篡改（tag 校验失败）时抛错', async () => {
    const plaintext = randomBytes(CHUNK)
    const { key, nonce, chunks } = await encryptAll(plaintext, CHUNK)

    const tampered = new Uint8Array(chunks[0])
    tampered[0] ^= 0xff
    await expect(decryptChunk(key, nonce, 0, tampered)).rejects.toBeTruthy()
  })
})
