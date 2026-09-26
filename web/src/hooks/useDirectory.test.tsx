// @vitest-environment jsdom
/**
 * hooks/useDirectory.test.tsx — 目录加载的竞态与错误处理（frontend-issues.md F2）
 */

import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import { fireEvent } from '@testing-library/dom'
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest'
import { folderApi } from '../api/folder'
import { useDirectory } from './useDirectory'
import type { DirectoryContent } from '../types'

vi.mock('../api/folder', () => ({
  folderApi: { getFolderItems: vi.fn() },
}))

const getFolderItems = folderApi.getFolderItems as unknown as Mock

const content = (name: string): DirectoryContent => ({
  folder_list: [{ id: name, name, created_at: '2026-01-01T00:00:00Z' }],
  file_list: [],
  breadcrumbs: [],
})

const ok = (name: string) => ({ success: true, data: content(name) })

beforeEach(() => vi.clearAllMocks())

// 未开启 vitest globals，Testing Library 的自动清理不会注册，需手动 cleanup
afterEach(() => cleanup())

function Harness({ folderKey }: { folderKey: string }) {
  const { data, loading, error, reload } = useDirectory(folderKey, true)
  return (
    <div>
      <span data-testid="loading">{String(loading)}</span>
      <span data-testid="error">{error}</span>
      <span data-testid="folders">{(data?.folder_list ?? []).map((f) => f.name).join(',')}</span>
      <button type="button" onClick={reload}>
        reload
      </button>
    </div>
  )
}

describe('useDirectory', () => {
  it('切换目录后，迟到的旧请求不会覆盖新目录内容', async () => {
    let resolveA: (value: unknown) => void = () => {}
    getFolderItems.mockImplementation((folderId: string) => {
      if (folderId === 'A') {
        return new Promise((resolve) => {
          resolveA = resolve
        })
      }
      return Promise.resolve(ok('B-folder'))
    })

    const { rerender } = render(<Harness folderKey="A" />)
    rerender(<Harness folderKey="B" />)

    await waitFor(() => expect(screen.getByTestId('folders').textContent).toBe('B-folder'))

    // A 的响应在切换之后才到达：必须被丢弃
    await act(async () => {
      resolveA(ok('A-folder'))
      await Promise.resolve()
    })

    expect(screen.getByTestId('folders').textContent).toBe('B-folder')
  })

  it('新目录数据到达前不展示上一个目录的内容', async () => {
    let resolveB: (value: unknown) => void = () => {}
    getFolderItems.mockImplementation((folderId: string) => {
      if (folderId === 'B') {
        return new Promise((resolve) => {
          resolveB = resolve
        })
      }
      return Promise.resolve(ok('A-folder'))
    })

    const { rerender } = render(<Harness folderKey="A" />)
    await waitFor(() => expect(screen.getByTestId('folders').textContent).toBe('A-folder'))

    rerender(<Harness folderKey="B" />)

    expect(screen.getByTestId('loading').textContent).toBe('true')
    expect(screen.getByTestId('folders').textContent).toBe('')

    await act(async () => {
      resolveB(ok('B-folder'))
      await Promise.resolve()
    })

    await waitFor(() => expect(screen.getByTestId('folders').textContent).toBe('B-folder'))
  })

  it('请求失败展示错误，重试成功后错误被清空', async () => {
    getFolderItems.mockRejectedValueOnce({ response: { data: { message: '目录不存在' } } })
    getFolderItems.mockResolvedValueOnce(ok('A-folder'))

    render(<Harness folderKey="A" />)

    await waitFor(() => expect(screen.getByTestId('error').textContent).toBe('目录不存在'))

    fireEvent.click(screen.getByRole('button', { name: 'reload' }))

    await waitFor(() => expect(screen.getByTestId('error').textContent).toBe(''))
    expect(screen.getByTestId('folders').textContent).toBe('A-folder')
  })

  it('接口返回 success:false 时展示服务端 message', async () => {
    getFolderItems.mockResolvedValue({ success: false, message: '无权访问该目录' })

    render(<Harness folderKey="A" />)

    await waitFor(() => expect(screen.getByTestId('error').textContent).toBe('无权访问该目录'))
    expect(screen.getByTestId('folders').textContent).toBe('')
  })

  it('卸载时中止在途请求', async () => {
    getFolderItems.mockReturnValue(new Promise(() => {}))

    const { unmount } = render(<Harness folderKey="A" />)
    const signal = getFolderItems.mock.calls[0][1] as AbortSignal

    expect(signal.aborted).toBe(false)
    unmount()
    expect(signal.aborted).toBe(true)
  })
})
