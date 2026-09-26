/**
 * components/drive/FileRow.tsx — 目录列表中的文件行
 */

import { formatSize } from '../../utils/file'
import type { DriveDeleteTarget, FileDataShow } from '../../types'

interface FileRowProps {
  file: FileDataShow
  /** 该文件是否正在删除 */
  deleting: boolean
  onDownload: (file: FileDataShow) => void
  onDelete: (target: DriveDeleteTarget) => void
}

export default function FileRow({ file, deleting, onDownload, onDelete }: FileRowProps) {
  return (
    <div className="flex items-center gap-3 px-6 py-3 border-t border-gray-100 hover:bg-gray-50 transition-colors">
      <span className="text-lg" aria-hidden="true">
        📄
      </span>
      <div className="flex-1 min-w-0">
        <p className="text-sm text-gray-800 font-medium truncate">{file.file_name}</p>
        <p className="text-xs text-gray-400">
          {formatSize(file.file_size)} &middot;{' '}
          {new Date(file.created_at).toLocaleDateString()}
        </p>
      </div>
      <button
        type="button"
        onClick={() => onDownload(file)}
        aria-label={`下载文件 ${file.file_name}`}
        className="border border-gray-300 text-gray-600 hover:bg-gray-100 px-3 py-1 rounded-lg transition-colors text-xs font-medium shrink-0"
      >
        下载
      </button>
      <button
        type="button"
        onClick={() => onDelete({ kind: 'file', id: file.id, name: file.file_name })}
        disabled={deleting}
        aria-label={`删除文件 ${file.file_name}`}
        className="border border-red-300 text-red-600 hover:bg-red-50 px-3 py-1 rounded-lg transition-colors text-xs font-medium disabled:opacity-50 shrink-0"
      >
        {deleting ? '删除中...' : '删除'}
      </button>
    </div>
  )
}
