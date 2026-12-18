import { ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { adminAuditLogs } from '@/mock/admin/auditLogs'

export const AUDIT_STORE_KEY = 'medbuddy:audit-store-v1'

export const auditModuleOptions = [
  '用户管理',
  '专家管理',
  '权限配置',
  '系统设置',
  '审计日志',
  '报告审核',
  '支付订单',
  'MDT 会诊',
]

export const auditResultOptions = ['成功', '失败']

function nowText() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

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
  return value === undefined ? undefined : JSON.parse(JSON.stringify(value))
}

function readJson(key, fallback) {
  try {
    const raw = resolveStorage()?.getItem(key)
    const parsed = raw ? JSON.parse(raw) : null
    return parsed ?? clone(fallback)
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

function normalizeLog(item) {
  return {
    id: item.id ?? `LOG-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
    time: item.time ?? '',
    operator: item.operator ?? '系统',
    role: item.role ?? '系统',
    module: item.module ?? '系统设置',
    action: item.action ?? '操作',
    target: item.target ?? '',
    result: item.result ?? '成功',
    ip: item.ip ?? '127.0.0.1',
    detail: item.detail ?? '',
  }
}

export const useAuditStore = defineStore('audit', () => {
  const persisted = readJson(AUDIT_STORE_KEY, null)
  const persistedLogs = Array.isArray(persisted)
    ? persisted
    : Array.isArray(persisted?.logs)
      ? persisted.logs
      : null
  const logs = ref(
    persistedLogs?.length
      ? persistedLogs.filter(Boolean).map(normalizeLog)
      : adminAuditLogs.map(normalizeLog),
  )
  let sequence = logs.value.length

  watch(
    logs,
    (value) => writeJson(AUDIT_STORE_KEY, { version: 1, logs: value }),
    { deep: true },
  )

  function pushLog({
    module = '系统设置',
    action = '操作',
    target = '',
    result = '成功',
    operator = '系统',
    role = '系统',
    detail = '',
    ip = '127.0.0.1',
  } = {}) {
    sequence += 1
    const log = {
      id: `LOG-${Date.now()}-${sequence}`,
      time: nowText(),
      operator,
      role,
      module,
      action,
      target,
      result,
      ip,
      detail,
    }
    logs.value.unshift(log)
    return log
  }

  function getLogs() {
    return logs.value
  }

  return {
    logs,
    getLogs,
    pushLog,
  }
})
