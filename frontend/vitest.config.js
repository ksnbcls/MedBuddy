import { fileURLToPath, URL } from 'node:url'
import { defineConfig, configDefaults } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  test: {
    environment: 'jsdom',
    pool: 'threads',
    setupFiles: ['./src/__tests__/setup.js'],
    // element-plus 的 ESM 产物直接引用 async-validator 的 CJS 默认导出，
    // 需要交给 Vite 转换（inline），才能拿到正确的构造函数；
    // 否则 el-form 的规则校验在测试环境会被静默跳过。
    server: {
      deps: {
        inline: ['element-plus'],
      },
    },
    exclude: [...configDefaults.exclude, 'e2e/**'],
    root: fileURLToPath(new URL('./', import.meta.url)),
  },
})
