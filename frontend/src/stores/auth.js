import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { ROLE_DEFINITIONS } from '@/config/roleMenus'
import {
  MOCK_CODE,
  createEmptyPatientProfile,
  seedAccounts,
  seedPatientProfiles,
} from '@/mock/auth/accounts'
import { useRoleStore } from './role'

export const AUTH_SESSION_KEY = 'medbuddy:auth-session'
export const AUTH_ACCOUNTS_KEY = 'medbuddy:auth-accounts'
export const PATIENT_PROFILES_KEY = 'medbuddy:patient-profiles'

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

export const useAuthStore = defineStore('auth', () => {
  const accounts = ref(readJson(AUTH_ACCOUNTS_KEY, seedAccounts))
  const profiles = ref(readJson(PATIENT_PROFILES_KEY, seedPatientProfiles))
  const user = ref(null)
  const token = ref('')

  const isAuthenticated = computed(() => Boolean(user.value && token.value))
  const role = computed(() => user.value?.role ?? null)
  const roleLabel = computed(() => (role.value ? ROLE_DEFINITIONS[role.value]?.label : ''))
  const homePath = computed(() =>
    role.value ? ROLE_DEFINITIONS[role.value]?.home ?? '/login' : '/login',
  )
  const currentPatientProfile = computed(() =>
    role.value === 'patient' ? profiles.value[user.value?.patientId] ?? null : null,
  )

  function persistAccounts() {
    writeJson(AUTH_ACCOUNTS_KEY, accounts.value)
  }

  function persistProfiles() {
    writeJson(PATIENT_PROFILES_KEY, profiles.value)
  }

  watch(profiles, persistProfiles, { deep: true })

  function syncRole() {
    if (role.value) useRoleStore().setRole(role.value)
  }

  function makeToken(accountId) {
    return `mock-session-${accountId}-${Date.now()}`
  }

  function setSession(account, nextToken) {
    user.value = {
      accountId: account.id,
      account: account.account,
      name: account.name,
      role: account.role,
      patientId: account.patientId ?? '',
      doctorId: account.doctorId ?? '',
    }
    token.value = nextToken
    writeJson(AUTH_SESSION_KEY, {
      accountId: account.id,
      token: nextToken,
      role: account.role,
    })
    syncRole()
  }

  function restore() {
    const session = readJson(AUTH_SESSION_KEY, null)
    if (!session?.accountId) {
      user.value = null
      token.value = ''
      return false
    }

    const account = accounts.value.find((item) => item.id === session.accountId)
    if (!account || account.status !== '启用') {
      logout()
      return false
    }

    setSession(account, session.token ?? makeToken(account.id))
    return true
  }

  async function login({ account, password }) {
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

    setSession(target, makeToken(target.id))
    return user.value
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
    persistAccounts()
    persistProfiles()
    setSession(account, makeToken(account.id))

    return { user: user.value, profile }
  }

  async function resetPassword({ phone, password, code }) {
    if (code !== MOCK_CODE) throw new Error('验证码不正确，演示验证码为 123456')
    if (!password || password.length < 6) throw new Error('新密码至少需要 6 位')

    const target = accounts.value.find((item) => item.phone === phone)
    if (!target) throw new Error('该手机号未注册')
    if (target.role === 'admin') {
      throw new Error('管理员账号不支持自助找回，请联系系统管理员')
    }

    target.password = password
    persistAccounts()
    return true
  }

  function sendCode(phone, scene) {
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
      persistAccounts()
    }
    if (user.value) user.value.name = profile.name
    persistProfiles()
  }

  function logout() {
    user.value = null
    token.value = ''
    removeKey(AUTH_SESSION_KEY)
    useRoleStore().setRole('doctor')
  }

  return {
    accounts,
    profiles,
    user,
    token,
    isAuthenticated,
    role,
    roleLabel,
    homePath,
    currentPatientProfile,
    restore,
    login,
    registerPatient,
    resetPassword,
    sendCode,
    verifyCode,
    updatePatientProfile,
    logout,
  }
})
