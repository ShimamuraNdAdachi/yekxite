import { describe, expect, it } from 'vitest'
import {
  getErrorMessage,
  isAuthEndpoint,
  isNotFoundError,
  requestAuthorizationHeader,
  shouldForceLogout,
} from './http'
import { OssUploadError } from './file'

describe('getErrorMessage', () => {
  it('优先使用后端 detail 字符串', () => {
    const err = { response: { data: { detail: '标题已存在', message: '参数校验失败' } } }
    expect(getErrorMessage(err, 'fallback')).toBe('标题已存在')
  })

  it('detail 非字符串时回退到 message', () => {
    const err = { response: { data: { detail: [{ loc: 'title' }], message: '参数校验失败' } } }
    expect(getErrorMessage(err, 'fallback')).toBe('参数校验失败')
  })

  it('无响应体时使用 Error.message', () => {
    expect(getErrorMessage(new Error('network down'), 'fallback')).toBe('network down')
  })

  it('OSS 直传错误展示状态码', () => {
    const err = new OssUploadError(403, '<Error>AccessDenied</Error>')
    expect(getErrorMessage(err, 'fallback')).toContain('403')
  })

  it('未知错误使用 fallback', () => {
    expect(getErrorMessage(undefined, '删除失败')).toBe('删除失败')
    expect(getErrorMessage({}, '删除失败')).toBe('删除失败')
  })
})

describe('isAuthEndpoint / shouldForceLogout', () => {
  it('识别认证接口', () => {
    expect(isAuthEndpoint('/auth/sign-in')).toBe(true)
    expect(isAuthEndpoint('/auth/sign-up')).toBe(true)
    expect(isAuthEndpoint('/article/list')).toBe(false)
    expect(isAuthEndpoint(undefined)).toBe(false)
  })

  it('仅非认证接口的 401 触发登出', () => {
    expect(shouldForceLogout(401, '/drive/folder/home/items')).toBe(true)
    expect(shouldForceLogout(401, '/auth/sign-in')).toBe(false)
    expect(shouldForceLogout(403, '/drive/folder/home/items')).toBe(false)
    expect(shouldForceLogout(undefined, '/drive')).toBe(false)
  })
})

describe('isNotFoundError', () => {
  it('只识别 404', () => {
    expect(isNotFoundError({ response: { status: 404 } })).toBe(true)
    expect(isNotFoundError({ response: { status: 500 } })).toBe(false)
    expect(isNotFoundError(new Error('x'))).toBe(false)
  })
})

describe('requestAuthorizationHeader', () => {
  it('兼容 AxiosHeaders 的 get() 与普通对象', () => {
    expect(requestAuthorizationHeader({ headers: { get: () => 'Bearer t1' } })).toBe('Bearer t1')
    expect(requestAuthorizationHeader({ headers: { Authorization: 'Bearer t2' } })).toBe('Bearer t2')
  })

  it('缺失或非字符串时返回 undefined', () => {
    expect(requestAuthorizationHeader(undefined)).toBeUndefined()
    expect(requestAuthorizationHeader({})).toBeUndefined()
    expect(requestAuthorizationHeader({ headers: { Authorization: ['a', 'b'] } })).toBeUndefined()
  })
})
