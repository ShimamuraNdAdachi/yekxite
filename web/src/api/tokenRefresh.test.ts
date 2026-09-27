// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AxiosAdapter, AxiosInstance } from 'axios'

/**
 * tokenRefresh.ts 在模块加载时自建 axios 实例，client.ts 则需要真实的
 * interceptors / adapter 行为。因此这里只包装 axios.create 以捕获被创建的实例，
 * AxiosError、请求/响应拦截器、请求分发等仍走真实实现。
 */
const { created } = vi.hoisted(() => ({ created: [] as AxiosInstance[] }))
vi.mock('axios', async (importOriginal) => {
  const actual = await importOriginal<typeof import('axios')>()
  return {
    ...actual,
    default: Object.assign({}, actual.default, {
      create: (...args: unknown[]) => {
        const instance = (actual.default.create as (...a: unknown[]) => AxiosInstance)(...args)
        created.push(instance)
        return instance
      },
    }),
  }
})

vi.mock('../utils/navigation', () => ({ navigateTo: vi.fn() }))

// 导入顺序决定 created 下标：tokenRefresh 先建刷新实例（created[0]），client 随后（created[1]）
import { refreshAccessToken } from './tokenRefresh'
import client from './client'
import { useAuthStore } from '../store/authStore'
import { navigateTo } from '../utils/navigation'

/** 刷新实例（api/tokenRefresh.ts）的 post：替换真实网络调用，但保留其单飞逻辑 */
const refreshPost = vi.spyOn(created[0], 'post')

const LOGIN_RESPONSE = {
  access_token: 'token-1',
  refresh_token: 'refresh-1',
  user_id: 1,
  user_name: 'alice',
}

function signIn() {
  useAuthStore.getState().setAuth(LOGIN_RESPONSE)
}

function refreshResponse(accessToken: string) {
  return { data: { success: true, message: 'ok', data: { access_token: accessToken } } }
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  useAuthStore.getState().logout()
})

// 用例结束后清掉内存态，避免污染同一进程内其它测试文件共享的 store
afterEach(() => {
  useAuthStore.getState().logout()
})

describe('refreshAccessToken', () => {
  it('用存储的 refresh_token 换取新令牌并写回', async () => {
    signIn()
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    await expect(refreshAccessToken()).resolves.toBe('token-2')

    expect(refreshPost).toHaveBeenCalledWith('/auth/refresh', { refresh_token: 'refresh-1' })
    expect(useAuthStore.getState().token).toBe('token-2')
    expect(localStorage.getItem('access_token')).toBe('token-2')
    // 后端不轮换 refresh_token，本地也不应改动
    expect(useAuthStore.getState().refreshToken).toBe('refresh-1')
  })

  it('没有 refresh_token 时不发请求', async () => {
    useAuthStore.setState({ token: 'token-1', refreshToken: null, isAuthenticated: true })

    await expect(refreshAccessToken()).resolves.toBeNull()
    expect(refreshPost).not.toHaveBeenCalled()
  })

  it('刷新失败返回 null 且不动本地令牌', async () => {
    signIn()
    refreshPost.mockRejectedValue(new Error('401'))

    await expect(refreshAccessToken()).resolves.toBeNull()
    expect(useAuthStore.getState().token).toBe('token-1')
  })

  it('响应缺少 access_token 时视为失败', async () => {
    signIn()
    refreshPost.mockResolvedValue({ data: { success: false } })

    await expect(refreshAccessToken()).resolves.toBeNull()
    expect(useAuthStore.getState().token).toBe('token-1')
  })

  it('单飞：并发调用只发一次刷新请求', async () => {
    signIn()
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    const [a, b] = await Promise.all([refreshAccessToken(), refreshAccessToken()])

    expect(a).toBe('token-2')
    expect(b).toBe('token-2')
    expect(refreshPost).toHaveBeenCalledTimes(1)
  })

  it('刷新结束后再次调用会重新发起请求', async () => {
    signIn()
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    await refreshAccessToken()
    await refreshAccessToken()

    expect(refreshPost).toHaveBeenCalledTimes(2)
  })

  it('续期期间会话已更换：不把旧会话的令牌写回', async () => {
    signIn() // 会话 A
    let resolveRefresh: (value: unknown) => void = () => {}
    refreshPost.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveRefresh = resolve
        }),
    )

    const pending = refreshAccessToken()

    // 刷新在飞时换账号登录（会话 B）
    useAuthStore.getState().setAuth({
      access_token: 'token-B',
      refresh_token: 'refresh-B',
      user_id: 2,
      user_name: 'bob',
    })

    resolveRefresh(refreshResponse('token-A2'))

    await expect(pending).resolves.toBeNull()
    expect(useAuthStore.getState().token).toBe('token-B')
    expect(useAuthStore.getState().refreshToken).toBe('refresh-B')
    expect(localStorage.getItem('access_token')).toBe('token-B')
  })
})

