import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessage } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import LoginView from '../views/auth/LoginView.vue'
import RegisterView from '../views/auth/RegisterView.vue'
import ForgotPasswordView from '../views/auth/ForgotPasswordView.vue'
import router from '../router'
import { login as apiLogin } from '@/api/auth'
import {
  AUTH_ACCOUNTS_KEY,
  useAuthStore,
} from '../stores/auth'
import { readStoredSession } from '@/utils/auth'

vi.mock('@/api/auth', () => ({
  login: vi.fn(),
}))

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

const mountedWrappers = []

function mountAuth(component) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mount(component, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  mountedWrappers.push(wrapper)
  return { wrapper, pinia }
}

afterEach(() => {
  while (mountedWrappers.length) {
    mountedWrappers.pop().unmount()
  }
})

function findButton(wrapper, label) {
  return wrapper.findAll('button').find((item) => item.text().includes(label))
}

describe('认证页面', () => {
  beforeEach(async () => {
    window.localStorage.clear()
    apiLogin.mockReset()
    const pinia = createPinia()
    setActivePinia(pinia)
    await router.push('/login')
  })

  it('登录页调用真实 API 并跳转患者首页', async () => {
    apiLogin.mockResolvedValueOnce({
      token: 'signed-access-token-patient',
      tokenType: 'Bearer',
      expiresIn: 3600,
      accountId: 101,
      role: 'patient',
      name: '张明远',
      patientId: 501,
    })
    const errorSpy = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const { wrapper, pinia } = mountAuth(LoginView)
    await flushPromises()

    await wrapper.find('input[placeholder="请输入手机号或医生/管理员账号"]').setValue('13800009001')
    await wrapper.find('input[placeholder="请输入密码"]').setValue('RealPassword!123')
    await findButton(wrapper, '登 录').trigger('click')

    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe('/home')
    })
    expect(apiLogin).toHaveBeenCalledWith({
      account: '13800009001',
      password: 'RealPassword!123',
    })
    expect(useAuthStore(pinia).role).toBe('patient')
    expect(readStoredSession().mode).toBe('api')
    expect(useAuthStore(pinia).token).toBe('signed-access-token-patient')
    expect(errorSpy).not.toHaveBeenCalled()
    errorSpy.mockRestore()
    await flushPromises()
  })

  it('登录失败时留在登录页并显示错误提示', async () => {
    apiLogin.mockRejectedValueOnce(
      Object.assign(new Error('Invalid account or password'), { apiStatus: 401 }),
    )
    const errorSpy = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const { wrapper, pinia } = mountAuth(LoginView)
    await flushPromises()

    await wrapper.find('input[placeholder="请输入手机号或医生/管理员账号"]').setValue('13800009001')
    await wrapper.find('input[placeholder="请输入密码"]').setValue('WrongPassword!1')
    await findButton(wrapper, '登 录').trigger('click')

    await vi.waitFor(() => {
      expect(errorSpy).toHaveBeenCalledWith('账号或密码不正确')
    })
    expect(router.currentRoute.value.path).toBe('/login')
    expect(useAuthStore(pinia).isAuthenticated).toBe(false)
    expect(window.localStorage.getItem('medbuddy:auth-session')).toBeNull()
    errorSpy.mockRestore()
  })

  it('开发环境提供独立 Mock 预览，不调用后端登录', async () => {
    const { wrapper, pinia } = mountAuth(LoginView)
    await flushPromises()

    await wrapper.find('input[placeholder="请输入手机号或医生/管理员账号"]').setValue('13800002048')
    await wrapper.find('input[placeholder="请输入密码"]').setValue('123456')
    const previewButton = findButton(wrapper, '使用已填账号进入 Mock 预览')
    expect(previewButton).toBeTruthy()
    await previewButton.trigger('click')

    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe('/home')
    })
    expect(apiLogin).not.toHaveBeenCalled()
    expect(useAuthStore(pinia).isPreviewSession).toBe(true)
    expect(useAuthStore(pinia).token).toBe('')
    expect(readStoredSession().mode).toBe('preview')
    await flushPromises()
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
    const { wrapper, pinia } = mountAuth(ForgotPasswordView)
    await flushPromises()

    await wrapper.find('input[placeholder="请输入注册手机号"]').setValue('13800002048')
    await wrapper.find('input[placeholder="演示验证码 123456"]').setValue('123456')
    await wrapper.find('input[placeholder="至少 6 位新密码"]').setValue('newpass1')
    await wrapper.find('input[placeholder="请再次输入新密码"]').setValue('newpass1')

    await findButton(wrapper, '重置密码').trigger('click')

    await vi.waitFor(() => {
      const auth = useAuthStore(pinia)
      const patient = auth.accounts.find((item) => item.phone === '13800002048')
      expect(patient.password).toBe('newpass1')
    })
    expect(window.localStorage.getItem(AUTH_ACCOUNTS_KEY)).toBeNull()
  })
})
