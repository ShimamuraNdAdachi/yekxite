/**
 * main.tsx — 应用入口文件
 *
 * 负责：
 * 1. 导入全局样式（Tailwind CSS）
 * 2. 若本地已有 Token，则在挂载前拉取一次当前用户信息（供 Navbar / RequireRole 使用）
 * 3. 将 React 根组件挂载到 index.html 中的 #root 容器
 * 4. 使用 StrictMode 在开发阶段进行额外检查（如副作用检测、过时 API 警告等）
 */

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { ensureCurrentUser } from './hooks/useCurrentUser'

// 应用启动即恢复会话：拿到用户信息后 Admin 入口与路由守卫才能正常工作
void ensureCurrentUser()

// 获取 index.html 中的根容器并渲染 App 组件
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
