/**
 * pages/ArticleDetailPage.tsx — 文章详情页
 *
 * 展示单篇文章的完整内容。
 * 优先使用路由 state 中传递的文章数据（来自首页列表），
 * 若没有则通过 API 请求获取（需要登录）。
 */

import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { articleApi } from '../api/article'
import { useAuthStore } from '../store/authStore'
import type { ArticlePublic } from '../types'

export default function ArticleDetailPage() {
  const { id } = useParams<{ id: string }>()
  const location = useLocation()
  const navigate = useNavigate()
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

  // 优先从路由 state 获取文章（首页列表点击进入时携带）
  const [article, setArticle] = useState<ArticlePublic | null>(
    (location.state as { article?: ArticlePublic })?.article ?? null
  )
  // 如果已有 state 中的文章则不需要 loading
  const [loading, setLoading] = useState(!article)

  // 如果没有 state 中的文章数据，则通过 API 请求
  useEffect(() => {
    if (article) return                        // 已有数据，无需请求
    if (!id || !isAuthenticated) {
      setLoading(false)
      return
    }
    articleApi
      .show(id)
      .then((res) => {
        if (res.success && res.data) setArticle(res.data)
      })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [id, isAuthenticated, article])

  // 加载状态
  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <div className="animate-spin h-8 w-8 border-4 border-purple-500 border-t-transparent rounded-full" />
      </div>
    )
  }

  // 文章不存在
  if (!article) {
    return (
      <div className="text-center py-16">
        <p className="text-gray-400 text-lg">Article not found</p>
        <button
          onClick={() => navigate('/')}
          className="mt-4 text-purple-600 hover:text-purple-700 font-medium"
        >
          Back to Home
        </button>
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto">
      {/* 返回按钮 */}
      <button
        onClick={() => navigate(-1)}
        className="text-sm text-purple-600 hover:text-purple-700 mb-6 inline-block"
      >
        &larr; Back
      </button>

      {/* 文章内容区 */}
      <article className="bg-white border border-gray-200 rounded-xl p-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-4">{article.title}</h1>
        {/* 时间信息 */}
        <div className="flex items-center gap-4 text-sm text-gray-400 mb-8">
          <span>Created: {new Date(article.created_at).toLocaleString()}</span>
          {article.updated_at && (
            <span>Updated: {new Date(article.updated_at).toLocaleString()}</span>
          )}
        </div>
        {/* 文章正文，保留换行 */}
        <div className="prose max-w-none text-gray-700 whitespace-pre-wrap">
          {article.content || 'No content'}
        </div>
      </article>
    </div>
  )
}
