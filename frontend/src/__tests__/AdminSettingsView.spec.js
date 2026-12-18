import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import AdminSettingsView from '../views/admin/AdminSettingsView.vue'
import { createPinia, setActivePinia } from 'pinia'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(AdminSettingsView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('管理端系统设置', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示基础参数、通知配置与安全策略', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('基础参数')
    expect(wrapper.text()).toContain('通知配置')
    expect(wrapper.text()).toContain('安全策略')
    expect(wrapper.findAllComponents({ name: 'ElSwitch' })).toHaveLength(6)
    expect(wrapper.find('input').element.value).toBe('MedBuddy 智能问诊平台')
  })

  it('修改平台名称并保存', async () => {
    const wrapper = mountView()
    await flushPromises()

    const input = wrapper.find('input')
    await input.setValue('MedBuddy 演示管理平台')
    await flushPromises()

    expect(input.element.value).toBe('MedBuddy 演示管理平台')

    const saveButton = wrapper
      .findAll('button')
      .find((item) => item.text() === '保存设置')
    expect(saveButton.exists()).toBe(true)
    await saveButton.trigger('click')
    await flushPromises()
  })

  it('恢复默认后平台名称还原', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('input').setValue('临时名称')
    const resetButton = wrapper
      .findAll('button')
      .find((item) => item.text() === '恢复默认')
    await resetButton.trigger('click')
    await flushPromises()

    expect(wrapper.find('input').element.value).toBe('MedBuddy 智能问诊平台')
  })
})
