/**
 * api/client.ts — Axios 实例及拦截器配置
 *
 * 创建一个预配置的 Axios 实例，统一处理：
 * 1. 请求拦截：自动从 Zustand store 获取 Token 并附加到 Authorization 头
 * 2. 响应拦截：遇到 401 状态码时自动登出并跳转登录页
 *
 * 401 分支的两个要点（frontend-issues.md F10）：
 * - 排除认证接口自身：登录/注册失败的 401 不应触发登出与跳转
 * - 用 React Router 跳转（utils/navigation.ts）而非 window.location.href，避免整页重载
 *   丢掉进行中的表单与上传
 *
 * 所有 API 模块通过该实例发送请求，无需各自处理 Token 和鉴权逻辑。
 */

import axios from 'axios'
import { useAuthStore } from '../store/authStore'
import { navigateTo } from '../utils/navigation'
import { requestAuthorizationHeader, shouldForceLogout } from '../utils/http'

/** 登录页路径：命中时不再重复跳转 */
const LOGIN_PATH = '/login'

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

// 响应拦截器：401（非认证接口）时自动登出并回到登录页
client.interceptors.response.use(
  (response) => response,
  (error) => {
    const status: number | undefined = error?.response?.status
    const url: string | undefined = error?.config?.url
    const token = useAuthStore.getState().token

    // 只处理"当前会话"的 401：换账号登录后，旧 token 的迟到响应不应把新会话踢下线
    const isCurrentSession = requestAuthorizationHeader(error?.config) === `Bearer ${token}`

    if (isCurrentSession && shouldForceLogout(status, url)) {
      useAuthStore.getState().logout()
      if (window.location.pathname !== LOGIN_PATH) {
        navigateTo(LOGIN_PATH, { replace: true })
      }
    }

    return Promise.reject(error)
  },
)

export default client
