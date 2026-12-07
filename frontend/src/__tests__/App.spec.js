import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import App from '../App.vue'
import router from '../router'
import { THEME_STORAGE_KEY, useAppStore } from '../stores/app'
import { useRoleStore } from '../stores/role'

// jsdom 未实现 scrollTo，路由的 scrollBehavior 会触发该调用
if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function mountApp() {
  const pinia = createPinia()
  setActivePinia(pinia)

  const wrapper = mount(App, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })

  return { wrapper, pinia }
}

describe('App', () => {
  beforeEach(async () => {
    window.localStorage.clear()
    document.documentElement.className = ''
    delete document.documentElement.dataset.theme
    await router.push('/dashboard')
    await router.isReady()
  })

  it('renders the doctor workspace with demo statistics', () => {
    const { wrapper } = mountApp()

    expect(wrapper.text()).toContain('工作台')
    expect(wrapper.text()).toContain('病例总数')
    expect(wrapper.text()).toContain('待处理会诊')
    expect(wrapper.text()).toContain('待审核报告')
    expect(wrapper.text()).toContain('今日新增病例')
    expect(wrapper.text()).toContain('待办事项')
    expect(wrapper.text()).toContain('最近会诊记录')
    expect(wrapper.text()).toContain('演示数据')
    expect(wrapper.findAll('.stat-card')).toHaveLength(4)
  })

  it('renders the 6-item doctor menu in the sidebar', () => {
    const { wrapper } = mountApp()
    const menuItems = wrapper.findAll('.el-menu-item')
    const labels = menuItems.map((item) => item.text())

    expect(menuItems).toHaveLength(6)
    expect(labels).toEqual(['工作台', '患者管理', 'AI 辅助会诊', '报告审核', '会诊记录', '个人中心'])
    expect(labels).not.toContain('病例管理')
    expect(labels).not.toContain('专家库')
  })

  it('switches sidebar menus when the preview role changes', async () => {
    const { wrapper, pinia } = mountApp()
    const roleStore = useRoleStore(pinia)

    roleStore.setRole('patient')
    await flushPromises()

    expect(wrapper.findAll('.el-menu-item')).toHaveLength(5)
    expect(wrapper.text()).toContain('我的病例')

    roleStore.setRole('admin')
    await flushPromises()

    expect(wrapper.findAll('.el-menu-item')).toHaveLength(7)
    expect(wrapper.text()).toContain('审计日志')

    roleStore.setRole('doctor')
    await flushPromises()

    expect(wrapper.findAll('.el-menu-item')).toHaveLength(6)
    expect(wrapper.text()).toContain('AI 辅助会诊')
  })

  it('switches role from the header and navigates to that role home', async () => {
    const { wrapper, pinia } = mountApp()
    const roleStore = useRoleStore(pinia)

    const dropdown = wrapper.findComponent({ name: 'ElDropdown' })
    expect(dropdown.exists()).toBe(true)

    dropdown.vm.$emit('command', 'patient')

    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe('/home')
    })
    await flushPromises()

    expect(roleStore.role).toBe('patient')
    expect(wrapper.findAll('.el-menu-item')).toHaveLength(5)
  })

  it('renders the 404 page for unknown paths', async () => {
    const { wrapper } = mountApp()

    await router.push('/this-page-does-not-exist')
    await flushPromises()

    expect(wrapper.text()).toContain('页面不存在')
  })

  it('navigates to the matched page when a menu item is clicked', async () => {
    const { wrapper } = mountApp()

    await wrapper.findAll('.el-menu-item')[1].trigger('click')
    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe('/patients')
    })
    await flushPromises()

    expect(wrapper.text()).toContain('患者总数')
    expect(wrapper.text()).toContain('演示数据')
  })

  it('toggles the theme from the header toolbar', async () => {
    const { wrapper, pinia } = mountApp()
    const appStore = useAppStore(pinia)
    appStore.initTheme()

    expect(appStore.theme).toBe('dark')

    expect(wrapper.get('[aria-label="切换主题"]').exists()).toBe(true)
    await wrapper.get('[aria-label="切换主题"]').trigger('click')

    expect(appStore.theme).toBe('light')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
  })

  it('applies the default dark theme and persists theme changes', () => {
    const { pinia } = mountApp()
    const appStore = useAppStore(pinia)

    appStore.initTheme()
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)

    appStore.toggleTheme()
    expect(appStore.theme).toBe('light')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)

    // 模拟刷新：新的 Pinia 实例从 localStorage 恢复主题
    const freshPinia = createPinia()
    setActivePinia(freshPinia)
    expect(useAppStore(freshPinia).theme).toBe('light')
  })
})
