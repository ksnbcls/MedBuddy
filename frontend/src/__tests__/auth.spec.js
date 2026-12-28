import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import router from '../router'
import { login as apiLogin } from '@/api/auth'
import {
  AUTH_ACCOUNTS_KEY,
  AUTH_SESSION_KEY,
  useAuthStore,
} from '../stores/auth'
import { useRoleStore } from '../stores/role'
import { readStoredSession, writeStoredSession } from '@/utils/auth'

vi.mock('@/api/auth', () => ({
  login: vi.fn(),
}))

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function freshAuth() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return useAuthStore(pinia)
}

function storageDump() {
  return Array.from({ length: window.localStorage.length }, (_, index) => {
    const key = window.localStorage.key(index)
    return key ? window.localStorage.getItem(key) : ''
  }).join('')
}

function apiResponse(role) {
  const identities = {
    patient: {
      accountId: 101,
      role: 'patient',
      name: '张明远',
      patientId: 501,
    },
    doctor: {
      accountId: 102,
      role: 'doctor',
      name: '王医生',
      patientId: null,
    },
    admin: {
      accountId: 103,
      role: 'admin',
      name: '平台管理员',
      patientId: null,
    },
  }
  return {
    token: `signed-access-token-${role}`,
    tokenType: 'Bearer',
    expiresIn: 3600,
    ...identities[role],
  }
}

async function loginAsApi(role, account = role) {
  apiLogin.mockResolvedValueOnce(apiResponse(role))
  const auth = freshAuth()
  await auth.login({ account, password: 'RealPassword!123' })
  return auth
}

