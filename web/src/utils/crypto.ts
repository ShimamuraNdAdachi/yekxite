/**
 * utils/crypto.ts — 客户端分块加密（WebCrypto AES-GCM）
 *
 * 与后端约定的加密布局（前后端必须逐字节一致）：
 * - 算法：AES-256-GCM，每文件一个 32 字节 DEK（由服务端生成并托管）
 * - 分块：明文每 chunk_size 字节一块；密文块 = 明文块 + 16 字节 GCM tag
 * - 每块 IV（12B）：content_nonce(8) ‖ uint32_be(chunk_index)
 * - AAD（16B）："ykx1" ‖ content_nonce(8) ‖ uint32_be(chunk_index)
 *   （绑定版本与分块位置，防止分块重排/拼接）
 * - OSS part_number = chunk_index + 1
 *
 * 注意：密钥由服务端托管，后端可解密；这是「服务端托管密钥」模型，
 * 不等价于零知识的端到端加密。
 */

/** GCM 认证标签长度 */
export const GCM_TAG_BYTES = 16
/** GCM IV 长度 */
export const IV_BYTES = 12
/** 每文件随机前缀长度（content_nonce） */
export const CONTENT_NONCE_BYTES = 8

const AAD_MAGIC = new Uint8Array([0x79, 0x6b, 0x78, 0x31]) // "ykx1"

/** 分块数量：ceil(fileSize / chunkSize)，空文件按 1 块处理 */
export function chunkCount(fileSize: number, chunkSize: number): number {
  if (fileSize <= 0) return 1
  return Math.ceil(fileSize / chunkSize)
}

/** 密文块长度 = 明文长度 + GCM tag */
export function ciphertextLength(plaintextLength: number): number {
  return plaintextLength + GCM_TAG_BYTES
}

/** 第 index 块的明文长度（末块可能不足 chunk_size） */
export function plaintextLengthOfChunk(
  index: number,
  chunkCountValue: number,
  chunkSize: number,
  plaintextSize: number,
): number {
  if (index === chunkCountValue - 1) return plaintextSize - index * chunkSize
  return chunkSize
}

/** 组装第 index 块的 12 字节 IV */
export function buildChunkIv(
  contentNonce: Uint8Array<ArrayBuffer>,
  chunkIndex: number,
): Uint8Array<ArrayBuffer> {
  const iv = new Uint8Array(IV_BYTES)
  iv.set(contentNonce.subarray(0, CONTENT_NONCE_BYTES), 0)
  new DataView(iv.buffer).setUint32(CONTENT_NONCE_BYTES, chunkIndex, false)
  return iv
}

/** 组装第 index 块的 16 字节 AAD */
export function buildChunkAad(
  contentNonce: Uint8Array<ArrayBuffer>,
  chunkIndex: number,
): Uint8Array<ArrayBuffer> {
  const aad = new Uint8Array(AAD_MAGIC.length + CONTENT_NONCE_BYTES + 4)
  aad.set(AAD_MAGIC, 0)
  aad.set(contentNonce.subarray(0, CONTENT_NONCE_BYTES), AAD_MAGIC.length)
  new DataView(aad.buffer).setUint32(AAD_MAGIC.length + CONTENT_NONCE_BYTES, chunkIndex, false)
  return aad
}

/** 由 base64 的 DEK 导入不可导出的 AES-GCM 密钥 */
export async function importDataKey(base64Key: string): Promise<CryptoKey> {
  return crypto.subtle.importKey('raw', base64ToBytes(base64Key), { name: 'AES-GCM' }, false, [
    'encrypt',
    'decrypt',
  ])
}

/** 加密单个分块 */
export async function encryptChunk(
  key: CryptoKey,
  contentNonce: Uint8Array<ArrayBuffer>,
  chunkIndex: number,
  plaintext: Uint8Array<ArrayBuffer>,
): Promise<Uint8Array<ArrayBuffer>> {
  const ciphertext = await crypto.subtle.encrypt(
    {
      name: 'AES-GCM',
      iv: buildChunkIv(contentNonce, chunkIndex),
      additionalData: buildChunkAad(contentNonce, chunkIndex),
    },
    key,
    plaintext,
  )
  return new Uint8Array(ciphertext)
}

/** 解密单个分块；IV/AAD 不匹配或 tag 校验失败时抛错 */
export async function decryptChunk(
  key: CryptoKey,
  contentNonce: Uint8Array<ArrayBuffer>,
  chunkIndex: number,
  ciphertext: Uint8Array<ArrayBuffer>,
): Promise<Uint8Array<ArrayBuffer>> {
  const plaintext = await crypto.subtle.decrypt(
    {
      name: 'AES-GCM',
      iv: buildChunkIv(contentNonce, chunkIndex),
      additionalData: buildChunkAad(contentNonce, chunkIndex),
    },
    key,
    ciphertext,
  )
  return new Uint8Array(plaintext)
}

/** base64 → 字节 */
export function base64ToBytes(value: string): Uint8Array<ArrayBuffer> {
  const binary = atob(value)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i)
  }
  return bytes
}

/** hex → 字节 */
export function hexToBytes(value: string): Uint8Array<ArrayBuffer> {
  if (value.length % 2 !== 0) {
    throw new Error('invalid hex string')
  }
  const bytes = new Uint8Array(value.length / 2)
  for (let i = 0; i < bytes.length; i += 1) {
    bytes[i] = Number.parseInt(value.slice(i * 2, i * 2 + 2), 16)
  }
  return bytes
}
