/**
 * hooks/useDirectory.ts — 目录内容加载（可中止、防竞态）
 *
 * 解决 frontend-issues.md F2：
 * - 每次请求都挂在 AbortController 上，effect 清理时中止过期请求
 * - state 里记录数据所属的 folderKey，key 不匹配的数据一律不展示，
 *   即使过期请求的回调仍被触发（abort 与响应同刻的极端情况）也不会串目录
 * - 请求开始时清空上一次的错误
 *
 * folderKey 由路由参数直接给出（根目录用 ROOT_FOLDER_ID），
 * 不再用镜像 state 保存"当前文件夹"，URL 即唯一真相（F6/F17）。
 */

import { useCallback, useEffect, useState } from 'react'
import { folderApi } from '../api/folder'
import { getErrorMessage } from '../utils/http'
import type { DirectoryContent } from '../types'

interface DirectoryState {
  /** 该份数据所属的目录 key */
  key: string
  data: DirectoryContent | null
  error: string
  loading: boolean
}

const IDLE_STATE: DirectoryState = { key: '', data: null, error: '', loading: true }

export function useDirectory(folderKey: string, enabled: boolean) {
  const [state, setState] = useState<DirectoryState>(IDLE_STATE)
  /** 手动刷新令牌：删除/上传/新建文件夹后 +1，触发 effect 重新拉取 */
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    if (!enabled) return

    const controller = new AbortController()

    folderApi
      .getFolderItems(folderKey, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return
        if (res.success && res.data) {
          setState({ key: folderKey, data: res.data, error: '', loading: false })
        } else {
          setState({
            key: folderKey,
            data: null,
            error: res.message || '加载目录失败',
            loading: false,
          })
        }
      })
      .catch((err: unknown) => {
        // 主动中止不算错误，也不写 state
        if (controller.signal.aborted) return
        setState({
          key: folderKey,
          data: null,
          error: getErrorMessage(err, '加载目录失败'),
          loading: false,
        })
      })

    return () => controller.abort()
  }, [folderKey, enabled, reloadToken])

  const reload = useCallback(() => {
    // 同一目录刷新时先回到加载态（事件回调中调用，不涉及 effect 内 setState）
    setState((prev) => (prev.key === folderKey ? { ...prev, loading: true, error: '' } : prev))
    setReloadToken((token) => token + 1)
  }, [folderKey])

  // 数据不属于当前目录时视为加载中：切目录瞬间不会显示上一个目录的内容
  const current = state.key === folderKey ? state : { ...IDLE_STATE, key: folderKey }

  return {
    data: current.data,
    error: current.error,
    loading: enabled && current.loading,
    reload,
  }
}
