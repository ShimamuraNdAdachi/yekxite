/**
 * components/drive/CreateFolderForm.tsx — 新建文件夹表单
 *
 * 表单自身的输入与提交中状态留在组件内；创建成功后清空输入，
 * 是否关闭由父组件决定（onCreate 返回 false 表示失败，保留用户输入）。
 */

import { useState } from 'react'

interface CreateFolderFormProps {
  /** 是否展开 */
  open: boolean
  /** 创建文件夹；返回是否成功 */
  onCreate: (folderName: string) => Promise<boolean>
}

export default function CreateFolderForm({ open, onCreate }: CreateFolderFormProps) {
  const [folderName, setFolderName] = useState('')
  const [creating, setCreating] = useState(false)

  if (!open) return null

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    const name = folderName.trim()
    if (!name) return

    setCreating(true)
    try {
      if (await onCreate(name)) setFolderName('')
    } finally {
      setCreating(false)
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="bg-white border border-gray-200 rounded-xl p-4 mb-6 flex gap-3"
    >
      <input
        type="text"
        value={folderName}
        onChange={(e) => setFolderName(e.target.value)}
        className="flex-1 border border-gray-300 rounded-lg px-4 py-2 text-sm focus:ring-2 focus:ring-purple-500 focus:border-purple-500 outline-none"
        placeholder="文件夹名称"
        aria-label="文件夹名称"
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
  )
}
