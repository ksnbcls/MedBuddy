import { ROLE_DEFINITIONS } from '@/config/roleMenus'

export const AUTH_SESSION_KEY = 'medbuddy:auth-session'
export const AUTH_SESSION_VERSION = 2

const VALID_MODES = new Set(['api', 'preview'])

function resolveStorage() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) return window.localStorage
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) return globalThis.localStorage
    return null
  } catch {
    return null
  }
}

function isSupportedRole(role) {
  return typeof role === 'string' && Boolean(ROLE_DEFINITIONS[role])
}

function isValidUser(user) {
  if (!user || typeof user !== 'object') return false
  if (!isSupportedRole(user.role)) return false
  if (typeof user.name !== 'string' || !user.name.trim()) return false
  if (typeof user.role !== 'string') return false

  const accountId = user.accountId
  const accountIdValid =
    (typeof accountId === 'number' && Number.isFinite(accountId)) ||
    (typeof accountId === 'string' && accountId.trim())
  if (!accountIdValid) return false

  if (user.role === 'patient') {
    const patientId = user.patientId
    const patientIdValid =
      (typeof patientId === 'number' && Number.isFinite(patientId)) ||
      (typeof patientId === 'string' && patientId.trim())
    if (!patientIdValid) return false
  }

  if (Object.prototype.hasOwnProperty.call(user, 'password')) return false
  return true
}

export function isValidSession(session) {
  if (!session || typeof session !== 'object') return false
  if (session.version !== AUTH_SESSION_VERSION) return false
  if (!VALID_MODES.has(session.mode)) return false
  if (!isValidUser(session.user)) return false
  if (Object.prototype.hasOwnProperty.call(session, 'password')) return false
  if (Object.prototype.hasOwnProperty.call(session.user, 'password')) return false

  if (session.mode === 'preview') {
    return session.token === '' && session.expiresAt === null
  }

  if (typeof session.token !== 'string' || !session.token) return false
  if (session.token.startsWith('mock-session-')) return false
  if (session.tokenType !== 'Bearer') return false
  return Number.isFinite(session.expiresAt)
}

export function readStoredSession() {
  const storage = resolveStorage()
  if (!storage) return null
  try {
    const raw = storage.getItem(AUTH_SESSION_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (!isValidSession(parsed)) {
      storage.removeItem(AUTH_SESSION_KEY)
      return null
    }
    return parsed
  } catch {
    try {
      storage.removeItem(AUTH_SESSION_KEY)
    } catch {
      // ignore
    }
    return null
  }
}

export function writeStoredSession(session) {
  if (!isValidSession(session)) {
    throw new Error('invalid auth session')
  }
  try {
    resolveStorage()?.setItem(AUTH_SESSION_KEY, JSON.stringify(session))
  } catch {
    // localStorage 不可用时仅保留内存状态
  }
}

export function clearStoredSession() {
  const storage = resolveStorage()
  if (!storage) return false
  try {
    const hadSession = Boolean(storage.getItem(AUTH_SESSION_KEY))
    storage.removeItem(AUTH_SESSION_KEY)
    return hadSession
  } catch {
    return false
  }
}

export function getStoredAccessToken() {
  const session = readStoredSession()
  if (!session || session.mode !== 'api') return ''
  return session.token
}

export function isSessionExpired(session) {
  if (!session || session.mode !== 'api') return false
  return !Number.isFinite(session.expiresAt) || Date.now() >= session.expiresAt
}
