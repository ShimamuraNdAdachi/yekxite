/**
 * pages/HomePage.tsx — 首页（文章列表）
 *
 * 公开页面，展示所有已发布文章的列表。
 * - 加载时显示旋转动画
 * - 文章内容截取前 200 字符用于预览
 * - 点击文章卡片跳转到文章详情页
 */

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { articleApi } from '../api/article'
import type { ArticlePublic } from '../types'

export default function HomePage() {
  const [articles, setArticles] = useState<ArticlePublic[]>([])
  const [loading, setLoading] = useState(true)

  // 组件挂载时获取文章列表（内容截取 200 字符）
  useEffect(() => {
    articleApi
      .list(200)
      .then((res) => {
        if (res.success && res.data) setArticles(res.data.items)
      })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [])

  // 加载状态：显示旋转加载动画
  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <div className="animate-spin h-8 w-8 border-4 border-purple-500 border-t-transparent rounded-full" />
      </div>
    )
  }

  return (
    <div>
      <h1 className="text-3xl font-bold text-gray-900 mb-8">Articles</h1>

      {articles.length === 0 ? (
        /* 空状态 */
        <div className="text-center py-16 text-gray-400">
          <p className="text-lg">No articles yet</p>
        </div>
      ) : (
        /* 文章卡片网格 */
        <div className="grid gap-4">
          {articles.map((article) => (
            <Link
              key={article.id}
              to={`/articles/${article.id}`}
              state={{ article }}  // 通过路由 state 传递文章数据，避免详情页重复请求
              className="block bg-white border border-gray-200 rounded-xl p-6 hover:shadow-md hover:border-purple-200 transition-all"
            >
              <h2 className="text-lg font-semibold text-gray-900 mb-2">{article.title}</h2>
              {article.content && (
                <p className="text-sm text-gray-500 line-clamp-3">{article.content}</p>
              )}
              <div className="mt-3 flex items-center gap-4 text-xs text-gray-400">
                <span>{new Date(article.created_at).toLocaleDateString()}</span>
                {article.updated_at && (
                  <span>Updated: {new Date(article.updated_at).toLocaleDateString()}</span>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
