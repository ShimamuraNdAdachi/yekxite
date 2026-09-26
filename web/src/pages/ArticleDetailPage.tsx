/**
 * pages/ArticleDetailPage.tsx — 文章详情页
 *
 * 展示单篇文章的完整内容：
 * - 优先使用路由 state 中传递的文章数据（来自列表页，避免重复请求）
 * - 登录用户先尝试"我的文章"接口，失败（非本人文章）再回退到公开详情接口
 * - 未登录读者直接走公开详情接口，分享出去的链接可用（frontend-issues.md F5）
 * - 只有服务端明确返回"不存在"才显示未找到，网络/服务端错误展示错误与重试（F3）
 */

import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { articleApi } from '../api/article'
import { useAuthStore } from '../store/authStore'
import { getErrorMessage, isNotFoundError } from '../utils/http'
import ErrorAlert from '../components/ErrorAlert'
import Spinner from '../components/Spinner'
import type { ArticlePublic } from '../types'

export default function ArticleDetailPage() {
  const { id } = useParams<{ id: string }>()
  const location = useLocation()
  const navigate = useNavigate()
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

  // 优先从路由 state 获取文章（首页列表点击进入时携带）
  const [article, setArticle] = useState<ArticlePublic | null>(
    (location.state as { article?: ArticlePublic })?.article ?? null,
  )
  // 没有路由 state 且存在 id 时才需要请求
  const [loading, setLoading] = useState(!article && !!id)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    if (article || !id) return // 已有数据（路由 state）或缺少 id
    let cancelled = false

    const load = async () => {
      try {
        if (isAuthenticated) {
          try {
            const own = await articleApi.show(id)
            if (cancelled) return
            if (own.success && own.data) {
              setArticle(own.data)
              return
            }
          } catch {
            // 不是本人的文章：继续尝试公开详情（读者可能只是打开了分享链接）
          }
        }

        const res = await articleApi.publicShow(id)
        if (cancelled) return
        if (res.success && res.data) {
          setArticle(res.data)
        } else if (res.success) {
          setNotFound(true) // 请求成功但没有数据 = 文章不存在或未公开
        } else {
          setError(res.message || 'Failed to load article')
        }
      } catch (err: unknown) {
        if (cancelled) return
        if (isNotFoundError(err)) setNotFound(true)
        else setError(getErrorMessage(err, 'Failed to load article'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    void load()

    return () => {
      cancelled = true
    }
  }, [article, id, isAuthenticated, reloadToken])

  const retry = () => {
    setError('')
    setNotFound(false)
    setLoading(true)
    setReloadToken((token) => token + 1)
  }

  // 加载状态
  if (loading) {
    return <Spinner label="正在加载文章…" />
  }

  // 请求失败：错误态可重试
  if (error) {
    return (
      <div className="max-w-3xl mx-auto mt-8">
        <ErrorAlert message={error} onRetry={retry} />
        <button
          type="button"
          onClick={() => navigate('/')}
          className="text-purple-600 hover:text-purple-700 font-medium"
        >
          Back to Home
        </button>
      </div>
    )
  }

  // 文章不存在
  if (notFound || !article) {
    return (
      <div className="text-center py-16">
        <p className="text-gray-400 text-lg">Article not found</p>
        <button
          type="button"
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
        type="button"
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
        {/* 文章正文，保留换行（未安装 typography 插件，故不使用 no-op 的 prose 类） */}
        <div className="max-w-none text-gray-700 leading-relaxed whitespace-pre-wrap">
          {article.content || 'No content'}
        </div>
      </article>
    </div>
  )
}
