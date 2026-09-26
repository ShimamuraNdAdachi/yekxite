/**
 * utils/http.ts — HTTP / 错误信息相关的纯工具函数
 *
 * 统一 axios 错误的展示口径（frontend-issues.md F8）：页面不再各自内联强转
 * `err.response.data.detail`，而是统一调用 getErrorMessage。
 */

import { OssUploadError } from './file'

/** 后端统一响应体（成功与失败同构） */
interface ResultBody {
  success?: boolean
  message?: string
  detail?: unknown
}

/** 认证接口前缀：这些接口自身的 401 表示"账号密码错误"，不应触发登出跳转 */
export const AUTH_ENDPOINT_PREFIX = '/auth/'

/** 请求 url 是否属于认证接口（url 为 axios config.url，即 baseURL 之后的相对路径） */
export function isAuthEndpoint(url?: string): boolean {
  return typeof url === 'string' && url.startsWith(AUTH_ENDPOINT_PREFIX)
}

/**
 * 是否应当因 401 强制登出并跳转登录页。
 *
 * 排除认证接口：登录/注册失败同样是 401，若在此分支登出并跳转，会把用户
 * 从登录页刷走，也丢失已填写的表单（frontend-issues.md F10）。
 */
export function shouldForceLogout(status: number | undefined, url?: string): boolean {
  return status === 401 && !isAuthEndpoint(url)
}

/**
 * 读取请求实际发出的 Authorization 头。
 *
 * axios v1 的 config.headers 是 AxiosHeaders 实例（同时支持属性访问与 get()），
 * 这里两种方式都兼容，便于拦截器判断"这次 401 是否属于当前会话"。
 */
export function requestAuthorizationHeader(config?: { headers?: unknown }): string | undefined {
  const headers = config?.headers as
    | { Authorization?: unknown; get?: (name: string) => unknown }
    | undefined
  if (!headers) return undefined

  const value = typeof headers.get === 'function' ? headers.get('Authorization') : headers.Authorization
  return typeof value === 'string' ? value : undefined
}

/** 是否 404（文章不存在 / 已被删除） */
export function isNotFoundError(err: unknown): boolean {
  return (err as { response?: { status?: number } })?.response?.status === 404
}

/**
 * 提取可展示的错误文案，优先级：
 * 1. OSS 直传错误（开发模式附带 OSS 返回的错误体，便于排查 403）
 * 2. 后端 `detail`（仅开发环境返回，且可能是非字符串，如参数校验错误数组）
 * 3. 后端 `message`
 * 4. Error.message
 * 5. fallback
 */
export function getErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof OssUploadError) {
    return import.meta.env.DEV && err.body
      ? `OSS 上传失败（${err.status}）：${err.body}`
      : `OSS 上传失败（${err.status}）`
  }

  const body = (err as { response?: { data?: ResultBody } })?.response?.data
  if (body) {
    if (typeof body.detail === 'string' && body.detail) return body.detail
    if (typeof body.message === 'string' && body.message) return body.message
  }

  if (err instanceof Error && err.message) return err.message

  return fallback
}
