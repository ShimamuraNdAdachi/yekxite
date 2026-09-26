/**
 * utils/navigation.ts — 供非 React 代码（axios 拦截器等）使用的路由跳转桥
 *
 * axios 拦截器在 React 组件树之外，拿不到 useNavigate。
 * 这里保存一份由 <NavigationBridge /> 注入的 navigate 函数，
 * 从而用 SPA 路由跳转替代整页重载（frontend-issues.md F10）。
 */

type Navigator = (to: string, options?: { replace?: boolean }) => void

let navigatorFn: Navigator | null = null

/** 由 <NavigationBridge /> 在挂载时注入、卸载时清除 */
export function setNavigator(fn: Navigator | null): void {
  navigatorFn = fn
}

/** 路由跳转；React Router 尚未就绪时退化为浏览器跳转 */
export function navigateTo(to: string, options?: { replace?: boolean }): void {
  if (navigatorFn) {
    navigatorFn(to, options)
    return
  }
  window.location.assign(to)
}
