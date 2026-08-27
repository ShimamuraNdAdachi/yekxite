import { beforeEach, describe, expect, it, vi, type Mock } from 'vitest'
import client from './client'
import { articleApi } from './article'

vi.mock('./client', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const get = client.get as unknown as Mock
const post = client.post as unknown as Mock

beforeEach(() => vi.clearAllMocks())

describe('articleApi', () => {
  it('list -> POST /article/list，携带分页参数', async () => {
    const resp = { items: [], total: 0, page: 2, page_size: 20 }
    post.mockResolvedValue({ data: resp })

    await expect(articleApi.list(100, 2, 20)).resolves.toEqual(resp)
    expect(post).toHaveBeenCalledWith('/article/list', null, {
      params: { content_max_length: 100, page: 2, page_size: 20 },
    })
  })

  it('create -> POST /article/create', async () => {
    const payload = { title: 't', content: 'c', is_visible: true }
    post.mockResolvedValue({ data: { id: 'x' } })

    await articleApi.create(payload)
    expect(post).toHaveBeenCalledWith('/article/create', payload)
  })

  it('delete -> POST /article/delete，article_id 走 query', async () => {
    post.mockResolvedValue({ data: { success: true } })

    await articleApi.delete('encrypted-id')
    expect(post).toHaveBeenCalledWith('/article/delete', null, { params: { article_id: 'encrypted-id' } })
  })

  it('modify -> POST /article/modify', async () => {
    const payload = { id: 'encrypted-id', title: 't', is_visible: false }
    post.mockResolvedValue({ data: { id: 'encrypted-id' } })

    await articleApi.modify(payload)
    expect(post).toHaveBeenCalledWith('/article/modify', payload)
  })

  it('show -> GET /article/show', async () => {
    get.mockResolvedValue({ data: { id: 'encrypted-id' } })

    await articleApi.show('encrypted-id')
    expect(get).toHaveBeenCalledWith('/article/show', { params: { article_id: 'encrypted-id' } })
  })

  it('publicShow -> GET /article/public-show', async () => {
    get.mockResolvedValue({ data: { id: 'encrypted-id' } })

    await articleApi.publicShow('encrypted-id')
    expect(get).toHaveBeenCalledWith('/article/public-show', { params: { article_id: 'encrypted-id' } })
  })

  it('myList -> GET /article/my-articles，携带分页参数', async () => {
    const resp = { items: [], total: 0, page: 1, page_size: 10 }
    get.mockResolvedValue({ data: resp })

    await expect(articleApi.myList(200)).resolves.toEqual(resp)
    expect(get).toHaveBeenCalledWith('/article/my-articles', {
      params: { content_max_length: 200, page: 1, page_size: 10 },
    })
  })

  it('allId -> GET /article/all-id', async () => {
    get.mockResolvedValue({ data: ['a', 'b'] })

    await expect(articleApi.allId()).resolves.toEqual(['a', 'b'])
    expect(get).toHaveBeenCalledWith('/article/all-id')
  })
})
