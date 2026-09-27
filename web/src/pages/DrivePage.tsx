/**
 * pages/DrivePage.tsx — 云盘页面（需登录）
 *
 * 提供类似文件管理器的云盘界面，支持：
 * - 文件夹浏览、进入子文件夹、返回上级
 * - 面包屑导航
 * - 创建新文件夹
 * - 上传文件（预校验 → 计算 MD5 → 创建上传任务：命中已有内容走秒传持有证明，否则整体直传 OSS）
 * - 文件/文件夹列表展示、下载、删除
 *
 * 路由参数：
 * - /drive → 根目录
 * - /drive/:folderId → 进入指定文件夹
 *
 * 数据加载、上传流程与列表行分别收敛到 useDirectory / useFileUpload 与
 * components/drive/*，本组件只负责组合与交互（frontend-issues.md F6）；
 * 内层内容组件按目录 key 重建，避免旧目录的交互状态残留（F2）。
 */

import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { folderApi } from '../api/folder'
import { fileApi, loadUploadConfig } from '../api/file'
import { useAuthStore } from '../store/authStore'
import { useDirectory } from '../hooks/useDirectory'
import { useFileUpload } from '../hooks/useFileUpload'
import { downloadAndDecrypt } from '../utils/file'
import { getErrorMessage } from '../utils/http'
import Breadcrumbs from '../components/drive/Breadcrumbs'
import CreateFolderForm from '../components/drive/CreateFolderForm'
import FileRow from '../components/drive/FileRow'
import FolderRow from '../components/drive/FolderRow'
import ConfirmDialog from '../components/ConfirmDialog'
import ErrorAlert from '../components/ErrorAlert'
import Spinner from '../components/Spinner'
import { ROOT_FOLDER_ID } from '../constants'
import type { DriveDeleteTarget, FileDataShow } from '../types'

/** 删除中集合的 key：文件与文件夹的加密 ID 来自同一 hashids 空间，必须加前缀区分 */
const deleteKey = (target: DriveDeleteTarget) => `${target.kind}:${target.id}`

export default function DrivePage() {
  const { folderId } = useParams<{ folderId?: string }>()
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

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

  // key 让页面在切换目录时整体重建：上一个目录的失败提示、删除中状态与确认框不会带到新目录
  // （frontend-issues.md F2：成功导航后不应残留旧操作的错误横幅）
  return <DriveDirectory key={folderId ?? ROOT_FOLDER_ID} folderId={folderId} />
}

