import { beforeEach, describe, expect, it, vi, type Mock } from 'vitest'
import client from './client'
import { fileApi } from './file'

vi.mock('./client', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const get = client.get as unknown as Mock
const post = client.post as unknown as Mock

beforeEach(() => vi.clearAllMocks())

describe('fileApi', () => {
  it('getUploadConfig -> GET /drive/file/upload/config', async () => {
    get.mockResolvedValue({ data: { chunk_size: 5, max_file_size: 100 } })

    await fileApi.getUploadConfig()
    expect(get).toHaveBeenCalledWith('/drive/file/upload/config')
  })

  it('createUploadTask -> POST /drive/file/upload/task', async () => {
    const payload = {
      file_hash: 'hash',
      file_size: 10,
      file_name: 'a.txt',
      parent_folder_id: undefined,
    }
    post.mockResolvedValue({ data: { upload_id: 'u1', signature: {} } })

    await fileApi.createUploadTask(payload)
    expect(post).toHaveBeenCalledWith('/drive/file/upload/task', payload)
  })

  it('getFileData -> GET /drive/file/get-data，file_id 走 query', async () => {
    get.mockResolvedValue({ data: { id: 'f1', file_name: 'a.txt' } })

    await fileApi.getFileData('f1')
    expect(get).toHaveBeenCalledWith('/drive/file/get-data', { params: { file_id: 'f1' } })
  })

  it('getDownloadUrl -> GET /drive/file/download-url，file_id 走 query', async () => {
    const resp = { url: 'https://oss/1', method: 'GET', expires_at: '2026-01-01' }
    get.mockResolvedValue({ data: resp })

    await expect(fileApi.getDownloadUrl('f1')).resolves.toEqual(resp)
    expect(get).toHaveBeenCalledWith('/drive/file/download-url', { params: { file_id: 'f1' } })
  })

  it('deleteFile -> GET /drive/file/delete，file_id 走 query', async () => {
    get.mockResolvedValue({ data: { success: true } })

    await fileApi.deleteFile('f1')
    expect(get).toHaveBeenCalledWith('/drive/file/delete', { params: { file_id: 'f1' } })
  })
})