describe('client 响应拦截器（401 续期重放）', () => {
  /** 业务请求实际走的适配器；用 mock 替代真实网络 */
  let adapter: ReturnType<typeof vi.fn>

  beforeEach(() => {
    localStorage.clear()
    // client.ts 与断言读的是同一个 store 单例（模块只加载一次）
    useAuthStore.setState({
      token: 'token-1',
      refreshToken: 'refresh-1',
      isAuthenticated: true,
      user: null,
    })
    adapter = vi.fn()
    client.defaults.adapter = adapter as unknown as AxiosAdapter
  })

  /** 构造一个 axios 风格的 401 错误（带原始请求 config） */
  function axios401(config: Record<string, unknown>) {
    return Object.assign(new Error('Unauthorized'), {
      isAxiosError: true,
      response: { status: 401, data: { success: false } },
      config,
    })
  }

  function authorizedConfig(extra: Record<string, unknown> = {}) {
    return {
      url: '/drive/folder/home/items',
      method: 'get',
      headers: { Authorization: 'Bearer token-1' },
      ...extra,
    }
  }

  /** 首个业务请求 401，重放的请求成功 */
  function failOnceThenSucceed() {
    adapter
      .mockRejectedValueOnce(axios401(authorizedConfig()))
      .mockResolvedValueOnce({ status: 200, data: { ok: true }, headers: {}, config: {} })
  }

  it('续期成功：用新令牌重放原请求', async () => {
    failOnceThenSucceed()
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    const res = await client.get('/drive/folder/home/items')

    expect(res.status).toBe(200)
    expect(refreshPost).toHaveBeenCalledTimes(1)
    expect(adapter).toHaveBeenCalledTimes(2)
    // 重放走的是同一个业务请求，且被标记为已重放
    expect(adapter.mock.calls[1][0].url).toBe('/drive/folder/home/items')
    expect(adapter.mock.calls[1][0]._retried).toBe(true)
    expect(adapter.mock.calls[1][0].headers.Authorization).toBe('Bearer token-2')
  })

  it('续期失败：登出并跳转登录页，原错误继续抛出', async () => {
    adapter.mockRejectedValue(axios401(authorizedConfig()))
    refreshPost.mockRejectedValue(new Error('401'))

    await expect(client.get('/drive/folder/home/items')).rejects.toThrow('Unauthorized')

    expect(adapter).toHaveBeenCalledTimes(1)
    expect(useAuthStore.getState().isAuthenticated).toBe(false)
    expect(useAuthStore.getState().token).toBeNull()
    expect(navigateTo).toHaveBeenCalledWith('/login', { replace: true })
  })

  it('认证接口自身的 401 不触发续期', async () => {
    adapter.mockRejectedValue(axios401(authorizedConfig({ url: '/auth/sign-in' })))
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    await expect(client.post('/auth/sign-in', {})).rejects.toThrow('Unauthorized')

    expect(refreshPost).not.toHaveBeenCalled()
    expect(adapter).toHaveBeenCalledTimes(1)
    expect(useAuthStore.getState().isAuthenticated).toBe(true)
  })

  it('非当前会话的迟到 401 不触发续期', async () => {
    adapter.mockRejectedValue(
      axios401(authorizedConfig({ headers: { Authorization: 'Bearer token-old' } })),
    )
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    await expect(client.get('/drive/folder/home/items')).rejects.toThrow('Unauthorized')

    expect(refreshPost).not.toHaveBeenCalled()
  })

  it('重放后仍 401：不再续期并兜底登出', async () => {
    // 首次 401 带旧令牌；重放带续期后的新令牌（config 上带 _retried，与真实 axios 一致）且同样被拒
    adapter
      .mockRejectedValueOnce(axios401(authorizedConfig()))
      .mockRejectedValueOnce(
        axios401(
          authorizedConfig({ headers: { Authorization: 'Bearer token-2' }, _retried: true }),
        ),
      )
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    await expect(client.get('/drive/folder/home/items')).rejects.toThrow('Unauthorized')

    // 只续期一次、只重放一次（不循环），随后兜底登出
    expect(refreshPost).toHaveBeenCalledTimes(1)
    expect(adapter).toHaveBeenCalledTimes(2)
    expect(useAuthStore.getState().isAuthenticated).toBe(false)
    expect(useAuthStore.getState().token).toBeNull()
    expect(navigateTo).toHaveBeenCalledWith('/login', { replace: true })
  })

  it('重放后仍 401 但已非当前会话：不登出新会话', async () => {
    // 重放的 401 携带的不是当前令牌（上一会话的迟到响应）
    adapter
      .mockRejectedValueOnce(axios401(authorizedConfig()))
      .mockRejectedValueOnce(
        axios401(
          authorizedConfig({ headers: { Authorization: 'Bearer token-old' }, _retried: true }),
        ),
      )
    refreshPost.mockResolvedValue(refreshResponse('token-2'))

    await expect(client.get('/drive/folder/home/items')).rejects.toThrow('Unauthorized')

    expect(refreshPost).toHaveBeenCalledTimes(1)
    expect(adapter).toHaveBeenCalledTimes(2)
    expect(useAuthStore.getState().isAuthenticated).toBe(true)
    expect(navigateTo).not.toHaveBeenCalled()
  })

  it('并发 401 共用一次续期', async () => {
    // 两个首次请求都在重放之前到达，因此先排两次 401，之后的重放一律成功
    adapter
      .mockRejectedValueOnce(axios401(authorizedConfig()))
      .mockRejectedValueOnce(axios401(authorizedConfig()))
      .mockResolvedValue({ status: 200, data: { ok: true }, headers: {}, config: {} })
    // 让刷新慢一拍，确保两个 401 都在刷新在飞时到达
    refreshPost.mockImplementation(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0))
      return refreshResponse('token-2')
    })

    const [a, b] = await Promise.all([
      client.get('/drive/folder/home/items'),
      client.get('/article/list'),
    ])

    expect(a.status).toBe(200)
    expect(b.status).toBe(200)
    expect(refreshPost).toHaveBeenCalledTimes(1)
    expect(adapter).toHaveBeenCalledTimes(4)
  })

  it('续期期间换账号：不登出新会话', async () => {
    adapter.mockRejectedValueOnce(axios401(authorizedConfig()))
    let resolveRefresh: (value: unknown) => void = () => {}
    refreshPost.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveRefresh = resolve
        }),
    )

    // 先接住 rejection，避免用例结束前出现 unhandled rejection
    const outcome = client
      .get('/drive/folder/home/items')
      .then(() => null)
      .catch((err: unknown) => err as Error)

    await vi.waitFor(() => expect(refreshPost).toHaveBeenCalledTimes(1))

    // 刷新在飞时换账号登录（会话 B）
    useAuthStore.getState().setAuth({
      access_token: 'token-B',
      refresh_token: 'refresh-B',
      user_id: 2,
      user_name: 'bob',
    })
    resolveRefresh(refreshResponse('token-A2'))

    expect((await outcome)?.message).toBe('Unauthorized')
    // 新会话不受影响：既没被登出，也没被写入旧令牌
    expect(useAuthStore.getState().token).toBe('token-B')
    expect(useAuthStore.getState().isAuthenticated).toBe(true)
    expect(navigateTo).not.toHaveBeenCalled()
    // 旧请求也没有被重放
    expect(adapter).toHaveBeenCalledTimes(1)
  })
})