function DriveDirectory({ folderId }: { folderId?: string }) {
  // URL 即当前目录：根目录用后端约定的哨兵 'home'
  const folderKey = folderId || ROOT_FOLDER_ID
  const { data, loading, error: loadError, reload } = useDirectory(folderKey, true)

  // 交互类操作的错误（新建/删除/下载），与目录加载错误分开
  const [actionError, setActionError] = useState('')

  // 客户端加密上传：是否可用由服务端配置决定
  const [encryptionEnabled, setEncryptionEnabled] = useState(false)
  const [encryptFiles, setEncryptFiles] = useState(false)

  useEffect(() => {
    let active = true
    void loadUploadConfig().then((config) => {
      if (active) setEncryptionEnabled(Boolean(config?.encryption_enabled))
    })
    return () => {
      active = false
    }
  }, [])

  const { uploading, phase, progress, error: uploadError, upload, clearError: clearUploadError } =
    useFileUpload({ parentFolderId: folderId, encrypted: encryptFiles, onUploaded: reload })

  // 新建文件夹
  const [showCreateFolder, setShowCreateFolder] = useState(false)

  // 删除
  const [deleting, setDeleting] = useState<Set<string>>(new Set())
  const [pendingDelete, setPendingDelete] = useState<DriveDeleteTarget | null>(null)

  const createFolder = async (folderName: string): Promise<boolean> => {
    setActionError('')
    try {
      const res = await folderApi.createFolder({ folder_name: folderName, parent_id: folderId })
      if (!res.success) {
        setActionError(res.message || '新建文件夹失败')
        return false
      }
      setShowCreateFolder(false)
      reload()
      return true
    } catch (err: unknown) {
      setActionError(getErrorMessage(err, '新建文件夹失败'))
      return false
    }
  }

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    // 先清空 input，允许重复上传同一文件（upload 内部会读取 File 对象）
    e.target.value = ''
    if (!file) return
    await upload(file)
  }

  const handleDownload = async (file: FileDataShow) => {
    setActionError('')
    try {
      const res = await fileApi.getDownloadUrl(file.id)
      if (!res.success || !res.data?.url) {
        setActionError(res.message || '下载失败')
        return
      }
      // 加密文件不能直接打开预签名链接（拿到的是密文），需拉取后逐块解密再落盘
      if (res.data.encryption) {
        await downloadAndDecrypt(res.data.encryption, res.data.url, file.file_name)
        return
      }
      window.open(res.data.url, '_blank', 'noopener,noreferrer')
    } catch (err: unknown) {
      setActionError(getErrorMessage(err, '下载失败'))
    }
  }

  /** 上传按钮文案：加密阶段与进度百分比 */
  const uploadLabel = (() => {
    if (!uploading) return '上传文件'
    if (phase === 'hashing') return '计算校验中...'
    if (phase === 'encrypting') return '加密中...'
    if (progress && progress.totalBytes > 0) {
      return `上传中... ${Math.floor((progress.uploadedBytes / progress.totalBytes) * 100)}%`
    }
    return '上传中...'
  })()

  /** 文件与文件夹删除流程一致，只有调用接口与文案不同（frontend-issues.md F6） */
  const handleDelete = useCallback(
    async (target: DriveDeleteTarget) => {
      const key = deleteKey(target)
      setDeleting((prev) => new Set(prev).add(key))
      setActionError('')
      try {
        const res =
          target.kind === 'file'
            ? await fileApi.deleteFile(target.id)
            : await folderApi.deleteFolder(target.id)
        if (res.success) {
          setPendingDelete(null)
          reload()
        } else {
          setActionError(res.message || '删除失败')
        }
      } catch (err: unknown) {
        setActionError(getErrorMessage(err, '删除失败'))
      } finally {
        setDeleting((prev) => {
          const next = new Set(prev)
          next.delete(key)
          return next
        })
      }
    },
    [reload],
  )

  const folders = data?.folder_list ?? []
  const files = data?.file_list ?? []
  const isEmpty = folders.length === 0 && files.length === 0

  return (
    <div>
      <h1 className="text-3xl font-bold text-gray-900 mb-6">云盘</h1>

      <Breadcrumbs breadcrumbs={data?.breadcrumbs} />

      {/* 操作按钮区 */}
      <div className="flex gap-3 mb-6">
        <button
          type="button"
          onClick={() => setShowCreateFolder((prev) => !prev)}
          aria-expanded={showCreateFolder}
          className="border border-purple-300 text-purple-700 font-medium px-4 py-2 rounded-lg hover:bg-purple-50 transition-colors text-sm"
        >
          + 新建文件夹
        </button>
        {/* 使用 label 包裹隐藏的 file input 实现自定义上传按钮 */}
        <label className="bg-purple-600 hover:bg-purple-700 text-white font-medium px-4 py-2 rounded-lg transition-colors text-sm cursor-pointer">
          {uploadLabel}
          <input
            type="file"
            onChange={handleUpload}
            className="hidden"
            disabled={uploading}
            aria-label="上传文件"
          />
        </label>
        {encryptionEnabled && (
          <label className="flex items-center gap-2 text-sm text-gray-600 cursor-pointer">
            <input
              type="checkbox"
              checked={encryptFiles}
              onChange={(e) => setEncryptFiles(e.target.checked)}
              disabled={uploading}
              aria-label="加密上传"
            />
            加密上传
          </label>
        )}
      </div>

      <ErrorAlert
        message={uploadError || actionError}
        onDismiss={() => {
          clearUploadError()
          setActionError('')
        }}
      />
      <ErrorAlert message={loadError} onRetry={reload} />

      {/* 创建文件夹表单 */}
      <CreateFolderForm open={showCreateFolder} onCreate={createFolder} />

      {/* 目录内容区域 */}
      {loading ? (
        <Spinner label="正在加载目录内容…" />
      ) : (
        <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
          {folders.length > 0 && (
            <div>
              <div className="px-6 py-3 bg-gray-50 text-xs font-semibold text-gray-500 uppercase">
                文件夹
              </div>
              {folders.map((folder) => (
                <FolderRow
                  key={folder.id}
                  folder={folder}
                  deleting={deleting.has(deleteKey({ kind: 'folder', id: folder.id, name: folder.name }))}
                  onDelete={setPendingDelete}
                />
              ))}
            </div>
          )}

          {files.length > 0 && (
            <div>
              <div className="px-6 py-3 bg-gray-50 text-xs font-semibold text-gray-500 uppercase">
                文件
              </div>
              {files.map((file) => (
                <FileRow
                  key={file.id}
                  file={file}
                  deleting={deleting.has(deleteKey({ kind: 'file', id: file.id, name: file.file_name }))}
                  onDownload={handleDownload}
                  onDelete={setPendingDelete}
                />
              ))}
            </div>
          )}

          {isEmpty && <div className="text-center py-12 text-gray-400 text-sm">此文件夹为空</div>}
        </div>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        title={pendingDelete?.kind === 'file' ? '删除文件' : '删除文件夹'}
        description={
          pendingDelete
            ? `确定要删除${pendingDelete.kind === 'file' ? '文件' : '文件夹'} "${pendingDelete.name}" 吗？`
            : undefined
        }
        confirmLabel="删除"
        busy={pendingDelete !== null && deleting.has(deleteKey(pendingDelete))}
        onConfirm={() => {
          if (pendingDelete) void handleDelete(pendingDelete)
        }}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
