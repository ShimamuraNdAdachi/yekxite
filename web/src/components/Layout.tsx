/**
 * components/Layout.tsx — 全局布局组件
 *
 * 作为所有路由的父组件，提供统一的页面框架：
 * - 顶部导航栏（Navbar）
 * - 居中内容区域（通过 <Outlet /> 渲染子路由组件）
 */

import { Outlet } from 'react-router-dom'
import Navbar from './Navbar'

export default function Layout() {
  return (
    <div className="min-h-screen bg-gray-50">
      {/* 顶部导航栏，所有页面共享 */}
      <Navbar />
      {/* 子路由内容区域，最大宽度限制并居中 */}
      <main className="max-w-5xl mx-auto px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
