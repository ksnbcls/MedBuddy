import { ref } from 'vue'
import { defineStore } from 'pinia'

export const THEME_STORAGE_KEY = 'medbuddy:theme'

const THEMES = ['dark', 'light']
const DEFAULT_THEME = 'dark'

/**
 * 取 localStorage：
 * 优先用 window.localStorage（浏览器 / jsdom），
 * 避免 Node 22+ 之后新增的实验性全局 localStorage 干扰测试环境。
 */
function resolveStorage() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) return window.localStorage
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) return globalThis.localStorage
    return null
  } catch {
    return null
  }
}

export function readStoredTheme() {
  const storage = resolveStorage()
  if (!storage) return DEFAULT_THEME
  try {
    const stored = storage.getItem(THEME_STORAGE_KEY)
    return THEMES.includes(stored) ? stored : DEFAULT_THEME
  } catch {
    return DEFAULT_THEME
  }
}

/**
 * 把主题落到 <html> 上：
 * - data-theme 驱动项目自身的 CSS Variables
 * - dark 类驱动 Element Plus 官方深色变量
 */
export function applyTheme(theme) {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  root.dataset.theme = theme
  root.classList.toggle('dark', theme === 'dark')
}

export const useAppStore = defineStore('app', () => {
  const theme = ref(readStoredTheme())
  // 左侧导航每次进入默认展开，避免旧的本地收起状态让新增入口不可见。
  const sidebarCollapsed = ref(false)

  function initTheme() {
    applyTheme(theme.value)
  }

  function setTheme(nextTheme) {
    theme.value = THEMES.includes(nextTheme) ? nextTheme : DEFAULT_THEME
    applyTheme(theme.value)
    try {
      resolveStorage()?.setItem(THEME_STORAGE_KEY, theme.value)
    } catch {
      // localStorage 不可用时仅本次会话生效，不影响页面渲染
    }
  }

  function toggleTheme() {
    setTheme(theme.value === 'dark' ? 'light' : 'dark')
  }

  function toggleSidebar() {
    setSidebarCollapsed(!sidebarCollapsed.value)
  }

  function setSidebarCollapsed(collapsed) {
    sidebarCollapsed.value = Boolean(collapsed)
  }

  return {
    theme,
    sidebarCollapsed,
    initTheme,
    setTheme,
    toggleTheme,
    toggleSidebar,
    setSidebarCollapsed,
  }
})
