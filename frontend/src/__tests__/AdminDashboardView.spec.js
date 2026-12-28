import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import AdminDashboardView from '../views/admin/AdminDashboardView.vue'
import router from '../router'
import { useAuthStore } from '../stores/auth'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: 'admin', password: 'Admin@123456' })

  return mount(AdminDashboardView, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('管理端工作台', () => {
  it('展示四项统计并包含医生总数', async () => {
    const wrapper = mountView()
    await flushPromises()

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(4)
    expect(cards[0].text()).toContain('平台用户')
    expect(cards[1].text()).toContain('待审核专家')
    expect(cards[2].text()).toContain('医生总数')
    expect(cards[2].text()).toContain('86')
    expect(cards[3].text()).toContain('今日操作')
    expect(wrapper.text()).not.toContain('合作机构')
  })

  it('展示待审核专家、审计日志与系统状态', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.pending-item')).toHaveLength(3)
    expect(wrapper.text()).toContain('李主任')
    expect(wrapper.text()).toContain('待审核')
    expect(wrapper.findAll('.log-item')).toHaveLength(6)
    expect(wrapper.text()).toContain('平台管理员')
    expect(wrapper.text()).toContain('系统状态')
    expect(wrapper.text()).toContain('AI 服务')

    const hrefs = wrapper.findAll('a').map((item) => item.attributes('href'))
    expect(hrefs).toContain('/experts-admin')
    expect(hrefs).toContain('/audit-logs')
  })
})
