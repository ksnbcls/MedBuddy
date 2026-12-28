import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ElMessage } from 'element-plus'

import request, {
  resolveApiErrorMessage,
  setUnauthorizedHandler,
} from '@/api/request'
import { login as apiLogin } from '@/api/auth'
import {
  clearStoredSession,
  readStoredSession,
  writeStoredSession,
} from '@/utils/auth'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

const originalAdapter = request.defaults.adapter
let errorSpy

function setAdapter(handler) {
  request.defaults.adapter = handler
}

function errorAdapter(status, detail) {
  return async (config) => {
    const error = new Error(`Request failed with status code ${status}`)
    error.isAxiosError = true
    error.config = config
    error.response = {
      status,
      statusText: '',
      headers: {},
      config,
      data: detail === undefined ? {} : { detail },
    }
    throw error
  }
}

function apiSession() {
  return {
    version: 2,
    mode: 'api',
    tokenType: 'Bearer',
    token: 'signed-access-token',
    expiresAt: Date.now() + 60000,
    user: {
      accountId: 101,
      account: 'patient',
      name: '患者',
      role: 'patient',
      patientId: 501,
    },
  }
}

function previewSession() {
  return {
    version: 2,
    mode: 'preview',
    tokenType: '',
    token: '',
    expiresAt: null,
    user: {
      accountId: 'A1001',
      account: '13800002048',
      name: '张明远',
      role: 'patient',
      patientId: 'P20260001',
    },
  }
}

function authorizationHeader(config) {
  const headers = config.headers ?? {}
  if (typeof headers.get === 'function') return headers.get('Authorization')
  return headers.Authorization
}

describe('Axios 请求基础设施', () => {
  beforeEach(() => {
    window.localStorage.clear()
    clearStoredSession()
    setUnauthorizedHandler(null)
    errorSpy = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    setAdapter(async (config) => ({
      data: {},
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
    }))
  })

  afterEach(() => {
    errorSpy.mockRestore()
    setUnauthorizedHandler(null)
    clearStoredSession()
    request.defaults.adapter = originalAdapter
  })

  it('默认 API 地址为 /api 并配置合理的超时时间', () => {
    expect(request.defaults.baseURL).toBe('/api')
    expect(request.defaults.timeout).toBe(15000)
  })

  it('请求拦截器自动附加 Bearer Token，返回后端响应体', async () => {
    writeStoredSession(apiSession())
    let seenConfig
    setAdapter(async (config) => {
      seenConfig = config
      return {
        data: { status: 'ok' },
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
      }
    })

    const data = await request.get('/health')

    expect(data).toEqual({ status: 'ok' })
    expect(authorizationHeader(seenConfig)).toBe('Bearer signed-access-token')
  })

  it('Mock 预览会话不向真实 API 附加 Token', async () => {
    writeStoredSession(previewSession())
    let seenConfig
    setAdapter(async (config) => {
      seenConfig = config
      return {
        data: {},
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
      }
    })

    await request.get('/health')

    expect(authorizationHeader(seenConfig)).toBeUndefined()
  })

  it('真实登录接口请求 /auth/login 且不携带旧 Token、不自动跳转', async () => {
    writeStoredSession(apiSession())
    let seenConfig
    setAdapter(async (config) => {
      seenConfig = config
      return {
        data: { token: 'new-token' },
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
      }
    })

    await apiLogin({ account: 'doctor.account', password: 'Secret!123456' })

    expect(seenConfig.method).toBe('post')
    expect(seenConfig.url).toBe('/auth/login')
    expect(authorizationHeader(seenConfig)).toBeUndefined()
    expect(JSON.parse(seenConfig.data)).toEqual({
      account: 'doctor.account',
      password: 'Secret!123456',
    })
    expect(seenConfig.skipAuthRedirect).toBe(true)
    expect(seenConfig.skipErrorMessage).toBe(true)
  })

  it('401 清理 Token 并调用统一失效处理器，只提示和跳转一次', async () => {
    writeStoredSession(apiSession())
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    setAdapter(errorAdapter(401, 'Token expired'))

    await expect(request.get('/protected')).rejects.toMatchObject({
      apiStatus: 401,
      apiMessage: '登录状态已失效，请重新登录',
    })
    expect(window.localStorage.getItem('medbuddy:auth-session')).toBeNull()
    expect(handler).toHaveBeenCalledTimes(1)
    expect(errorSpy).toHaveBeenCalledTimes(1)
    expect(errorSpy).toHaveBeenCalledWith('登录状态已失效，请重新登录')

    await expect(request.get('/protected')).rejects.toMatchObject({
      apiStatus: 401,
    })
    expect(handler).toHaveBeenCalledTimes(1)
    expect(errorSpy).toHaveBeenCalledTimes(1)
  })

  it.each([
    [400, '请求参数有误，请检查输入内容'],
    [403, '没有权限执行该操作'],
    [404, '请求的资源不存在'],
    [409, '当前业务状态已发生变化，请刷新后重试'],
    [422, '参数校验失败，请检查输入内容'],
    [500, '服务器内部错误'],
    [503, '服务暂时不可用'],
  ])('HTTP %s 返回统一错误文案', (status, expected) => {
    expect(
      resolveApiErrorMessage({
        response: { status, data: { detail: 'backend detail' } },
      }),
    ).toBe(expected)
  })

  it('网络失败和请求超时返回明确提示', () => {
    expect(resolveApiErrorMessage({ code: 'ERR_NETWORK' })).toBe(
      '网络连接失败，请检查网络或后端服务',
    )
    expect(resolveApiErrorMessage({ code: 'ECONNABORTED' })).toBe('请求超时，请稍后重试')
  })

  it('请求失败默认由拦截器统一提示，调用方无需重复弹窗', async () => {
    setAdapter(errorAdapter(409, 'conflict'))

    await expect(request.post('/orders', {})).rejects.toMatchObject({
      apiStatus: 409,
      notified: true,
    })
    expect(errorSpy).toHaveBeenCalledTimes(1)
    expect(errorSpy).toHaveBeenCalledWith('当前业务状态已发生变化，请刷新后重试')
  })

  it('skipErrorMessage 和 skipAuthRedirect 可用于登录等特殊请求', async () => {
    writeStoredSession(apiSession())
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    errorSpy.mockClear()
    setAdapter(errorAdapter(401, 'Invalid account or password'))

    await expect(
      request.post(
        '/auth/login',
        { account: 'admin', password: 'wrong' },
        { skipAuth: true, skipAuthRedirect: true, skipErrorMessage: true },
      ),
    ).rejects.toMatchObject({ apiStatus: 401 })

    expect(errorSpy).not.toHaveBeenCalled()
    expect(handler).not.toHaveBeenCalled()
    expect(readStoredSession()).not.toBeNull()
  })
})
