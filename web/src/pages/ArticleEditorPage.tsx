/**
 * pages/ArticleEditorPage.tsx — 文章创建/编辑页面
 *
 * 根据路由参数 :id 判断是创建还是编辑模式：
 * - /articles/new → 创建新文章
 * - /articles/:id/edit → 编辑已有文章（先从服务端加载数据）
 *
 * 编辑模式下原文加载失败时**不渲染表单**，只展示错误与重试：
 * 否则用户看到空白表单会以为文章是空的，一旦保存就会覆盖原文
 * （frontend-issues.md F3）。
 *
 * 表单字段：标题（必填）、内容、可见性开关。
 */

import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { articleApi } from '../api/article'
import { getErrorMessage } from '../utils/http'
import ErrorAlert from '../components/ErrorAlert'
import Spinner from '../components/Spinner'
import type { ArticleCreate, ArticleUpdate } from '../types'

export default function ArticleEditorPage() {
  const { id } = useParams<{ id?: string }>()
  const isEdit = !!id // 有 id 参数即编辑模式
  const navigate = useNavigate()

  // 表单状态
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [isVisible, setIsVisible] = useState(true)
  const [loading, setLoading] = useState(false) // 提交中
  const [error, setError] = useState('')
  const [fetching, setFetching] = useState(isEdit) // 编辑模式下正在加载原文
  const [loadError, setLoadError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)

  // 编辑模式下加载现有文章数据
  useEffect(() => {
    if (!id) return
    let cancelled = false

    articleApi
      .show(id)
      .then((res) => {
        if (cancelled) return
        if (res.success && res.data) {
          setTitle(res.data.title)
          setContent(res.data.content || '')
          setIsVisible(res.data.is_visible)
          setLoadError('')
        } else {
          setLoadError(res.message || '加载文章失败')
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setLoadError(getErrorMessage(err, '加载文章失败'))
      })
      .finally(() => {
        if (!cancelled) setFetching(false)
      })

    return () => {
      cancelled = true
    }
  }, [id, reloadToken])

  const retryLoad = () => {
    setLoadError('')
    setFetching(true)
    setReloadToken((token) => token + 1)
  }

  // 提交表单：创建或更新文章
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      if (isEdit && id) {
        // 编辑模式：调用修改接口
        const data: ArticleUpdate = { id, title, content: content || undefined, is_visible: isVisible }
        const res = await articleApi.modify(data)
        if (res.success) navigate('/my-articles')
        else setError(res.message || 'Update failed')
      } else {
        // 创建模式：调用创建接口
        const data: ArticleCreate = { title, content: content || undefined, is_visible: isVisible }
        const res = await articleApi.create(data)
        if (res.success) navigate('/my-articles')
        else setError(res.message || 'Create failed')
      }
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Operation failed'))
    } finally {
      setLoading(false)
    }
  }

  // 编辑模式下原文加载失败：不渲染表单，避免"空白表单 + 保存覆盖原文"
  if (isEdit && loadError) {
    return (
      <div className="max-w-3xl mx-auto mt-8">
        <ErrorAlert message={`${loadError}（为避免覆盖原文，已暂时禁用编辑）`} onRetry={retryLoad} />
        <button
          type="button"
          onClick={() => navigate('/my-articles')}
          className="text-purple-600 hover:text-purple-700 font-medium"
        >
          Back to My Articles
        </button>
      </div>
    )
  }

  // 编辑模式下加载中
  if (fetching) {
    return <Spinner label="正在加载文章…" />
  }

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-3xl font-bold text-gray-900 mb-8">
        {isEdit ? 'Edit Article' : 'New Article'}
      </h1>

      <form onSubmit={handleSubmit} className="bg-white border border-gray-200 rounded-xl p-8 space-y-5">
        {/* 错误提示 */}
        <ErrorAlert message={error} />

        {/* 标题（必填） */}
        <div>
          <label htmlFor="article-title" className="block text-sm font-medium text-gray-700 mb-1">
            Title <span className="text-red-500">*</span>
          </label>
          <input
            id="article-title"
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition"
            placeholder="Article title (1-100 chars)"
            maxLength={100}
            required
          />
        </div>

        {/* 正文内容 */}
        <div>
          <label htmlFor="article-content" className="block text-sm font-medium text-gray-700 mb-1">
            Content
          </label>
          <textarea
            id="article-content"
            value={content}
            onChange={(e) => setContent(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none transition min-h-[300px] resize-y"
            placeholder="Write your article content..."
          />
        </div>

        {/* 可见性开关 */}
        <div className="flex items-center gap-3">
          <input
            type="checkbox"
            id="visible"
            checked={isVisible}
            onChange={(e) => setIsVisible(e.target.checked)}
            className="w-4 h-4 text-purple-600 rounded focus:ring-purple-500"
          />
          <label htmlFor="visible" className="text-sm text-gray-700">
            Visible to everyone
          </label>
        </div>

        {/* 操作按钮 */}
        <div className="flex gap-3 pt-4">
          <button
            type="submit"
            disabled={loading}
            className="bg-purple-600 hover:bg-purple-700 text-white font-medium px-6 py-2.5 rounded-lg transition-colors disabled:opacity-50"
          >
            {loading ? 'Saving...' : isEdit ? 'Update' : 'Create'}
          </button>
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="border border-gray-300 text-gray-700 font-medium px-6 py-2.5 rounded-lg hover:bg-gray-50 transition-colors"
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  )
}
