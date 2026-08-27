/**
 * pages/MyArticlesPage.tsx — 我的文章管理页面（需登录）
 *
 * 展示当前用户创建的所有文章，支持：
 * - 查看、编辑、删除文章
 * - 跳转到创建新文章页面
 * - 删除前弹出确认对话框
 *
 * 数据加载流程：调用 my-articles 接口，后端截断内容后一次性返回。
 */

import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { articleApi } from '../api/article'
import type { ArticlePublic } from '../types'

export default function MyArticlesPage() {
  const [articles, setArticles] = useState<ArticlePublic[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  /** 列表页内容截断长度：只取前 200 字符用于预览 */
  const LIST_CONTENT_PREVIEW_LENGTH = 200

  // 获取当前用户的所有文章（内容截断，避免全量传输导致加载慢）
  const fetchArticles = () => {
    setLoading(true)
    articleApi
      .myList(LIST_CONTENT_PREVIEW_LENGTH)
      .then((res) => {
        if (res.success && res.data) {
          setArticles(res.data.items)
        }
      })
      .catch(console.error)
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchArticles()
  }, [])

  // 删除文章：需要用户确认
  const handleDelete = async (articleId: string) => {
    if (!confirm('Are you sure you want to delete this article?')) return
    try {
      const res = await articleApi.delete(articleId)
      if (res.success) {
        // 从本地列表中移除，避免重新请求
        setArticles((prev) => prev.filter((a) => a.id !== articleId))
      } else {
        setError(res.message || 'Delete failed')
      }
    } catch {
      setError('Delete failed')
    }
  }

  // 加载状态
  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <div className="animate-spin h-8 w-8 border-4 border-purple-500 border-t-transparent rounded-full" />
      </div>
    )
  }

  return (
    <div>
      {/* 顶部操作栏：标题 + 新建按钮 */}
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-3xl font-bold text-gray-900">My Articles</h1>
        <Link
          to="/articles/new"
          className="bg-purple-600 hover:bg-purple-700 text-white font-medium px-5 py-2.5 rounded-lg transition-colors text-sm"
        >
          + New Article
        </Link>
      </div>

      {/* 错误提示 */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm mb-4">
          {error}
        </div>
      )}

      {articles.length === 0 ? (
        /* 空状态 */
        <div className="text-center py-16 text-gray-400">
          <p className="text-lg">No articles created yet</p>
          <Link to="/articles/new" className="text-purple-600 hover:text-purple-700 font-medium mt-2 inline-block">
            Create your first article
          </Link>
        </div>
      ) : (
        /* 文章列表 */
        <div className="grid gap-4">
          {articles.map((article) => (
            <div
              key={article.id}
              className="bg-white border border-gray-200 rounded-xl p-6 flex items-start justify-between gap-4 hover:shadow-sm transition-all"
            >
              {/* 左侧：文章信息 */}
              <div className="flex-1 min-w-0">
                <Link
                  to={`/articles/${article.id}`}
                  state={{ article }}
                  className="text-lg font-semibold text-gray-900 hover:text-purple-600 transition-colors"
                >
                  {article.title}
                </Link>
                {article.content && (
                  <p className="text-sm text-gray-500 mt-1 line-clamp-2">{article.content}</p>
                )}
                <div className="mt-2 flex gap-4 text-xs text-gray-400">
                  <span>{new Date(article.created_at).toLocaleDateString()}</span>
                  {article.updated_at && (
                    <span>Updated: {new Date(article.updated_at).toLocaleDateString()}</span>
                  )}
                </div>
              </div>
              {/* 右侧：操作按钮 */}
              <div className="flex gap-2 shrink-0">
                <button
                  onClick={() => navigate(`/articles/${article.id}/edit`)}
                  className="text-sm border border-gray-300 text-gray-600 hover:bg-gray-50 px-3 py-1.5 rounded-lg transition-colors"
                >
                  Edit
                </button>
                <button
                  onClick={() => handleDelete(article.id)}
                  className="text-sm border border-red-300 text-red-600 hover:bg-red-50 px-3 py-1.5 rounded-lg transition-colors"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
