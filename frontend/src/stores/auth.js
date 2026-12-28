import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { ROLE_DEFINITIONS } from '@/config/roleMenus'
import { login as loginWithApi } from '@/api/auth'
import {
  clearStoredSession,
  isSessionExpired,
  readStoredSession,
  writeStoredSession,
} from '@/utils/auth'
import {
  MOCK_CODE,
  createEmptyPatientProfile,
  seedAccounts,
  seedPatientProfiles,
} from '@/mock/auth/accounts'
import { useRoleStore } from './role'

export { AUTH_SESSION_KEY } from '@/utils/auth'

export const AUTH_ACCOUNTS_KEY = 'medbuddy:auth-accounts'
export const PATIENT_PROFILES_KEY = 'medbuddy:patient-profiles'
export const PREVIEW_AUTH_ENABLED = Boolean(import.meta.env.DEV)

function resolveStorage() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) return window.localStorage
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) return globalThis.localStorage
    return null
  } catch {
    return null
  }
}

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

function readJson(key, fallback) {
  const storage = resolveStorage()
  if (!storage) return clone(fallback)
  try {
    const raw = storage.getItem(key)
    return raw ? JSON.parse(raw) : clone(fallback)
  } catch {
    return clone(fallback)
  }
}

function writeJson(key, value) {
  try {
    resolveStorage()?.setItem(key, JSON.stringify(value))
  } catch {
    // localStorage 不可用时仅保留内存状态
  }
}

function removeKey(key) {
  try {
    resolveStorage()?.removeItem(key)
  } catch {
    // ignore
  }
}

function normalizeRole(role) {
  return typeof role === 'string' && ROLE_DEFINITIONS[role] ? role : null
}

function normalizeLoginError(error) {
  const status = error?.apiStatus ?? error?.status ?? error?.response?.status
  const messages = {
    400: '登录参数有误',
    401: '账号或密码不正确',
    403: '账号没有可用角色',
    422: '登录信息格式不正确',
    500: '登录服务暂时不可用，请稍后重试',
    502: '登录服务暂时不可用，请稍后重试',
    503: '登录服务暂时不可用，请稍后重试',
    504: '登录服务响应超时，请稍后重试',
  }
  const normalized = new Error(messages[status] ?? error?.message ?? '登录失败，请稍后重试')
  normalized.status = status ?? null
  return normalized
}

