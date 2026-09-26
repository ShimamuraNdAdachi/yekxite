import { beforeEach, describe, expect, it, vi, type Mock } from 'vitest'
import client from './client'
import { folderApi } from './folder'

vi.mock('./client', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const get = client.get as unknown as Mock
const post = client.post as unknown as Mock

beforeEach(() => vi.clearAllMocks())

describe('folderApi', () => {
  it('createFolder -> POST /drive/folder/create-folder', async () => {
    const payload = { folder_name: 'docs', parent_id: undefined }
    post.mockResolvedValue({ data: { id: 'f1', name: 'docs' } })

    await folderApi.createFolder(payload)
    expect(post).toHaveBeenCalledWith('/drive/folder/create-folder', payload)
  })

  it('getFolderItems -> GET /drive/folder/:id/items，透传取消信号', async () => {
    get.mockResolvedValue({ data: { folder_list: [], file_list: [] } })
    const controller = new AbortController()

    await folderApi.getFolderItems('home', controller.signal)
    expect(get).toHaveBeenCalledWith('/drive/folder/home/items', { signal: controller.signal })
  })

  it('deleteFolder -> GET /drive/folder/delete，folder_id 走 query', async () => {
    get.mockResolvedValue({ data: { success: true } })

    await folderApi.deleteFolder('f1')
    expect(get).toHaveBeenCalledWith('/drive/folder/delete', { params: { folder_id: 'f1' } })
  })
})
