/**
 * components/NavigationBridge.tsx — 把 React Router 的 navigate 暴露给非 React 代码
 *
 * 只渲染 null；挂载时把 navigate 注入 utils/navigation.ts，
 * 供 axios 响应拦截器做 401 跳转（避免 window.location.href 整页重载）。
 */

import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { setNavigator } from '../utils/navigation'

export default function NavigationBridge() {
  const navigate = useNavigate()

  useEffect(() => {
    setNavigator((to, options) => navigate(to, options))
    return () => setNavigator(null)
  }, [navigate])

  return null
}
