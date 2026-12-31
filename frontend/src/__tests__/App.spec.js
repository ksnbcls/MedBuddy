import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import App from '../App.vue'
import router from '../router'
import { THEME_STORAGE_KEY, useAppStore } from '../stores/app'
import { useAuthStore } from '../stores/auth'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

const CREDENTIALS = {
  doctor: { account: 'wang.doctor', password: '123456' },
  patient: { account: '13800002048', password: '123456' },
  admin: { account: 'admin', password: 'Admin@123456' },
}

async function mountApp(role = 'doctor') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const authStore = useAuthStore(pinia)
  await authStore.loginPreview(CREDENTIALS[role])
  await router.push(authStore.homePath)
  await router.isReady()

  const wrapper = mount(App, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  await flushPromises()

  return { wrapper, pinia, authStore }
}

describe('App', () => {
  beforeEach(async () => {
    window.localStorage.clear()
    document.documentElement.className = ''
    delete document.documentElement.dataset.theme
    const pinia = createPinia()
    setActivePinia(pinia)
    await router.push('/login')
  })

  it('renders the doctor workspace with demo statistics', async () => {
    const { wrapper } = await mountApp('doctor')

    expect(wrapper.text()).toContain('工作台')
    expect(wrapper.text()).toContain('病例总数')
    expect(wrapper.text()).toContain('待处理会诊')
    expect(wrapper.text()).toContain('待审核会诊报告')
    expect(wrapper.text()).toContain('今日新增病例')
    expect(wrapper.text()).toContain('待办事项')
    expect(wrapper.text()).toContain('最近会诊记录')
    expect(wrapper.findAll('.stat-card')).toHaveLength(4)
  })

  it('renders the 6-item doctor menu in the sidebar', async () => {
    const { wrapper } = await mountApp('doctor')
    const labels = wrapper.findAll('.el-menu-item').map((item) => item.text())

    expect(labels).toEqual(['工作台', '患者管理', 'AI 辅助会诊', '报告审核', '会诊记录', '个人中心'])
  })

  it('renders role-specific menus from the authenticated user', async () => {
    const patient = await mountApp('patient')
    expect(patient.wrapper.findAll('.el-menu-item')).toHaveLength(6)
    expect(patient.wrapper.text()).toContain('我的诊疗')
    patient.wrapper.unmount()

    const admin = await mountApp('admin')
    expect(admin.wrapper.findAll('.el-menu-item')).toHaveLength(7)
    expect(admin.wrapper.text()).toContain('审计日志')
  })

  it('shows the authenticated user in the header and logs out', async () => {
    const { wrapper } = await mountApp('doctor')

    expect(wrapper.text()).toContain('王医生')
    expect(wrapper.find('.role-switch').exists()).toBe(false)

    await wrapper.find('.user-menu').trigger('click')
    await flushPromises()

    const logoutItem = await vi.waitFor(() => {
      const item = Array.from(document.querySelectorAll('.el-dropdown-menu__item')).find(
        (element) => element.textContent.includes('退出登录'),
      )
      expect(item).toBeTruthy()
      return item
    })
    logoutItem.dispatchEvent(new MouseEvent('click', { bubbles: true }))

    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe('/login')
    })
    await flushPromises()

    expect(window.localStorage.getItem('medbuddy:auth-session')).toBeNull()
    expect(wrapper.text()).toContain('登录 MedBuddy')
  })

  it('renders the 404 page for unknown paths', async () => {
    const { wrapper } = await mountApp('doctor')

    await router.push('/this-page-does-not-exist')
    await flushPromises()

    expect(wrapper.text()).toContain('页面不存在')
  })

  it('navigates to the matched page when a menu item is clicked', async () => {
    const { wrapper } = await mountApp('doctor')

    await wrapper.findAll('.el-menu-item')[1].trigger('click')
    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe('/patients')
    })
    await flushPromises()

    expect(wrapper.text()).toContain('我的患者')
  })

  it('toggles the theme from the header toolbar', async () => {
    const { wrapper, pinia } = await mountApp('doctor')
    const appStore = useAppStore(pinia)
    appStore.initTheme()

    expect(appStore.theme).toBe('dark')
    await wrapper.get('[aria-label="切换主题"]').trigger('click')

    expect(appStore.theme).toBe('light')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
  })

  it('左侧导航默认展开，不恢复旧的收起状态', async () => {
    window.localStorage.setItem('medbuddy:sidebar-collapsed', '1')
    const { pinia } = await mountApp('doctor')
    const appStore = useAppStore(pinia)

    expect(appStore.sidebarCollapsed).toBe(false)
    appStore.setSidebarCollapsed(true)
    expect(appStore.sidebarCollapsed).toBe(true)

    const freshPinia = createPinia()
    setActivePinia(freshPinia)
    expect(useAppStore(freshPinia).sidebarCollapsed).toBe(false)
  })

  it('restores the authenticated session after a simulated refresh', async () => {
    const { authStore } = await mountApp('patient')
    expect(authStore.role).toBe('patient')

    const freshPinia = createPinia()
    setActivePinia(freshPinia)
    const restored = useAuthStore(freshPinia)

    expect(restored.restore()).toBe(true)
    expect(restored.role).toBe('patient')
    expect(restored.homePath).toBe('/home')
  })
})
