import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import AdminAuditLogsView from '../views/admin/AdminAuditLogsView.vue'
import { createPinia, setActivePinia } from 'pinia'
import { useBillingStore } from '../stores/billing'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(AdminAuditLogsView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('管理端审计日志', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示日志列表并支持搜索与筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.el-table__row')).toHaveLength(10)
    expect(wrapper.text()).toContain('平台管理员')
    expect(wrapper.text()).toContain('共 20 条日志')

    const search = wrapper.find('.toolbar__search input')
    await search.setValue('王医生')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(2)

    await search.setValue('')
    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', '专家管理')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(4)

    selects[0].vm.$emit('update:modelValue', '')
    selects[1].vm.$emit('update:modelValue', '失败')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(2)
  })

  it('打开日志详情抽屉且内容只读', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.el-table__body .el-button').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('LOG-1208-001')
    expect(drawer.text()).toContain('平台管理员')
    expect(drawer.text()).toContain('IP')
    expect(drawer.text()).toContain('只读')
    expect(drawer.findAll('.el-button')).toHaveLength(0)
  })

  it('展示业务操作产生的动态审计日志', async () => {
    const wrapper = mountView()
    await flushPromises()
    useBillingStore().setAiReportPrice(29.9, {
      operator: '平台管理员',
      role: '管理员',
    })
    await flushPromises()

    expect(wrapper.text()).toContain('调整 AI 报告价格')
    expect(wrapper.text()).toContain('¥19.90 → ¥29.90')
  })
})
