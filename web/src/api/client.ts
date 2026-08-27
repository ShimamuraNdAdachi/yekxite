/**
 * api/client.ts — Axios 实例及拦截器配置
 *
 * 创建一个预配置的 Axios 实例，统一处理：
 * 1. 请求拦截：自动从 Zustand store 获取 Token 并附加到 Authorization 头
 * 2. 响应拦截：遇到 401 状态码时自动登出并跳转到登录页
 *
 * 所有 API 模块通过该实例发送请求，无需各自处理 Token 和鉴权逻辑。
 */

import axios from 'axios'
import { useAuthStore } from '../store/authStore'

// 创建 Axios 实例，指向后端 API v1 前缀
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

// 响应拦截器：401 时自动登出并重定向
client.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      useAuthStore.getState().logout()
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default client
