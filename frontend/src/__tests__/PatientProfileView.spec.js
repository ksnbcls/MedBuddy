import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientProfileView from '../views/patient/PatientProfileView.vue'
import ProfileView from '../views/ProfileView.vue'
import { THEME_STORAGE_KEY, useAppStore } from '../stores/app'
import { useAuthStore } from '../stores/auth'
import { useRoleStore } from '../stores/role'

function mountView(component = PatientProfileView, loginPatient = true) {
  const pinia = createPinia()
  setActivePinia(pinia)
  if (loginPatient) {
    useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })
  }

  const wrapper = mount(component, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })

  return { wrapper, pinia }
}

function dialogSave(wrapper) {
  return wrapper
    .findAll('.el-dialog__footer button')
    .find((item) => item.text() === '保存')
}

describe('患者端个人中心', () => {
  beforeEach(() => {
    window.localStorage.clear()
    document.documentElement.className = ''
    delete document.documentElement.dataset.theme
  })

  it('展示个人资料、健康档案、紧急联系人与账户设置', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('P20260001')
    expect(wrapper.text()).toContain('54 岁')
    expect(wrapper.text()).toContain('138****2048')
    expect(wrapper.text()).toContain('110101********1234')
    expect(wrapper.text()).toContain('青霉素过敏')
    expect(wrapper.text()).toContain('高血压 2 级')
    expect(wrapper.text()).toContain('172 cm')
    expect(wrapper.text()).toContain('78 kg')
    expect(wrapper.text()).toContain('A 型')
    expect(wrapper.text()).toContain('2023 年阑尾切除术')
    expect(wrapper.text()).toContain('李晓兰')
    expect(wrapper.text()).toContain('配偶')
    expect(wrapper.text()).toContain('139****7788')
    expect(wrapper.text()).toContain('修改密码')
    expect(wrapper.text()).toContain('主题设置')
  })

  it('编辑个人资料后页面同步更新', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await wrapper.find('.edit-profile-btn').trigger('click')
    await flushPromises()

    await wrapper.find('input[placeholder="请输入 11 位手机号"]').setValue('13900001111')
    await wrapper
      .find('input[placeholder="请输入联系地址"]')
      .setValue('演示市新城区健康大道 88 号')
    await flushPromises()

    await dialogSave(wrapper).trigger('click')
    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('139****1111')
    })
    expect(wrapper.text()).toContain('演示市新城区健康大道 88 号')
  })

  it('手机号格式错误时阻止保存', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await wrapper.find('.edit-profile-btn').trigger('click')
    await flushPromises()
    await wrapper.find('input[placeholder="请输入 11 位手机号"]').setValue('123')
    await dialogSave(wrapper).trigger('click')

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('请输入正确的手机号')
    })
    expect(wrapper.text()).toContain('138****2048')
  })

  it('编辑紧急联系人后页面同步更新', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await wrapper.find('.edit-contact-btn').trigger('click')
    await flushPromises()

    await wrapper.find('input[placeholder="请输入联系人姓名"]').setValue('李建国')
    await wrapper.find('input[placeholder="请输入 11 位手机号"]').setValue('13800009999')
    await flushPromises()

    await dialogSave(wrapper).trigger('click')
    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('李建国')
    })
    expect(wrapper.text()).toContain('138****9999')
  })

  it('通知与隐私偏好开关可以切换', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    const switches = wrapper.findAllComponents({ name: 'ElSwitch' })
    expect(switches).toHaveLength(5)
    expect(switches[0].props('modelValue')).toBe(true)

    switches[0].vm.$emit('update:modelValue', false)
    await flushPromises()

    expect(wrapper.findAllComponents({ name: 'ElSwitch' })[0].props('modelValue')).toBe(false)
  })

  it('密码修改为模拟交互并校验两次输入', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await wrapper.find('.password-btn').trigger('click')
    await flushPromises()

    await wrapper.find('input[placeholder="请输入当前密码"]').setValue('123456')
    await wrapper.find('input[placeholder="至少 6 位"]').setValue('abcdef')
    await wrapper.find('input[placeholder="请再次输入新密码"]').setValue('abcdeg')
    await wrapper
      .findAll('.el-dialog__footer button')
      .find((item) => item.text() === '确认修改')
      .trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('两次输入的新密码不一致')
  })

  it('主题切换沿用现有主题机制并持久化', async () => {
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

  it('ProfileView 按角色分流患者与医生页面，管理员保持占位', async () => {
    const { wrapper, pinia } = mountView(ProfileView, false)
    await flushPromises()

    expect(wrapper.text()).toContain('王医生')

    useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })
    await flushPromises()
    expect(wrapper.text()).toContain('张明远')

    useAuthStore(pinia).loginPreview({ account: 'admin', password: 'Admin@123456' })
    await flushPromises()
    useRoleStore(pinia).setRole('admin')
    await flushPromises()
    expect(wrapper.text()).toContain('模块建设中')
  })
})
