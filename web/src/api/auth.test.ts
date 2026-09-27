import { beforeEach, describe, expect, it, vi, type Mock } from 'vitest'
import client from './client'
import { authApi } from './auth'

vi.mock('./client', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const post = client.post as unknown as Mock

beforeEach(() => vi.clearAllMocks())

describe('authApi', () => {
  it('signUp -> POST /auth/sign-up 并解包 data', async () => {
    const payload = { user_name: 'alice', password: 'secret' }
    const resp = { id: 1, user_name: 'alice', role: 'user', created_at: '2026-01-01' }
    post.mockResolvedValue({ data: resp })

    await expect(authApi.signUp(payload)).resolves.toEqual(resp)
    expect(post).toHaveBeenCalledWith('/auth/sign-up', payload)
  })

  it('signIn -> POST /auth/sign-in 并解包 data', async () => {
    const payload = { unique_identifier: 'alice', password: 'secret' }
    const resp = { access_token: 'at', refresh_token: 'rt', user_id: 1 }
    post.mockResolvedValue({ data: resp })

    await expect(authApi.signIn(payload)).resolves.toEqual(resp)
    expect(post).toHaveBeenCalledWith('/auth/sign-in', payload)
  })

  it('refresh -> POST /auth/refresh 并解包 data', async () => {
    const resp = { access_token: 'at2' }
    post.mockResolvedValue({ data: resp })

    await expect(authApi.refresh('rt')).resolves.toEqual(resp)
    expect(post).toHaveBeenCalledWith('/auth/refresh', { refresh_token: 'rt' })
  })

  it('logOut -> POST /auth/log-out', async () => {
    post.mockResolvedValue({ data: { success: true } })

    await authApi.logOut()
    expect(post).toHaveBeenCalledWith('/auth/log-out')
  })
})
