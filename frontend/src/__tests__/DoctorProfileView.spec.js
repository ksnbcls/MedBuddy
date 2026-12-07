import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import DoctorProfileView from '../views/doctor/DoctorProfileView.vue'
import ProfileView from '../views/ProfileView.vue'
import { THEME_STORAGE_KEY, useAppStore } from '../stores/app'
import { useRoleStore } from '../stores/role'

function mountView(component = DoctorProfileView) {
  const pinia = createPinia()
  setActivePinia(pinia)

  const wrapper = mount(component, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })

  return { wrapper, pinia }
}

async function openEditor(wrapper) {
  await wrapper.find('.profile-edit-btn').trigger('click')
  await flushPromises()
}

async function clickSave(wrapper) {
  await wrapper.findAll('.el-dialog__footer button').find((item) => item.text() === '保存').trigger('click')
  await flushPromises()
}

describe('医生个人中心', () => {
  beforeEach(() => {
    window.localStorage.clear()
    document.documentElement.className = ''
    delete document.documentElement.dataset.theme
  })

  it('展示医生资料、擅长领域与账号信息', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('个人中心')
    expect(wrapper.text()).toContain('王医生')
    expect(wrapper.text()).toContain('MB-D-2021-018')
    expect(wrapper.text()).toContain('心血管内科')
    expect(wrapper.text()).toContain('主治医师')
    expect(wrapper.text()).toContain('138****6621')
    expect(wrapper.text()).toContain('wang.doctor@medbuddy.demo')
    expect(wrapper.text()).toContain('冠心病')
    expect(wrapper.text()).toContain('在职')
    expect(wrapper.text()).toContain('2021-07-01')
    expect(wrapper.text()).toContain('最近登录')
  })

  it('编辑资料并保存后页面立即更新', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await openEditor(wrapper)
    expect(wrapper.find('.el-dialog').exists()).toBe(true)

    await wrapper.find('input[placeholder="请输入姓名"]').setValue('王明')
    await wrapper.find('input[placeholder="请输入 11 位手机号"]').setValue('13900001111')
    await wrapper.find('input[placeholder="请输入邮箱"]').setValue('wangming@medbuddy.demo')
    await wrapper
      .find('textarea[placeholder="请简要介绍专业背景与诊疗特色"]')
      .setValue('更新后的个人简介内容。')
    await flushPromises()

    await clickSave(wrapper)

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('王明')
    })
    expect(wrapper.text()).toContain('139****1111')
    expect(wrapper.text()).toContain('wangming@medbuddy.demo')
    expect(wrapper.text()).toContain('更新后的个人简介内容。')
  })

  it('表单校验阻止空姓名与非法手机号提交', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await openEditor(wrapper)
    await wrapper.find('input[placeholder="请输入姓名"]').setValue('')
    await wrapper.find('input[placeholder="请输入 11 位手机号"]').setValue('123')
    await clickSave(wrapper)

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('请输入姓名')
    })
    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('请输入正确的手机号')
    })

    expect(wrapper.find('.hero-name').text()).toContain('王医生')
    expect(wrapper.find('.el-dialog').exists()).toBe(true)
  })

  it('通知偏好开关可以切换', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    const switches = wrapper.findAllComponents({ name: 'ElSwitch' })
    expect(switches).toHaveLength(3)
    expect(switches[0].props('modelValue')).toBe(true)

    switches[0].vm.$emit('update:modelValue', false)
    await flushPromises()

    expect(wrapper.findAllComponents({ name: 'ElSwitch' })[0].props('modelValue')).toBe(false)
  })

  it('主题偏好复用现有深浅主题机制并写入本地存储', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    const appStore = useAppStore(pinia)
    appStore.initTheme()
    expect(appStore.theme).toBe('dark')

    const lightOption = wrapper
      .findAll('.theme-option')
      .find((item) => item.text().includes('浅色'))
    await lightOption.trigger('click')
    await flushPromises()

    expect(appStore.theme).toBe('light')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
  })

  it('非医生角色在个人中心仍显示占位提示', async () => {
    const { wrapper, pinia } = mountView(ProfileView)
    await flushPromises()

    expect(wrapper.text()).toContain('王医生')

    useRoleStore(pinia).setRole('patient')
    await flushPromises()

    expect(wrapper.text()).toContain('模块建设中')
    expect(wrapper.text()).toContain('当前角色暂未开放个人中心')
  })
})
