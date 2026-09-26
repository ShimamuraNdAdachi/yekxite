/**
 * components/drive/Breadcrumbs.tsx — 云盘面包屑导航
 *
 * 全部为 <Link>，当前目录由路由决定，不再依赖组件内的镜像 state。
 */

import { Link } from 'react-router-dom'
import type { BreadcrumbItem } from '../../types'

interface BreadcrumbsProps {
  breadcrumbs?: BreadcrumbItem[]
}

export default function Breadcrumbs({ breadcrumbs = [] }: BreadcrumbsProps) {
  const atRoot = breadcrumbs.length === 0
  // 只有一级时上级即根目录
  const parent = breadcrumbs.length > 1 ? breadcrumbs[breadcrumbs.length - 2] : null

  return (
    <nav
      aria-label="面包屑导航"
      className="flex items-center gap-2 text-sm text-gray-500 mb-6 flex-wrap"
    >
      {!atRoot && (
        <Link
          to={parent ? `/drive/${parent.id}` : '/drive'}
          className="border border-gray-300 text-gray-600 hover:bg-gray-100 px-2 py-0.5 rounded text-xs font-medium transition-colors flex items-center gap-1"
          title="返回上级目录"
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-3.5 w-3.5"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={2}
            aria-hidden="true"
          >
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" />
          </svg>
          返回
        </Link>
      )}

      <Link
        to="/drive"
        className={
          atRoot ? 'text-gray-900 font-medium' : 'text-purple-600 hover:text-purple-700'
        }
      >
        首页
      </Link>

      {breadcrumbs.map((crumb, idx) => (
        <span key={crumb.id} className="flex items-center gap-2">
          <span aria-hidden="true">/</span>
          {idx === breadcrumbs.length - 1 ? (
            /* 最后一级为当前目录，不可点击 */
            <span className="text-gray-900 font-medium" aria-current="page">
              {crumb.name}
            </span>
          ) : (
            <Link to={`/drive/${crumb.id}`} className="text-purple-600 hover:text-purple-700">
              {crumb.name}
            </Link>
          )}
        </span>
      ))}
    </nav>
  )
}
