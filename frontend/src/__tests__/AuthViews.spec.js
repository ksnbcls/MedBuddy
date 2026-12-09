import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import LoginView from '../views/auth/LoginView.vue'
import RegisterView from '../views/auth/RegisterView.vue'
import ForgotPasswordView from '../views/auth/ForgotPasswordView.vue'
import router from '../router'
import {
  AUTH_ACCOUNTS_KEY,
  useAuthStore,
} from '../stores/auth'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function mountAuth(component) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mount(component, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  return { wrapper, pinia }
}

function findButton(wrapper, label) {
  return wrapper.findAll('button').find((item) => item.text().includes(label))
}

describe('认证页面', () => {
  beforeEach(async () => {
    window.localStorage.clear()
    const pinia = createPinia()
    setActivePinia(pinia)
    await router.push('/login')
  })

  it('登录页可以登录预置患者并跳转患者首页', async () => {
    const { wrapper, pinia } = mountAuth(LoginView)
    await flushPromises()

    await wrapper.find('input[placeholder="请输入手机号或医生/管理员账号"]').setValue('13800002048')
    await wrapper.find('input[placeholder="请输入密码"]').setValue('123456')
    await findButton(wrapper, '登 录').trigger('click')

    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe('/home')
    })
    expect(useAuthStore(pinia).role).toBe('patient')
  })

  it('注册页展示患者注册字段并关闭医生/管理员注册', async () => {
    const { wrapper } = mountAuth(RegisterView)
    await flushPromises()

    expect(wrapper.text()).toContain('仅向患者开放注册')
    expect(wrapper.text()).toContain('医生/专家账号由平台管理员创建或审核')
    expect(wrapper.find('input[placeholder="请输入 11 位手机号"]').exists()).toBe(true)
    expect(wrapper.find('input[placeholder="演示验证码 123456"]').exists()).toBe(true)
    expect(wrapper.find('input[placeholder="至少 6 位密码"]').exists()).toBe(true)
    expect(wrapper.find('input[placeholder="请再次输入密码"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('注册并登录')
  })

  it('患者可通过手机号与验证码重置密码', async () => {
    const { wrapper } = mountAuth(ForgotPasswordView)
    await flushPromises()

    await wrapper.find('input[placeholder="请输入注册手机号"]').setValue('13800002048')
    await wrapper.find('input[placeholder="演示验证码 123456"]').setValue('123456')
    await wrapper.find('input[placeholder="至少 6 位新密码"]').setValue('newpass1')
    await wrapper.find('input[placeholder="请再次输入新密码"]').setValue('newpass1')

    await findButton(wrapper, '重置密码').trigger('click')

    await vi.waitFor(() => {
      const accounts = JSON.parse(window.localStorage.getItem(AUTH_ACCOUNTS_KEY))
      const patient = accounts.find((item) => item.phone === '13800002048')
      expect(patient.password).toBe('newpass1')
    })
  })
})
