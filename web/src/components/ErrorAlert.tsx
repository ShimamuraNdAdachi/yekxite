/**
 * components/ErrorAlert.tsx — 统一的错误提示条
 *
 * 带 role="alert"（屏幕阅读器立即播报），可选重试与关闭按钮。
 * 页面用 state 保存错误文案，message 为空时不渲染任何内容。
 */

interface ErrorAlertProps {
  message?: string
  /** 提供后展示"重试"按钮 */
  onRetry?: () => void
  /** 提供后展示关闭按钮 */
  onDismiss?: () => void
  retryLabel?: string
}

export default function ErrorAlert({
  message,
  onRetry,
  onDismiss,
  retryLabel = '重试',
}: ErrorAlertProps) {
  if (!message) return null

  return (
    <div
      role="alert"
      className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm mb-4 flex items-center gap-3"
    >
      <span className="flex-1">{message}</span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="border border-red-300 rounded-lg px-3 py-1 font-medium hover:bg-red-100 transition-colors shrink-0"
        >
          {retryLabel}
        </button>
      )}
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="关闭错误提示"
          className="text-red-400 hover:text-red-600 shrink-0 leading-none"
        >
          ✕
        </button>
      )}
    </div>
  )
}
