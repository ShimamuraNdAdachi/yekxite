import { beforeEach, describe, expect, it, vi, type Mock } from 'vitest'
import client from './client'
import { userApi } from './user'

vi.mock('./client', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const post = client.post as unknown as Mock

beforeEach(() => vi.clearAllMocks())

describe('userApi', () => {
  it('getMe -> POST /user/me 并解包 data', async () => {
    const resp = { user_name: 'alice', role: 'user', created_at: '2026-01-01' }
    post.mockResolvedValue({ data: resp })

    await expect(userApi.getMe()).resolves.toEqual(resp)
    expect(post).toHaveBeenCalledWith('/user/me')
  })
})
