// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { useAuthStore } from './authStore'

const LOGIN_RESPONSE = {
  access_token: 'token-1',
  refresh_token: 'refresh-1',
  user_id: 1,
  user_name: 'alice',
  email: 'alice@example.com',
}

beforeEach(() => {
  localStorage.clear()
  useAuthStore.getState().logout()
})

describe('setAuth', () => {
  it('同时持久化 access_token 与 refresh_token', () => {
    useAuthStore.getState().setAuth(LOGIN_RESPONSE)

    expect(useAuthStore.getState().token).toBe('token-1')
    expect(useAuthStore.getState().refreshToken).toBe('refresh-1')
    expect(localStorage.getItem('access_token')).toBe('token-1')
    expect(localStorage.getItem('refresh_token')).toBe('refresh-1')
    expect(useAuthStore.getState().isAuthenticated).toBe(true)
  })
})

describe('setToken', () => {
  it('静默续期只替换 access_token，保留 refresh_token 与用户信息', () => {
    useAuthStore.getState().setAuth(LOGIN_RESPONSE)
    useAuthStore.getState().setUser({
      user_name: 'alice',
      role: 'user',
      created_at: '2026-01-01',
    })

    useAuthStore.getState().setToken('token-2')

    expect(useAuthStore.getState().token).toBe('token-2')
    expect(localStorage.getItem('access_token')).toBe('token-2')
    expect(useAuthStore.getState().refreshToken).toBe('refresh-1')
    expect(useAuthStore.getState().user?.user_name).toBe('alice')
    expect(useAuthStore.getState().userStatus).toBe('ready')
  })
})

describe('logout', () => {
  it('清除两个令牌与用户信息', () => {
    useAuthStore.getState().setAuth(LOGIN_RESPONSE)

    useAuthStore.getState().logout()

    expect(useAuthStore.getState().token).toBeNull()
    expect(useAuthStore.getState().refreshToken).toBeNull()
    expect(useAuthStore.getState().isAuthenticated).toBe(false)
    expect(localStorage.getItem('access_token')).toBeNull()
    expect(localStorage.getItem('refresh_token')).toBeNull()
  })
})
