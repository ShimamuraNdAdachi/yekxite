/**
 * pages/NotFoundPage.tsx — 404 页面
 *
 * 当用户访问不存在的路由时展示，提供返回首页的链接。
 */

import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <div className="text-center py-20">
      <h1 className="text-7xl font-bold text-purple-200 mb-4">404</h1>
      <p className="text-xl text-gray-500 mb-8">Page not found</p>
      <Link
        to="/"
        className="bg-purple-600 hover:bg-purple-700 text-white font-medium px-6 py-2.5 rounded-lg transition-colors inline-block"
      >
        Back to Home
      </Link>
    </div>
  )
}
