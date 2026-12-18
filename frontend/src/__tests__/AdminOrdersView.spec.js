import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import AdminOrdersView from '../views/admin/AdminOrdersView.vue'
import { useBillingStore } from '../stores/billing'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(AdminOrdersView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('管理员支付订单', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示订单统计、列表并支持类型和状态筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.stat-card')).toHaveLength(4)
    expect(wrapper.findAll('.el-table__row')).toHaveLength(5)
    expect(wrapper.text()).toContain('AI 问诊报告')
    expect(wrapper.text()).toContain('MDT 会诊报告')

    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', 'ai_consultation')
    await flushPromises()
    wrapper.findAll('.el-table__row').forEach((row) => {
      expect(row.text()).toContain('AI 问诊报告')
    })

    selects[0].vm.$emit('update:modelValue', '')
    selects[1].vm.$emit('update:modelValue', 'paid')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(3)
  })

  it('查看订单详情并执行模拟退款，报告和历史订单保留', async () => {
    const wrapper = mountView()
    await flushPromises()
    const billingStore = useBillingStore()

    const row = wrapper
      .findAll('.el-table__row')
      .find((item) => item.text().includes('ORD-202612-0003'))
    await row.findAll('button').find((item) => item.text() === '查看详情').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('金额快照')
    expect(drawer.text()).toContain('模拟退款')

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await drawer.findAll('button').find((item) => item.text() === '模拟退款').trigger('click')
    await flushPromises()
    expect(confirmSpy).toHaveBeenCalled()
    expect(billingStore.getOrderById('ORD-202612-0003').status).toBe('refunded')
    expect(wrapper.find('.el-drawer').text()).toContain('已退款')
    confirmSpy.mockRestore()
  })
})
