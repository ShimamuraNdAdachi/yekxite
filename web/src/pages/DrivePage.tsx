/**
 * pages/DrivePage.tsx — 云盘页面（需登录）
 *
 * 提供类似文件管理器的云盘界面，支持：
 * - 文件夹浏览、进入子文件夹、返回上级
 * - 面包屑导航
 * - 创建新文件夹
 * - 上传文件（计算 MD5 哈希后创建上传任务：命中已有内容走秒传持有证明，否则整体直传 OSS）
 * - 文件/文件夹列表展示
 *
 * 路由参数：
 * - /drive → 根目录
 * - /drive/:folderId → 进入指定文件夹
 */

import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { folderApi } from '../api/folder'
import { fileApi } from '../api/file'
import { useAuthStore } from '../store/authStore'
import { computeFileMd5, computeProofHash, formatSize, OssUploadError, uploadToOss } from '../utils/file'
import type { BreadcrumbItem, DirectoryContent, FolderShow, FileDataShow } from '../types'

export default function DrivePage() {
  const { folderId } = useParams<{ folderId?: string }>()
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

  // 目录数据状态
  const [data, setData] = useState<DirectoryContent | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  // 创建文件夹相关
  const [showCreateFolder, setShowCreateFolder] = useState(false)
  const [folderName, setFolderName] = useState('')
  const [creating, setCreating] = useState(false)
  // 上传相关
  const [uploading, setUploading] = useState(false)
  // 删除相关
  const [deleting, setDeleting] = useState<Set<string>>(new Set())
  // 当前文件夹 ID，空字符串表示根目录
  const [currentFolder, setCurrentFolder] = useState(folderId || '')

  // 获取当前目录内容
  const fetchItems = () => {
    if (!isAuthenticated) {
      setLoading(false)
      return
    }
    const id = currentFolder || 'home'  // 根目录传 'home'
    setLoading(true)
    folderApi
      .getFolderItems(id)
      .then((res) => {
        if (res.success && res.data) setData(res.data)
      })
      .catch((err) => setError(err?.response?.data?.detail || 'Failed to load'))
      .finally(() => setLoading(false))
  }

  // 同步路由参数到 currentFolder
  useEffect(() => {
    setCurrentFolder(folderId || '')
  }, [folderId])

  // 切换文件夹或登录状态变化时刷新
  useEffect(() => {
    fetchItems()
  }, [currentFolder, isAuthenticated])

  // 创建文件夹
  const handleCreateFolder = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!folderName.trim()) return
    setCreating(true)
    try {
      const res = await folderApi.createFolder({
        folder_name: folderName.trim(),
        parent_id: currentFolder || undefined,
      })
      if (res.success) {
        setFolderName('')
        setShowCreateFolder(false)
        fetchItems()  // 刷新目录内容
      } else {
        setError(res.message || 'Create failed')
      }
    } catch (err: unknown) {
      setError(
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          'Create failed'
      )
    } finally {
      setCreating(false)
    }
  }

  // 上传文件：计算文件 MD5 → 创建任务（获取直传签名/秒传） → 直传 OSS → 刷新
  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    setUploading(true)
    setError('')
    try {
      // 1. 计算文件级 MD5（后端用于秒传去重与存储）
      const fileHash = await computeFileMd5(file)

      // 2. 注册上传任务，获取 OSS 直传签名；若内容已存在则返回持有证明挑战
      const taskRes = await fileApi.createUploadTask({
        file_hash: fileHash,
        file_size: file.size,
        file_name: file.name,
        parent_folder_id: currentFolder || undefined,
      })

      // 秒传命中：读取本地文件同一区间算持有证明，证明拥有内容后才能复用已存在的 OSS 对象
      const challenge = taskRes.data?.challenge
      if (challenge) {
        const proofHash = await computeProofHash(
          challenge.challenge_token,
          file,
          challenge.offset,
          challenge.length,
        )
        await fileApi.createUploadProof({
          challenge_token: challenge.challenge_token,
          proof_hash: proofHash,
        })
        fetchItems()
        return
      }

      const signature = taskRes.data?.signature
      if (!signature) {
        throw new Error(taskRes.message || 'Upload failed')
      }

      // 3. 凭签名直传 OSS（文件字节不经过后端），完成后由 OSS 回调落地
      await uploadToOss(signature, file)

      fetchItems()
    } catch (err: unknown) {
      setError(formatUploadError(err))
    } finally {
      setUploading(false)
      e.target.value = ''  // 清空 input，允许重复上传同一文件
    }
  }

  // 下载文件：获取预签名 URL 后新窗口打开
  const handleDownload = async (fileId: string) => {
    try {
      const res = await fileApi.getDownloadUrl(fileId)
      if (res.success && res.data?.url) {
        window.open(res.data.url, '_blank', 'noopener,noreferrer')
      } else {
        setError(res.message || '下载失败')
      }
    } catch (err: unknown) {
      setError(
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          '下载失败'
      )
    }
  }

  // 删除文件
  const handleDeleteFile = async (fileId: string, fileName: string) => {
    if (!confirm(`确定要删除文件 "${fileName}" 吗？`)) return
    setDeleting((prev) => new Set(prev).add(fileId))
    try {
      const res = await fileApi.deleteFile(fileId)
      if (res.success) {
        fetchItems()
      } else {
        setError(res.message || '删除失败')
      }
    } catch (err: unknown) {
      setError(
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          '删除失败'
      )
    } finally {
      setDeleting((prev) => {
        const next = new Set(prev)
        next.delete(fileId)
        return next
      })
    }
  }

  // 删除文件夹
  const handleDeleteFolder = async (folderId: string, folderName: string) => {
    if (!confirm(`确定要删除文件夹 "${folderName}" 吗？`)) return
    setDeleting((prev) => new Set(prev).add(folderId))
    try {
      const res = await folderApi.deleteFolder(folderId)
      if (res.success) {
        fetchItems()
      } else {
        setError(res.message || '删除失败')
      }
    } catch (err: unknown) {
      setError(
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          '删除失败'
      )
    } finally {
      setDeleting((prev) => {
        const next = new Set(prev)
        next.delete(folderId)
        return next
      })
    }
  }

  // 未登录提示
  if (!isAuthenticated) {
    return (
      <div className="text-center py-16">
        <p className="text-gray-400 text-lg">请登录后访问云盘</p>
        <Link to="/login" className="text-purple-600 hover:text-purple-700 font-medium mt-2 inline-block">
          前往登录
        </Link>
      </div>
    )
  }

  return (
    <div>
      <h1 className="text-3xl font-bold text-gray-900 mb-6">云盘</h1>

      {/* 面包屑导航 + 返回上级按钮 */}
      {data && (
        <div className="flex items-center gap-2 text-sm text-gray-500 mb-6 flex-wrap">
          {/* 返回上级目录按钮 */}
          {data.breadcrumbs && data.breadcrumbs.length > 0 && (
            <Link
              to={
                data.breadcrumbs.length === 1
                  ? '/drive'                                              // 只有一级则回到根目录
                  : `/drive/${data.breadcrumbs[data.breadcrumbs.length - 2].id}`  // 回到上一级
              }
              className="border border-gray-300 text-gray-600 hover:bg-gray-100 px-2 py-0.5 rounded text-xs font-medium transition-colors flex items-center gap-1"
              title="返回上级目录"
            >
              <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" />
              </svg>
              返回
            </Link>
          )}
          {/* 根目录链接 */}
          <Link
            to="/drive"
            className={
              !data.breadcrumbs || data.breadcrumbs.length === 0
                ? 'text-gray-900 font-medium'        // 在根目录时高亮
                : 'text-purple-600 hover:text-purple-700'
            }
            onClick={() => setCurrentFolder('')}
          >
            首页
          </Link>
          {/* 面包屑路径 */}
          {data.breadcrumbs && data.breadcrumbs.map((crumb: BreadcrumbItem, idx: number) => (
            <span key={crumb.id} className="flex items-center gap-2">
              <span>/</span>
              {idx === data.breadcrumbs!.length - 1 ? (
                /* 最后一级为当前目录，不可点击 */
                <span className="text-gray-900 font-medium">{crumb.name}</span>
              ) : (
                <Link
                  to={`/drive/${crumb.id}`}
                  className="text-purple-600 hover:text-purple-700"
                >
                  {crumb.name}
                </Link>
              )}
            </span>
          ))}
        </div>
      )}

      {/* 操作按钮区 */}
      <div className="flex gap-3 mb-6">
        <button
          onClick={() => setShowCreateFolder(!showCreateFolder)}
          className="border border-purple-300 text-purple-700 font-medium px-4 py-2 rounded-lg hover:bg-purple-50 transition-colors text-sm"
        >
          + 新建文件夹
        </button>
        {/* 使用 label 包裹隐藏的 file input 实现自定义上传按钮 */}
        <label className="bg-purple-600 hover:bg-purple-700 text-white font-medium px-4 py-2 rounded-lg transition-colors text-sm cursor-pointer">
          {uploading ? '上传中...' : '上传文件'}
          <input
            type="file"
            onChange={handleUpload}
            className="hidden"
            disabled={uploading}
          />
        </label>
      </div>

      {/* 错误提示 */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm mb-4">
          {error}
        </div>
      )}

      {/* 创建文件夹表单 */}
      {showCreateFolder && (
        <form onSubmit={handleCreateFolder} className="bg-white border border-gray-200 rounded-xl p-4 mb-6 flex gap-3">
          <input
            type="text"
            value={folderName}
            onChange={(e) => setFolderName(e.target.value)}
            className="flex-1 border border-gray-300 rounded-lg px-4 py-2 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none"
            placeholder="文件夹名称"
            required
          />
          <button
            type="submit"
            disabled={creating}
            className="bg-purple-600 hover:bg-purple-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
          >
            {creating ? '创建中...' : '创建'}
          </button>
        </form>
      )}

      {/* 目录内容区域 */}
      {loading ? (
        <div className="flex justify-center py-16">
          <div className="animate-spin h-8 w-8 border-4 border-purple-500 border-t-transparent rounded-full" />
        </div>
      ) : (
        <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
          {/* 文件夹列表 */}
          {data?.folder_list && data.folder_list.length > 0 && (
            <div>
              <div className="px-6 py-3 bg-gray-50 text-xs font-semibold text-gray-500 uppercase">
                文件夹
              </div>
              {data.folder_list.map((folder: FolderShow) => (
                <div
                  key={folder.id}
                  className="flex items-center gap-3 px-6 py-3 border-t border-gray-100 hover:bg-purple-50 transition-colors group"
                >
                  <Link
                    to={`/drive/${folder.id}`}
                    className="flex items-center gap-3 flex-1 min-w-0"
                  >
                    <span className="text-lg">📁</span>
                    <span className="text-sm text-gray-800 font-medium truncate">{folder.name}</span>
                  </Link>
                  <button
                    onClick={(e) => {
                      e.preventDefault()
                      handleDeleteFolder(folder.id, folder.name)
                    }}
                    disabled={deleting.has(folder.id)}
                    className="border border-red-300 text-red-600 hover:bg-red-50 px-3 py-1 rounded-lg transition-colors text-xs font-medium disabled:opacity-50 shrink-0"
                  >
                    {deleting.has(folder.id) ? '删除中...' : '删除'}
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* 文件列表 */}
          {data?.file_list && data.file_list.length > 0 && (
            <div>
              <div className="px-6 py-3 bg-gray-50 text-xs font-semibold text-gray-500 uppercase">
                文件
              </div>
              {data.file_list.map((file: FileDataShow) => (
                <div
                  key={file.id}
                  className="flex items-center gap-3 px-6 py-3 border-t border-gray-100 hover:bg-gray-50 transition-colors group"
                >
                  <span className="text-lg">📄</span>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-gray-800 font-medium truncate">{file.file_name}</p>
                    <p className="text-xs text-gray-400">
                      {formatSize(file.file_size)} &middot;{' '}
                      {new Date(file.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <button
                    onClick={() => handleDownload(file.id)}
                    className="border border-gray-300 text-gray-600 hover:bg-gray-100 px-3 py-1 rounded-lg transition-colors text-xs font-medium shrink-0"
                  >
                    下载
                  </button>
                  <button
                    onClick={() => handleDeleteFile(file.id, file.file_name)}
                    disabled={deleting.has(file.id)}
                    className="border border-red-300 text-red-600 hover:bg-red-50 px-3 py-1 rounded-lg transition-colors text-xs font-medium disabled:opacity-50 shrink-0"
                  >
                    {deleting.has(file.id) ? '删除中...' : '删除'}
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* 空目录提示 */}
          {(!data?.folder_list || data.folder_list.length === 0) &&
            (!data?.file_list || data.file_list.length === 0) && (
              <div className="text-center py-12 text-gray-400 text-sm">
                此文件夹为空
              </div>
            )}
        </div>
      )}
    </div>
  )
}

/**
 * 上传错误展示：
 * - 开发模式下展示 OSS 返回的详细错误体（如 403 的 XML），便于排查签名/字段/权限问题
 * - 生产模式仅展示状态码，避免向用户泄露内部细节
 */
function formatUploadError(err: unknown): string {
  if (err instanceof OssUploadError) {
    return import.meta.env.DEV
      ? `OSS 上传失败（${err.status}）：${err.body || '无详细信息'}`
      : `OSS 上传失败（${err.status}）`
  }
  return (
    (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
    (err as Error).message ||
    'Upload failed'
  )
}

