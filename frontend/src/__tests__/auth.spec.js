import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import router from '../router'
import { useAuthStore } from '../stores/auth'
import { useRoleStore } from '../stores/role'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function freshAuth() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return useAuthStore(pinia)
}

describe('认证 Store', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('三种预置角色可以登录并同步角色菜单', async () => {
    const auth = freshAuth()

    await auth.login({ account: '13800002048', password: '123456' })
    expect(auth.role).toBe('patient')
    expect(auth.homePath).toBe('/home')
    expect(auth.currentPatientProfile.id).toBe('P20260001')

    await auth.login({ account: 'wang.doctor', password: '123456' })
    expect(auth.role).toBe('doctor')
    expect(auth.homePath).toBe('/dashboard')

    await auth.login({ account: 'admin', password: 'Admin@123456' })
    expect(auth.role).toBe('admin')
    expect(auth.homePath).toBe('/admin')
  })

  it('账号或密码错误时登录失败', async () => {
    const auth = freshAuth()

    await expect(auth.login({ account: 'wang.doctor', password: 'wrong' })).rejects.toThrow(
      '账号或密码不正确',
    )
    expect(auth.isAuthenticated).toBe(false)
  })

  it('患者注册会生成独立患者 ID 与空档案，并自动登录', async () => {
    const auth = freshAuth()

    await auth.registerPatient({
      phone: '13912345678',
      password: 'abc123',
      code: '123456',
    })

    expect(auth.role).toBe('patient')
    expect(auth.user.name).toBe('患者5678')
    expect(auth.currentPatientProfile.id).not.toBe('P20260001')
    expect(auth.currentPatientProfile.id).toMatch(/^P2026/)
    expect(auth.currentPatientProfile.allergies).toEqual([])
    expect(auth.currentPatientProfile.chronicDiseases).toEqual([])

    await expect(
      auth.registerPatient({ phone: '13912345678', password: 'abc123', code: '123456' }),
    ).rejects.toThrow('已注册')
    await expect(
      auth.registerPatient({ phone: '13912345679', password: 'abc123', code: '000000' }),
    ).rejects.toThrow('验证码')
  })

  it('患者与医生可重置密码，管理员不允许自助找回', async () => {
    const auth = freshAuth()
    auth.logout()

    await auth.resetPassword({ phone: '13800002048', password: 'newpass1', code: '123456' })
    await expect(
      auth.login({ account: '13800002048', password: 'newpass1' }),
    ).resolves.toBeTruthy()
    auth.logout()

    await auth.resetPassword({ phone: '13800006621', password: 'docpass1', code: '123456' })
    await expect(
      auth.login({ account: 'wang.doctor', password: 'docpass1' }),
    ).resolves.toBeTruthy()

    await expect(
      auth.resetPassword({ phone: '13800000001', password: 'adminpass', code: '123456' }),
    ).rejects.toThrow('管理员账号不支持自助找回')
  })

  it('退出登录清除会话，刷新后可从本地会话恢复', async () => {
    const auth = freshAuth()
    await auth.login({ account: '13800002048', password: '123456' })

    const fresh = freshAuth()
    expect(fresh.restore()).toBe(true)
    expect(fresh.user.name).toBe('张明远')

    fresh.logout()
    expect(fresh.isAuthenticated).toBe(false)
    expect(fresh.restore()).toBe(false)
  })

  it('新患者档案与演示患者数据隔离', async () => {
    const auth = freshAuth()
    await auth.registerPatient({ phone: '13700001111', password: 'abc123', code: '123456' })

    expect(auth.currentPatientProfile.name).not.toBe('张明远')
    expect(auth.currentPatientProfile.id).not.toBe('P20260001')
    expect(auth.profiles.P20260001.name).toBe('张明远')
  })
})

describe('认证路由守卫', () => {
  beforeEach(() => {
    window.localStorage.clear()
    setActivePinia(createPinia())
  })

  it(
    '未登录访问业务页面跳转登录页',
    async () => {
      await router.push('/dashboard')
      expect(router.currentRoute.value.path).toBe('/login')
      expect(router.currentRoute.value.query.redirect).toBe('/dashboard')
    },
    20000,
  )

  it('患者登录后访问医生/管理员页面会回到患者首页', async () => {
    const auth = useAuthStore()
    await auth.login({ account: '13800002048', password: '123456' })

    await router.push('/dashboard')
    expect(router.currentRoute.value.path).toBe('/home')

    await router.push('/admin')
    expect(router.currentRoute.value.path).toBe('/home')
  })

  it('已登录用户访问登录/注册页会跳回角色首页', async () => {
    const auth = useAuthStore()
    await auth.login({ account: 'wang.doctor', password: '123456' })

    await router.push('/patients')
    await router.push('/login')
    expect(router.currentRoute.value.path).toBe('/dashboard')

    await router.push('/register')
    expect(router.currentRoute.value.path).toBe('/dashboard')
  })

  it('刷新后恢复会话并允许访问对应角色页面', async () => {
    const auth = useAuthStore()
    await auth.login({ account: '13800002048', password: '123456' })

    const refreshedPinia = createPinia()
    setActivePinia(refreshedPinia)
    const restored = useAuthStore(refreshedPinia)
    expect(restored.restore()).toBe(true)

    await router.push('/home')
    expect(router.currentRoute.value.path).toBe('/home')
  })

  it('角色菜单与登录角色一致', async () => {
    const auth = useAuthStore()
    await auth.login({ account: 'admin', password: 'Admin@123456' })

    expect(useRoleStore().role).toBe('admin')
    expect(useRoleStore().menus).toHaveLength(6)
  })
})
