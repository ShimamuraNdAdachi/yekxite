/**
 * components/Spinner.tsx — 统一的加载指示器
 *
 * 带 role="status" + aria-live，屏幕阅读器可感知加载状态（frontend-issues.md F14）。
 */

export default function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex justify-center py-20" role="status" aria-live="polite">
      <div
        className="animate-spin h-8 w-8 border-4 border-purple-500 border-t-transparent rounded-full"
        aria-hidden="true"
      />
      <span className="sr-only">{label}</span>
    </div>
  )
}
