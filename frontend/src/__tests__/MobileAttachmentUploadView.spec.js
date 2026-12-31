import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'

import MobileAttachmentUploadView from '../views/patient/MobileAttachmentUploadView.vue'
import {
  getPublicAttachmentUploadSession,
  uploadPublicAttachmentSessionFile,
} from '@/api/attachmentUploadSessions'

vi.mock('vue-router', () => ({
  useRoute: vi.fn(),
}))

vi.mock('@/api/attachmentUploadSessions', () => ({
  getPublicAttachmentUploadSession: vi.fn(),
  uploadPublicAttachmentSessionFile: vi.fn(),
}))

function sessionInfo(overrides = {}) {
  return {
    expiresAt: '2026-03-01T09:05:00',
    attachments: [],
    remaining: 5,
    maxFiles: 5,
    maxImageBytes: 10 * 1024 * 1024,
    maxFileBytes: 20 * 1024 * 1024,
    ...overrides,
  }
}

async function mountPage() {
  const wrapper = mount(MobileAttachmentUploadView, {
    global: { plugins: [ElementPlus] },
  })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  useRoute.mockReturnValue({ query: { token: 'qr-phone-token' } })
  getPublicAttachmentUploadSession.mockReset().mockResolvedValue(sessionInfo())
  uploadPublicAttachmentSessionFile.mockReset()
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('手机扫码附件上传页', () => {
  it('无患者登录态时读取二维码会话并展示拍照与文件入口', async () => {
    const wrapper = await mountPage()

    expect(getPublicAttachmentUploadSession).toHaveBeenCalledWith('qr-phone-token')
    expect(wrapper.text()).toContain('拍照上传')
    expect(wrapper.text()).toContain('选择文件')
    expect(wrapper.text()).toContain('还可上传 5 / 5 个附件')
    expect(wrapper.findAll('input[type="file"]')).toHaveLength(2)
  })

  it('手机选择文件后调用公开上传接口并刷新附件列表', async () => {
    const success = vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    uploadPublicAttachmentSessionFile.mockResolvedValue({
      uploadId: 'upload-phone-1',
      kind: 'image',
      fileName: 'check.png',
      mimeType: 'image/png',
      sizeBytes: 9,
    })
    const wrapper = await mountPage()
    const input = wrapper.findAll('input[type="file"]')[1]
    const file = new File(['check-body'], 'check.png', { type: 'image/png' })
    Object.defineProperty(input.element, 'files', {
      value: [file],
      configurable: true,
    })

    await input.trigger('change')
    await flushPromises()

    expect(uploadPublicAttachmentSessionFile).toHaveBeenCalledWith(
      'qr-phone-token',
      file,
    )
    expect(wrapper.text()).toContain('check.png')
    expect(wrapper.text()).toContain('已成功上传 1 个附件，请返回终端继续问诊')
    expect(success).toHaveBeenCalledWith(
      '已上传 1 个附件，请返回终端继续问诊',
    )
  })

  it('二维码过期时展示重新检查提示并隐藏上传入口', async () => {
    getPublicAttachmentUploadSession.mockRejectedValue({ apiStatus: 410 })
    const wrapper = await mountPage()

    expect(wrapper.text()).toContain('二维码已过期或在终端被关闭')
    expect(wrapper.text()).toContain('重新检查')
    expect(wrapper.findAll('input[type="file"]')).toHaveLength(0)
  })

  it('缺少二维码凭证时不请求上传接口并提示重新扫码', async () => {
    useRoute.mockReturnValue({ query: {} })
    const wrapper = await mountPage()

    expect(getPublicAttachmentUploadSession).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('二维码缺少上传凭证，请重新扫码')
    expect(wrapper.findAll('input[type="file"]')).toHaveLength(0)
  })
})
