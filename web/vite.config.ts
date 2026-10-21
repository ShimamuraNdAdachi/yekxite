import { defineConfig } from 'vitest/config'
import { loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiProxyTarget = env.VITE_API_PROXY_TARGET || 'http://localhost:8000'

  return {
    plugins: [react(), tailwindcss()],
    server: {
      // 5173 落在 Windows 的保留端口段内（Hyper-V/WinNAT 常见为 5162-5261），
      // 绑定会直接报 EACCES，因此改用保留段之外的端口
      port: 3000,
      proxy: {
        '/api': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
      },
    },
    test: {
      // 默认 node 环境；需要 DOM 的用例在文件顶部用 `// @vitest-environment jsdom` 单独声明
      environment: 'node',
      include: ['src/**/*.test.{ts,tsx}'],
    },
  }
})