export const useAuthStore = defineStore('auth', () => {
  // 旧版 Mock 会把明文密码写入这里；登录基础设施升级后立即清除。
  removeKey(AUTH_ACCOUNTS_KEY)

  const accounts = ref(clone(seedAccounts))
  const profiles = ref(readJson(PATIENT_PROFILES_KEY, seedPatientProfiles))
  const user = ref(null)
  const token = ref('')
  const sessionMode = ref(null)

  const previewAvailable = PREVIEW_AUTH_ENABLED
  const isPreviewSession = computed(() => sessionMode.value === 'preview')
  const isAuthenticated = computed(() => {
    if (!user.value) return false
    if (sessionMode.value === 'preview') return PREVIEW_AUTH_ENABLED
    return sessionMode.value === 'api' && Boolean(token.value)
  })
  const role = computed(() => user.value?.role ?? null)
  const roleLabel = computed(() => {
    if (!role.value) return ''
    const label = ROLE_DEFINITIONS[role.value]?.label ?? ''
    return isPreviewSession.value ? `${label} · Mock 预览` : label
  })
  const homePath = computed(() =>
    role.value ? ROLE_DEFINITIONS[role.value]?.home ?? '/login' : '/login',
  )
  const currentPatientProfile = computed(() =>
    role.value === 'patient' ? profiles.value[user.value?.patientId] ?? null : null,
  )

  function persistProfiles() {
    writeJson(PATIENT_PROFILES_KEY, profiles.value)
  }

  watch(profiles, persistProfiles, { deep: true })

  function syncRole() {
    if (role.value) useRoleStore().setRole(role.value)
  }

  function resetMemorySession() {
    user.value = null
    token.value = ''
    sessionMode.value = null
  }

  function setApiSession(response, account) {
    const nextRole = normalizeRole(response?.role)
    if (!nextRole) {
      throw new Error('服务端返回了不支持的角色')
    }

    const accessToken = typeof response?.token === 'string' ? response.token.trim() : ''
    if (!accessToken || accessToken.startsWith('mock-session-')) {
      throw new Error('登录服务未返回有效 Token')
    }
    if (response?.tokenType !== 'Bearer') {
      throw new Error('登录服务返回的 Token 类型不受支持')
    }
    const expiresIn = Number(response?.expiresIn)
    if (!Number.isFinite(expiresIn) || expiresIn <= 0) {
      throw new Error('登录服务返回的 Token 有效期无效')
    }

    const name = typeof response?.name === 'string' ? response.name.trim() : ''
    if (!name) throw new Error('登录服务未返回账号名称')

    const patientId = response?.patientId ?? null
    if (
      nextRole === 'patient' &&
      !(
        (typeof patientId === 'number' && Number.isFinite(patientId)) ||
        (typeof patientId === 'string' && patientId.trim())
      )
    ) {
      throw new Error('患者账号缺少患者身份标识')
    }

    const nextUser = {
      accountId: response?.accountId,
      account,
      name,
      role: nextRole,
      patientId,
      doctorId: response?.doctorId ?? null,
    }
    if (
      !(
        (typeof nextUser.accountId === 'number' && Number.isFinite(nextUser.accountId)) ||
        (typeof nextUser.accountId === 'string' && nextUser.accountId.trim())
      )
    ) {
      throw new Error('登录服务未返回账号标识')
    }

    writeStoredSession({
      version: 2,
      mode: 'api',
      tokenType: 'Bearer',
      token: accessToken,
      expiresAt: Date.now() + expiresIn * 1000,
      user: nextUser,
    })

    user.value = nextUser
    token.value = accessToken
    sessionMode.value = 'api'
    syncRole()
  }

  function setPreviewSession(account) {
    if (!PREVIEW_AUTH_ENABLED) {
      throw new Error('本地 Mock 预览仅在开发环境可用')
    }
    const nextRole = normalizeRole(account?.role)
    if (!nextRole) throw new Error('Mock 账号角色不受支持')

    const nextUser = {
      accountId: account.id,
      account: account.account,
      name: account.name,
      role: nextRole,
      patientId: account.patientId ?? null,
      doctorId: account.doctorId ?? null,
    }
    writeStoredSession({
      version: 2,
      mode: 'preview',
      tokenType: '',
      token: '',
      expiresAt: null,
      user: nextUser,
    })

    user.value = nextUser
    token.value = ''
    sessionMode.value = 'preview'
    syncRole()
  }

  async function login({ account, password }) {
    const credentials = {
      account: String(account ?? '').trim(),
      password: String(password ?? ''),
    }
    if (!credentials.account || !credentials.password) {
      throw new Error('请输入账号和密码')
    }

    let response
    try {
      response = await loginWithApi(credentials)
    } catch (error) {
      throw normalizeLoginError(error)
    }

    setApiSession(response, credentials.account)
    return user.value
  }

  function loginPreview({ account, password }) {
    if (!PREVIEW_AUTH_ENABLED) {
      throw new Error('本地 Mock 预览仅在开发环境可用')
    }
    const key = String(account ?? '').trim()
    const target = accounts.value.find(
      (item) => item.account.toLowerCase() === key.toLowerCase() || item.phone === key,
    )

    if (!target || target.password !== password) {
      throw new Error('账号或密码不正确')
    }
    if (target.status !== '启用') {
      throw new Error('该账号已被禁用，请联系平台管理员')
    }

    setPreviewSession(target)
    return user.value
  }

  function restore() {
    const session = readStoredSession()
    if (!session) {
      resetMemorySession()
      return false
    }
    if (session.mode === 'preview' && !PREVIEW_AUTH_ENABLED) {
      clearStoredSession()
      resetMemorySession()
      return false
    }
    if (session.mode === 'api' && isSessionExpired(session)) {
      clearStoredSession()
      resetMemorySession()
      return false
    }

    user.value = session.user
    token.value = session.mode === 'api' ? session.token : ''
    sessionMode.value = session.mode
    syncRole()
    return true
  }

  function nextPatientId() {
    const existing = new Set(Object.keys(profiles.value))
    let sequence = 100
    while (existing.has(`P2026${String(sequence).padStart(4, '0')}`)) sequence += 1
    return `P2026${String(sequence).padStart(4, '0')}`
  }

  function nextAccountId() {
    const max = accounts.value.reduce((result, item) => {
      const value = Number(item.id.replace('A', ''))
      return Number.isFinite(value) ? Math.max(result, value) : result
    }, 1000)
    return `A${max + 1}`
  }

  async function registerPatient({ phone, password, code }) {
    if (!PREVIEW_AUTH_ENABLED) {
      throw new Error('本地 Mock 注册仅在开发环境可用')
    }
    if (code !== MOCK_CODE) throw new Error('验证码不正确，演示验证码为 123456')
    if (accounts.value.some((item) => item.phone === phone)) {
      throw new Error('该手机号已注册，请直接登录')
    }
    if (!password || password.length < 6) throw new Error('密码至少需要 6 位')

    const patientId = nextPatientId()
    const name = `患者${String(phone).slice(-4)}`
    const profile = createEmptyPatientProfile({ patientId, name, phone })
    const account = {
      id: nextAccountId(),
      account: phone,
      phone,
      password,
      role: 'patient',
      name,
      patientId,
      status: '启用',
      createdAt: new Date().toISOString().slice(0, 10),
    }

    profiles.value[patientId] = profile
    accounts.value.push(account)
    persistProfiles()
    setPreviewSession(account)

    return { user: user.value, profile }
  }

  async function resetPassword({ phone, password, code }) {
    if (!PREVIEW_AUTH_ENABLED) {
      throw new Error('本地 Mock 密码找回仅在开发环境可用')
    }
    if (code !== MOCK_CODE) throw new Error('验证码不正确，演示验证码为 123456')
    if (!password || password.length < 6) throw new Error('新密码至少需要 6 位')

    const target = accounts.value.find((item) => item.phone === phone)
    if (!target) throw new Error('该手机号未注册')
    if (target.role === 'admin') {
      throw new Error('管理员账号不支持自助找回，请联系系统管理员')
    }

    target.password = password
    return true
  }

  function sendCode(phone, scene) {
    if (!PREVIEW_AUTH_ENABLED) {
      throw new Error('本地 Mock 验证码仅在开发环境可用')
    }
    if (!/^1[3-9]\d{9}$/.test(String(phone ?? ''))) {
      throw new Error('请输入正确的手机号')
    }
    if (scene === 'register') {
      if (accounts.value.some((item) => item.phone === phone)) {
        throw new Error('该手机号已注册，请直接登录')
      }
    }
    if (scene === 'reset') {
      const target = accounts.value.find((item) => item.phone === phone)
      if (!target) throw new Error('该手机号未注册')
      if (target.role === 'admin') {
        throw new Error('管理员账号不支持自助找回，请联系系统管理员')
      }
    }
    return MOCK_CODE
  }

  function verifyCode(code) {
    return code === MOCK_CODE
  }

  function updatePatientProfile(patch) {
    const patientId = user.value?.patientId
    const profile = patientId ? profiles.value[patientId] : null
    if (!profile) return

    Object.assign(profile, patch)
    if (patch.emergencyContact) {
      profile.emergencyContact = { ...profile.emergencyContact, ...patch.emergencyContact }
    }

    const account = accounts.value.find((item) => item.patientId === patientId)
    if (account) {
      if (patch.name) account.name = patch.name
      if (patch.phone) account.phone = patch.phone
    }
    if (user.value) user.value.name = profile.name
    persistProfiles()
  }

  function clearSession() {
    resetMemorySession()
    clearStoredSession()
    useRoleStore().setRole('doctor')
  }

  function logout() {
    clearSession()
  }

  return {
    accounts,
    profiles,
    user,
    token,
    sessionMode,
    previewAvailable,
    isPreviewSession,
    isAuthenticated,
    role,
    roleLabel,
    homePath,
    currentPatientProfile,
    restore,
    login,
    loginPreview,
    registerPatient,
    resetPassword,
    sendCode,
    verifyCode,
    updatePatientProfile,
    clearSession,
    logout,
  }
})