describe('认证 Store', () => {
  beforeEach(() => {
    window.localStorage.clear()
    apiLogin.mockReset()
    setActivePinia(createPinia())
  })

  it('真实登录接口按服务端角色保存 Token 和身份', async () => {
    apiLogin.mockResolvedValueOnce(apiResponse('doctor'))
    const auth = freshAuth()

    await auth.login({ account: 'doctor.account', password: 'Secret!123456' })

    expect(apiLogin).toHaveBeenCalledWith({
      account: 'doctor.account',
      password: 'Secret!123456',
    })
    expect(auth.role).toBe('doctor')
    expect(auth.token).toBe('signed-access-token-doctor')
    expect(auth.isPreviewSession).toBe(false)
    expect(auth.user).toMatchObject({
      accountId: 102,
      account: 'doctor.account',
      name: '王医生',
      role: 'doctor',
      patientId: null,
    })

    const session = readStoredSession()
    expect(session.mode).toBe('api')
    expect(session.token).toBe('signed-access-token-doctor')
    expect(session.tokenType).toBe('Bearer')
    expect(session.user.role).toBe('doctor')
    expect(JSON.stringify(session)).not.toContain('Secret!123456')
  })

  it('正式登录角色来自服务端，不根据提交账号猜测', async () => {
    apiLogin.mockResolvedValueOnce(apiResponse('patient'))
    const auth = freshAuth()

    await auth.login({ account: 'admin', password: 'RealPassword!123' })

    expect(auth.role).toBe('patient')
    expect(auth.homePath).toBe('/home')
  })

  it('登录失败不写入会话，并转换为明确的错误提示', async () => {
    apiLogin.mockRejectedValueOnce(
      Object.assign(new Error('Invalid account or password'), { apiStatus: 401 }),
    )
    const auth = freshAuth()

    await expect(
      auth.login({ account: 'wang.doctor', password: 'wrong-password' }),
    ).rejects.toThrow('账号或密码不正确')

    expect(auth.isAuthenticated).toBe(false)
    expect(auth.token).toBe('')
    expect(window.localStorage.getItem(AUTH_SESSION_KEY)).toBeNull()
  })

  it('服务端返回未知角色时拒绝建立会话', async () => {
    apiLogin.mockResolvedValueOnce({
      ...apiResponse('doctor'),
      role: 'superuser',
    })
    const auth = freshAuth()

    await expect(
      auth.login({ account: 'unknown.role', password: 'RealPassword!123' }),
    ).rejects.toThrow('不支持的角色')
    expect(auth.isAuthenticated).toBe(false)
    expect(window.localStorage.getItem(AUTH_SESSION_KEY)).toBeNull()
  })

  it('Mock 预览角色与服务端登录明确隔离且不保存 Token', () => {
    const auth = freshAuth()

    auth.loginPreview({ account: '13800002048', password: '123456' })
    expect(auth.role).toBe('patient')
    expect(auth.token).toBe('')
    expect(auth.isPreviewSession).toBe(true)
    expect(auth.isAuthenticated).toBe(true)
    expect(auth.homePath).toBe('/home')
    expect(auth.roleLabel).toContain('Mock 预览')

    const session = readStoredSession()
    expect(session.mode).toBe('preview')
    expect(session.token).toBe('')
    expect(session.expiresAt).toBeNull()

    auth.logout()
    auth.loginPreview({ account: 'wang.doctor', password: '123456' })
    expect(auth.role).toBe('doctor')
    expect(auth.homePath).toBe('/dashboard')

    auth.logout()
    auth.loginPreview({ account: 'admin', password: 'Admin@123456' })
    expect(auth.role).toBe('admin')
    expect(auth.homePath).toBe('/admin')
    expect(useRoleStore().role).toBe('admin')
  })

  it('Mock 预览不把密码或旧账号数据保存到 localStorage', () => {
    window.localStorage.setItem(AUTH_ACCOUNTS_KEY, '[legacy]')
    const auth = freshAuth()

    auth.loginPreview({ account: '13800002048', password: '123456' })

    expect(window.localStorage.getItem(AUTH_ACCOUNTS_KEY)).toBeNull()
    expect(storageDump()).not.toContain('123456')
    expect(JSON.stringify(readStoredSession())).not.toContain('password')
  })

  it('退出登录清除内存会话和本地会话', async () => {
    const auth = await loginAsApi('patient')
    expect(auth.isAuthenticated).toBe(true)

    auth.logout()

    expect(auth.isAuthenticated).toBe(false)
    expect(auth.token).toBe('')
    expect(auth.user).toBeNull()
    expect(window.localStorage.getItem(AUTH_SESSION_KEY)).toBeNull()
  })

  it('刷新后可恢复真实 API 会话，过期会话会被清除', async () => {
    await loginAsApi('patient')
    const pinia = createPinia()
    setActivePinia(pinia)
    const restored = useAuthStore(pinia)

    expect(restored.restore()).toBe(true)
    expect(restored.role).toBe('patient')
    expect(restored.token).toBe('signed-access-token-patient')
    expect(restored.isPreviewSession).toBe(false)

    const current = readStoredSession()
    writeStoredSession({
      ...current,
      expiresAt: Date.now() - 1,
    })

    const expired = useAuthStore(createPinia())
    expect(expired.restore()).toBe(false)
    expect(expired.isAuthenticated).toBe(false)
    expect(window.localStorage.getItem(AUTH_SESSION_KEY)).toBeNull()
  })

  it('医生刷新后恢复真实医生角色和 Token', async () => {
    await loginAsApi('doctor')
    const refreshedPinia = createPinia()
    setActivePinia(refreshedPinia)
    const restored = useAuthStore(refreshedPinia)

    expect(restored.restore()).toBe(true)
    expect(restored.role).toBe('doctor')
    expect(restored.isPreviewSession).toBe(false)
    expect(restored.token).toBe('signed-access-token-doctor')
    expect(restored.homePath).toBe('/dashboard')
  })

  it('旧版 mock-session Token 和旧会话格式不会被当作真实登录', () => {
    window.localStorage.setItem(
      AUTH_SESSION_KEY,
      JSON.stringify({
        accountId: 'A1001',
        token: 'mock-session-A1001-123',
        role: 'patient',
      }),
    )
    const auth = freshAuth()

    expect(auth.restore()).toBe(false)
    expect(auth.isAuthenticated).toBe(false)
    expect(window.localStorage.getItem(AUTH_SESSION_KEY)).toBeNull()
  })

  it('预览模式仍可进行本地注册与密码找回，不写入明文密码', async () => {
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
    expect(window.localStorage.getItem(AUTH_ACCOUNTS_KEY)).toBeNull()
    expect(storageDump()).not.toContain('abc123')

    await expect(
      auth.registerPatient({ phone: '13912345678', password: 'abc123', code: '123456' }),
    ).rejects.toThrow('已注册')
    await expect(
      auth.registerPatient({ phone: '13912345679', password: 'abc123', code: '000000' }),
    ).rejects.toThrow('验证码')

    await auth.resetPassword({
      phone: '13800002048',
      password: 'newpass1',
      code: '123456',
    })
    expect(
      auth.loginPreview({ account: '13800002048', password: 'newpass1' }).role,
    ).toBe('patient')

    await expect(
      auth.resetPassword({ phone: '13800000001', password: 'adminpass', code: '123456' }),
    ).rejects.toThrow('管理员账号不支持自助找回')
  })

  it('新注册 Mock 患者档案与演示患者数据隔离', async () => {
    const auth = freshAuth()
    await auth.registerPatient({ phone: '13700001111', password: 'abc123', code: '123456' })

    expect(auth.currentPatientProfile.name).not.toBe('张明远')
    expect(auth.currentPatientProfile.id).not.toBe('P20260001')
    expect(auth.profiles.P20260001.name).toBe('张明远')
  })
})

