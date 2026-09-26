/**
 * components/drive/FolderRow.tsx — 目录列表中的文件夹行
 */

import { Link } from 'react-router-dom'
import type { DriveDeleteTarget, FolderShow } from '../../types'

interface FolderRowProps {
  folder: FolderShow
  /** 该文件夹是否正在删除 */
  deleting: boolean
  onDelete: (target: DriveDeleteTarget) => void
}

export default function FolderRow({ folder, deleting, onDelete }: FolderRowProps) {
  return (
    <div className="flex items-center gap-3 px-6 py-3 border-t border-gray-100 hover:bg-purple-50 transition-colors">
      <Link to={`/drive/${folder.id}`} className="flex items-center gap-3 flex-1 min-w-0">
        <span className="text-lg" aria-hidden="true">
          📁
        </span>
        <span className="text-sm text-gray-800 font-medium truncate">{folder.name}</span>
      </Link>
      <button
        type="button"
        onClick={() => onDelete({ kind: 'folder', id: folder.id, name: folder.name })}
        disabled={deleting}
        aria-label={`删除文件夹 ${folder.name}`}
        className="border border-red-300 text-red-600 hover:bg-red-50 px-3 py-1 rounded-lg transition-colors text-xs font-medium disabled:opacity-50 shrink-0"
      >
        {deleting ? '删除中...' : '删除'}
      </button>
    </div>
  )
}
