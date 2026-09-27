/**
 * api/client.ts — Axios 实例及拦截器配置
 *
 * 创建一个预配置的 Axios 实例，统一处理：
 * 1. 请求拦截：自动从 Zustand store 获取 Token 并附加到 Authorization 头
 * 2. 响应拦截：遇到 401 时先尝试静默续期（refresh_token 换新 access_token）
 *    并重放原请求；续期失败、或重放后仍是 401，才登出并跳转登录页
 *
 * 401 分支的要点（frontend-issues.md F10）：
 * - 只处理"当前会话"的 401：换账号登录后，旧 token 的迟到响应不应把新会话踢下线
 *   （续期期间会话被更换时，同样不登出、不写入旧令牌）
 * - 排除认证接口自身：登录/注册失败的 401 不触发刷新与登出
 * - 每个请求只重放一次（config._retried），避免刷新后仍 401 时无限循环
 * - 重放后仍 401 表示"续期成功但新令牌依旧被拒"，会话已不可用 → 兜底登出
 *   （不再续期，因此不会循环）
 * - 并发 401 由 tokenRefresh 的单飞控制合并为一次刷新
 * - 用 React Router 跳转（utils/navigation.ts）而非 window.location.href，避免整页重载
 *   丢掉进行中的表单与上传
 *
 * 所有 API 模块通过该实例发送请求，无需各自处理 Token 和鉴权逻辑。
 */

import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { refreshAccessToken } from './tokenRefresh'
import { useAuthStore } from '../store/authStore'
import { navigateTo } from '../utils/navigation'
import { isAuthEndpoint, requestAuthorizationHeader } from '../utils/http'

/** 登录页路径：命中时不再重复跳转 */
const LOGIN_PATH = '/login'

/** 标记请求已经因 401 重放过一次，避免无限循环 */
type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean }

const client = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

// 请求拦截器：自动携带 Bearer Token
client.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

/**
 * 该请求是否仍属于当前会话：Authorization 头与 store 中的 access_token 一致。
 * 用于把"上一会话的迟到 401"（换账号/登出后旧请求才返回）排除在外。
 */
function isCurrentSessionRequest(config?: { headers?: unknown }): boolean {
  const token = useAuthStore.getState().token
  return !!token && requestAuthorizationHeader(config) === `Bearer ${token}`
}

/** 会话已不可用：清除本地登录态，并（若还在其它页面）回到登录页 */
function forceLogout(): void {
  useAuthStore.getState().logout()
  if (window.location.pathname !== LOGIN_PATH) {
    navigateTo(LOGIN_PATH, { replace: true })
  }
}

/**
 * 该 401 是否值得尝试续期：
 * 属于当前会话、不是认证接口自身、且本次请求还没重放过。
 */
function shouldRefreshToken(error: AxiosError): boolean {
  if (error.response?.status !== 401) return false
  // 续期用的是独立实例，这里的 url 一定是业务接口
  if (isAuthEndpoint(error.config?.url)) return false
  if ((error.config as RetriableConfig | undefined)?._retried) return false

  return isCurrentSessionRequest(error.config)
}

/**
 * 重放后仍是 401 是否需要兜底登出：续期成功但新令牌依旧被拒
 * （用户被停用、令牌被撤销、时钟偏差等），会话已不可用。
 * 只针对当前会话——期间若已登出/换账号，则不动新会话。
 */
function shouldForceLogoutAfterReplay(error: AxiosError): boolean {
  if (error.response?.status !== 401) return false
  if (isAuthEndpoint(error.config?.url)) return false
  if (!(error.config as RetriableConfig | undefined)?._retried) return false

  return isCurrentSessionRequest(error.config)
}

/** 用刷新后的新令牌重放原请求（请求拦截器会重新附上 Authorization 头） */
function replayRequest(config: InternalAxiosRequestConfig) {
  return client.request({ ...config, _retried: true } as RetriableConfig)
}

// 响应拦截器：401（非认证接口且属于当前会话）→ 续期并重放；续期失败或重放仍 401 → 兜底登出
client.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    // 新令牌也没被接受：会话已不可用，兜底登出（不再续期，不会循环）
    if (shouldForceLogoutAfterReplay(error)) {
      forceLogout()
      return Promise.reject(error)
    }

    if (!shouldRefreshToken(error)) {
      return Promise.reject(error)
    }

    const accessToken = await refreshAccessToken()
    if (accessToken) {
      return replayRequest(error.config as InternalAxiosRequestConfig)
    }

    // 续期失败：期间若已登出或换账号，这是上一会话的迟到 401，不能把新会话踢下线
    if (!isCurrentSessionRequest(error.config)) {
      return Promise.reject(error)
    }

    // 续期失败（refresh_token 过期、已被登出撤销等）：按未登录处理
    forceLogout()

    return Promise.reject(error)
  },
)

export default client