describe('认证路由守卫', () => {
  beforeEach(async () => {
    window.localStorage.clear()
    apiLogin.mockReset()
    setActivePinia(createPinia())
    await router.push('/login')
  })

  it('未登录访问业务页面跳转登录页并保留目标地址', async () => {
    await router.push('/dashboard')
    expect(router.currentRoute.value.path).toBe('/login')
    expect(router.currentRoute.value.query.redirect).toBe('/dashboard')
  })

  it('患者不能进入医生和管理员页面', async () => {
    const auth = await loginAsApi('patient')
    expect(auth.role).toBe('patient')

    await router.push('/dashboard')
    expect(router.currentRoute.value.path).toBe('/home')

    await router.push('/report-review')
    expect(router.currentRoute.value.path).toBe('/home')

    await router.push('/admin')
    expect(router.currentRoute.value.path).toBe('/home')
  })

  it('医生不能进入患者和管理员页面', async () => {
    const auth = await loginAsApi('doctor')
    expect(auth.role).toBe('doctor')

    await router.push('/home')
    expect(router.currentRoute.value.path).toBe('/dashboard')

    await router.push('/admin')
    expect(router.currentRoute.value.path).toBe('/dashboard')
  })

  it('管理员只能进入管理员页面', async () => {
    const auth = await loginAsApi('admin')
    expect(auth.role).toBe('admin')

    await router.push('/home')
    expect(router.currentRoute.value.path).toBe('/admin')

    await router.push('/report-review')
    expect(router.currentRoute.value.path).toBe('/admin')
  })

  it('已登录用户访问登录/注册页会跳回角色首页', async () => {
    await loginAsApi('doctor')

    await router.push('/patients')
    await router.push('/login')
    expect(router.currentRoute.value.path).toBe('/dashboard')

    await router.push('/register')
    expect(router.currentRoute.value.path).toBe('/dashboard')
  })

  it('刷新后恢复真实会话并允许访问对应角色页面', async () => {
    const auth = await loginAsApi('patient')
    expect(auth.role).toBe('patient')

    const refreshedPinia = createPinia()
    setActivePinia(refreshedPinia)
    const restored = useAuthStore(refreshedPinia)
    expect(restored.restore()).toBe(true)
    expect(restored.token).toBe('signed-access-token-patient')

    await router.push('/home')
    expect(router.currentRoute.value.path).toBe('/home')
  })

  it('角色菜单与真实登录角色一致', async () => {
    await loginAsApi('admin')

    expect(useRoleStore().role).toBe('admin')
    expect(useRoleStore().menus).toHaveLength(7)
  })

  it('单独的界面角色预览不能绕过真实登录角色的路由权限', async () => {
    const auth = await loginAsApi('patient')
    expect(auth.role).toBe('patient')

    useRoleStore().setRole('doctor')
    await router.push('/report-review')

    expect(router.currentRoute.value.path).toBe('/home')
  })

  it('医生修改 roleStore 为患者也不能进入患者问诊路由', async () => {
    const auth = await loginAsApi('doctor')
    expect(auth.role).toBe('doctor')

    useRoleStore().setRole('patient')
    await router.push('/consultation')

    expect(router.currentRoute.value.path).toBe('/dashboard')
  })
})
