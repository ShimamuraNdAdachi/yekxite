/**
 * api/article.ts — 文章相关 API
 *
 * 提供文章的增删改查接口调用。
 */

import client from './client'
import type {
  ApiResponse,
  ArticleCreate,
  ArticlePrivate,
  ArticlePublic,
  ArticleUpdate,
  Page,
} from '../types'

export const articleApi = {
  /** 获取公开文章列表（分页，可选参数 contentMaxLength 限制内容截取长度） */
  list: (contentMaxLength?: number, page = 1, pageSize = 10) =>
    client
      .post<ApiResponse<Page<ArticlePublic>>>('/article/list', null, {
        params: { content_max_length: contentMaxLength, page, page_size: pageSize },
      })
      .then((r) => r.data),

  /** 创建新文章（后端返回 owner 视角的 ArticlePrivate） */
  create: (data: ArticleCreate) =>
    client.post<ApiResponse<ArticlePrivate>>('/article/create', data).then((r) => r.data),

  /** 删除指定文章 */
  delete: (articleId: string) =>
    client
      .post<ApiResponse>('/article/delete', null, { params: { article_id: articleId } })
      .then((r) => r.data),

  /** 修改文章（后端返回 owner 视角的 ArticlePrivate） */
  modify: (data: ArticleUpdate) =>
    client.post<ApiResponse<ArticlePrivate>>('/article/modify', data).then((r) => r.data),

  /** 获取当前用户的单篇文章详情 */
  show: (articleId: string) =>
    client
      .get<ApiResponse<ArticlePrivate>>('/article/show', { params: { article_id: articleId } })
      .then((r) => r.data),

  /** 获取公开文章详情（无需登录） */
  publicShow: (articleId: string) =>
    client
      .get<ApiResponse<ArticlePublic>>('/article/public-show', {
        params: { article_id: articleId },
      })
      .then((r) => r.data),

  /** 获取当前用户的文章列表（内容截断，分页，适合列表页） */
  myList: (contentMaxLength?: number, page = 1, pageSize = 10) =>
    client
      .get<ApiResponse<Page<ArticlePrivate>>>('/article/my-articles', {
        params: { content_max_length: contentMaxLength, page, page_size: pageSize },
      })
      .then((r) => r.data),

  /** 获取当前用户所有文章的 ID 列表 */
  allId: () =>
    client.get<ApiResponse<string[]>>('/article/all-id').then((r) => r.data),
}
