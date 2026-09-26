/**
 * pages/MyArticlesPage.tsx — 我的文章管理页面（需登录）
 *
 * 展示当前用户创建的所有文章，支持：
 * - 查看、编辑、删除文章
 * - 跳转到创建新文章页面
 * - 删除前弹出确认对话框
 *
 * 数据加载流程：调用 my-articles 接口，后端截断内容后一次性返回。
 * 加载失败展示错误与重试，空态仅在请求成功时出现（frontend-issues.md F3/F8）。
 */

import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { articleApi } from '../api/article'
import { getErrorMessage } from '../utils/http'
import ConfirmDialog from '../components/ConfirmDialog'
import ErrorAlert from '../components/ErrorAlert'
import Spinner from '../components/Spinner'
import type { ArticlePrivate } from '../types'

/** 列表页内容截断长度：只取前 200 字符用于预览 */
const LIST_CONTENT_PREVIEW_LENGTH = 200

export default function MyArticlesPage() {
  const [articles, setArticles] = useState<ArticlePrivate[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)
  const [pendingDelete, setPendingDelete] = useState<ArticlePrivate | null>(null)
  const [deleting, setDeleting] = useState(false)
  const navigate = useNavigate()

  // 获取当前用户的所有文章（内容截断，避免全量传输导致加载慢）
  useEffect(() => {
    let cancelled = false

    articleApi
      .myList(LIST_CONTENT_PREVIEW_LENGTH)
      .then((res) => {
        if (cancelled) return
        if (res.success && res.data) {
          setArticles(res.data.items)
          setError('')
        } else {
          setError(res.message || 'Failed to load articles')
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(getErrorMessage(err, 'Failed to load articles'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [reloadToken])

  const retry = () => {
    setError('')
    setLoading(true)
    setReloadToken((token) => token + 1)
  }

  // 删除文章（确认对话框已在 render 中统一渲染）
  const handleDelete = async (article: ArticlePrivate) => {
    setDeleting(true)
    setError('')
    try {
      const res = await articleApi.delete(article.id)
      if (res.success) {
        // 从本地列表中移除，避免重新请求
        setArticles((prev) => prev.filter((a) => a.id !== article.id))
        setPendingDelete(null)
      } else {
        setError(res.message || 'Delete failed')
      }
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Delete failed'))
    } finally {
      setDeleting(false)
    }
  }

  if (loading) {
    return <Spinner label="正在加载文章列表…" />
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

      <ErrorAlert message={error} onRetry={retry} />

      {articles.length === 0 ? (
        /* 空状态：仅在请求成功时展示 */
        !error && (
          <div className="text-center py-16 text-gray-400">
            <p className="text-lg">No articles created yet</p>
            <Link to="/articles/new" className="text-purple-600 hover:text-purple-700 font-medium mt-2 inline-block">
              Create your first article
            </Link>
          </div>
        )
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
                  {!article.is_visible && <span className="text-amber-600">Private</span>}
                </div>
              </div>
              {/* 右侧：操作按钮 */}
              <div className="flex gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => navigate(`/articles/${article.id}/edit`)}
                  aria-label={`编辑文章 ${article.title}`}
                  className="text-sm border border-gray-300 text-gray-600 hover:bg-gray-50 px-3 py-1.5 rounded-lg transition-colors"
                >
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => setPendingDelete(article)}
                  aria-label={`删除文章 ${article.title}`}
                  className="text-sm border border-red-300 text-red-600 hover:bg-red-50 px-3 py-1.5 rounded-lg transition-colors"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        title="Delete article"
        description={
          pendingDelete ? `Are you sure you want to delete "${pendingDelete.title}"?` : undefined
        }
        confirmLabel="Delete"
        cancelLabel="Cancel"
        busy={deleting}
        onConfirm={() => {
          if (pendingDelete) void handleDelete(pendingDelete)
        }}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
