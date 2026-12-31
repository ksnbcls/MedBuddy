import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessage, ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientConsultationView from '../views/patient/PatientConsultationView.vue'
import router from '../router'
import {
  cancelAiConsultation,
  completeAiConsultation,
  createAiConsultation,
  downloadAiConsultationAttachment,
  getAiConsultation,
  listAiConsultationMessages,
  sendAiConsultationMessage,
} from '@/api/aiConsultations'
import {
  createAttachmentUploadSession,
  getAttachmentUploadSession,
  revokeAttachmentUploadSession,
} from '@/api/attachmentUploadSessions'
import { useAuthStore } from '../stores/auth'
import { clearStoredSession, writeStoredSession } from '@/utils/auth'

vi.mock('@/api/aiConsultations', () => ({
  cancelAiConsultation: vi.fn(),
  completeAiConsultation: vi.fn(),
  createAiConsultation: vi.fn(),
  downloadAiConsultationAttachment: vi.fn(),
  getAiConsultation: vi.fn(),
  listAiConsultationMessages: vi.fn(),
  sendAiConsultationMessage: vi.fn(),
}))

vi.mock('@/api/attachmentUploadSessions', () => ({
  createAttachmentUploadSession: vi.fn(),
  getAttachmentUploadSession: vi.fn(),
  revokeAttachmentUploadSession: vi.fn(),
}))

const mountedWrappers = []
let activePinia
let authStore

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function consultation(overrides = {}) {
  return {
    id: 101,
    consultationNo: 'AIC-20260301-ABC001',
    title: '胸痛问诊',
    chiefComplaint: '胸痛两天，活动后加重',
    status: 'ongoing',
    riskLevel: 'moderate',
    lastSequenceNo: 2,
    shouldSuggestEnd: false,
    informationGaps: [],
    startedAt: '2026-03-01T09:00:00',
    endedAt: null,
    createdAt: '2026-03-01T09:00:00',
    updatedAt: '2026-03-01T09:10:00',
    ...overrides,
  }
}

function completedConsultation(overrides = {}) {
  return consultation({
    status: 'completed',
    endedAt: '2026-03-01T09:30:00',
    ...overrides,
  })
}

function cancelledConsultation(overrides = {}) {
  return consultation({
    status: 'cancelled',
    endedAt: '2026-03-01T09:30:00',
    ...overrides,
  })
}

function message(id, sequenceNo, senderType, content, agentName = null) {
  return {
    id,
    consultationId: 101,
    sequenceNo,
    senderType,
    agentName,
    contentType: 'text',
    content,
    attachments: [],
    createdAt: `2026-03-01T09:0${sequenceNo}:00`,
  }
}

function patientMessage(id = 1, sequenceNo = 1, content = '胸痛两天，活动后加重') {
  return message(id, sequenceNo, 'patient', content)
}

function mainMessage(id = 2, sequenceNo = 2, content = '请补充疼痛性质。', agentName = '主诊智能体') {
  return message(id, sequenceNo, 'main_agent', content, agentName)
}

function report(overrides = {}) {
  return {
    id: 901,
    reportNo: 'RPT-AI-20260301-SECRET',
    reportType: 'ai_consultation',
    aiConsultationId: 101,
    title: 'AI 问诊报告 · 胸痛问诊',
    reviewStatus: 'pending_review',
    contentAvailable: false,
    publishedAt: null,
    reviewerComment: null,
    createdAt: '2026-03-01T09:31:00',
    updatedAt: '2026-03-01T09:31:00',
    ...overrides,
  }
}

function messagePage(items, hasMore = false, nextAfterSequenceNo = null) {
  return { items, hasMore, nextAfterSequenceNo }
}

function sendResponse(overrides = {}) {
  return {
    patientMessage: patientMessage(3, 3, '请输入新一轮症状'),
    replyMessage: mainMessage(4, 4, '收到，请继续补充。', '主诊智能体'),
    consultation: consultation({ lastSequenceNo: 4, updatedAt: '2026-03-01T09:20:00' }),
    report: null,
    reportGenerationFailed: false,
    ...overrides,
  }
}

function qrSession(overrides = {}) {
  return {
    id: 301,
    sessionNo: 'AUS-20260301-ABC123',
    token: 'short-lived-qr-token',
    expiresAt: '2026-03-01T09:05:00',
    expiresInSeconds: 300,
    ...overrides,
  }
}

function qrSessionInfo(overrides = {}) {
  const info = {
    ...qrSession(),
    consultationId: 101,
    attachments: [],
    remaining: 5,
    maxFiles: 5,
    maxImageBytes: 10 * 1024 * 1024,
    maxFileBytes: 20 * 1024 * 1024,
    ...overrides,
  }
  delete info.token
  return info
}

function completedResponse(overrides = {}) {
  return {
    ...completedConsultation({ lastSequenceNo: 4 }),
    report: report(),
    reportGenerationFailed: false,
    ...overrides,
  }
}

function failedReportResponse(overrides = {}) {
  return completedResponse({
    report: null,
    reportGenerationFailed: true,
    ...overrides,
  })
}

function storageDump() {
  return Array.from({ length: window.localStorage.length }, (_, index) => {
    const key = window.localStorage.key(index)
    return key ? window.localStorage.getItem(key) : ''
  }).join('')
}

function resetApiMocks() {
  getAiConsultation.mockReset().mockResolvedValue(consultation())
  listAiConsultationMessages.mockReset().mockResolvedValue(messagePage([]))
  createAiConsultation.mockReset().mockResolvedValue(
    consultation({ id: 201, consultationNo: 'AIC-20260301-NEW', title: 'AI 智能问诊' }),
  )
  sendAiConsultationMessage.mockReset().mockResolvedValue(sendResponse())
  createAttachmentUploadSession.mockReset().mockResolvedValue(
    qrSession(),
  )
  getAttachmentUploadSession.mockReset().mockResolvedValue(qrSessionInfo())
  revokeAttachmentUploadSession.mockReset().mockResolvedValue()
  downloadAiConsultationAttachment.mockReset()
  completeAiConsultation.mockReset().mockResolvedValue(completedResponse())
  cancelAiConsultation.mockReset().mockResolvedValue(cancelledConsultation())
}

function establishPatientSession() {
  writeStoredSession({
    version: 2,
    mode: 'api',
    tokenType: 'Bearer',
    token: 'signed-patient-token',
    expiresAt: Date.now() + 3600000,
    user: {
      accountId: 101,
      account: '13800002048',
      name: '张明远',
      role: 'patient',
      patientId: 501,
      doctorId: null,
    },
  })
  const auth = useAuthStore(activePinia)
  auth.restore()
  return auth
}

async function mountView({ queryId = null } = {}) {
  await router.replace({
    name: 'consultation',
    query: queryId ? { consultationId: String(queryId) } : {},
  })
  const wrapper = mount(PatientConsultationView, {
    global: {
      plugins: [activePinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  mountedWrappers.push(wrapper)
  await flushPromises()
  return wrapper
}

function quickChip(wrapper) {
  return wrapper.find('.welcome__chips .quick-chip, .composer__chips .quick-chip')
}

function messageContents(wrapper) {
  return wrapper.findAll('.message-list .msg__content').map((item) => item.text())
}

function successSpy() {
  return vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
}

function warningSpy() {
  return vi.spyOn(ElMessage, 'warning').mockImplementation(() => {})
}

beforeEach(async () => {
  window.localStorage.clear()
  clearStoredSession()
  resetApiMocks()

  activePinia = createPinia()
  setActivePinia(activePinia)
  authStore = establishPatientSession()
  await router.replace({ name: 'consultation', query: {} })
})

afterEach(() => {
  while (mountedWrappers.length) mountedWrappers.pop().unmount()
  vi.useRealTimers()
  vi.restoreAllMocks()
  clearStoredSession()
  window.localStorage.clear()
  delete window.SpeechRecognition
  delete window.webkitSpeechRecognition
})

describe('患者端 AI 问诊真实 API', () => {
  it('问诊未开始时只显示中间主页面，并提示请输入症状', async () => {
    const wrapper = await mountView()

    expect(wrapper.text()).toContain('请输入您的症状')
    expect(wrapper.find('.consult-side').exists()).toBe(false)
    expect(wrapper.find('.history-card').exists()).toBe(false)
    expect(wrapper.find('.report-panel').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('风险等级')
    expect(wrapper.text()).not.toContain('我的问诊')
    expect(wrapper.text()).not.toContain('报告状态')
    expect(getAiConsultation).not.toHaveBeenCalled()
    expect(wrapper.findAll('.composer__voice-button')).toHaveLength(1)
    expect(wrapper.find('.composer__voice').exists()).toBe(false)
    expect(wrapper.find('.composer__field .composer__voice-button').exists()).toBe(true)
    expect(wrapper.find('.composer__row > .composer__voice-button').exists()).toBe(false)
    expect(wrapper.find('.composer__voice-button').text()).toBe('')
    expect(wrapper.find('.composer__voice-button').attributes('title')).toContain('语音')
    expect(wrapper.find('.composer__tools .composer__attach').exists()).toBe(true)
    expect(wrapper.find('.composer__row .composer__attach').exists()).toBe(false)
    expect(wrapper.find('.composer__text-label').exists()).toBe(false)
  })

  it('通过 URL 加载问诊和消息，过滤内部消息，不展示右侧信息', async () => {
    getAiConsultation.mockResolvedValue(consultation({ lastSequenceNo: 5 }))
    listAiConsultationMessages
      .mockResolvedValueOnce(
        messagePage(
          [
            patientMessage(1, 1, '第一条消息'),
            mainMessage(2, 2, '第二条消息'),
            message(3, 3, 'system', '内部消息不应展示'),
          ],
          true,
          2,
        ),
      )
      .mockResolvedValueOnce(
        messagePage([
          patientMessage(4, 4, '第三条消息'),
          mainMessage(5, 5, '第四条消息'),
        ]),
      )
    const wrapper = await mountView({ queryId: 101 })

    expect(listAiConsultationMessages).toHaveBeenNthCalledWith(1, 101, {
      afterSequenceNo: 0,
      limit: 200,
    })
    expect(listAiConsultationMessages).toHaveBeenNthCalledWith(2, 101, {
      afterSequenceNo: 2,
      limit: 200,
    })
    expect(messageContents(wrapper)).toEqual([
      '第一条消息',
      '第二条消息',
      '第三条消息',
      '第四条消息',
    ])
    expect(wrapper.text()).not.toContain('内部消息不应展示')
    expect(wrapper.text()).not.toContain('AIC-20260301-ABC001')
    expect(wrapper.text()).toContain('问诊开始于 2026-03-01 09:00')
  })

  it('专科 Agent 名称按前端中文名称展示', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([
        patientMessage(),
        mainMessage(2, 2, '请补充胸痛特点。', 'cardiology_agent'),
      ]),
    )
    const wrapper = await mountView({ queryId: 101 })

    expect(wrapper.text()).toContain('心血管智能体')
    expect(wrapper.text()).not.toContain('cardiology_agent')
    expect(wrapper.text()).toContain('AI 主智能体')
  })

  it('问诊不存在时显示错误，不展示其他患者数据', async () => {
    getAiConsultation.mockRejectedValue({
      apiStatus: 404,
      message: 'AI consultation was not found',
    })
    const wrapper = await mountView({ queryId: 999 })

    expect(getAiConsultation).toHaveBeenCalledWith(999)
    expect(listAiConsultationMessages).not.toHaveBeenCalled()
    expect(wrapper.find('.selection-error').text()).toContain('问诊不存在，或当前账号无权访问')
    expect(wrapper.findAll('.msg')).toHaveLength(0)
  })

  it('未选择问诊时发送第一条消息会先创建问诊，再发送', async () => {
    const created = consultation({
      id: 201,
      consultationNo: 'AIC-20260301-NEW',
      title: 'AI 智能问诊',
      chiefComplaint: '最近两周反复胸闷、气短，活动后更明显。',
      lastSequenceNo: 0,
    })
    createAiConsultation.mockResolvedValue(created)
    getAiConsultation.mockResolvedValue(created)
    listAiConsultationMessages.mockResolvedValue(messagePage([]))
    sendAiConsultationMessage.mockResolvedValue(
      sendResponse({ consultation: consultation({ id: 201, lastSequenceNo: 2 }) }),
    )
    const wrapper = await mountView()

    await quickChip(wrapper).trigger('click')
    await flushPromises()

    expect(createAiConsultation).toHaveBeenCalledWith({
      title: 'AI 智能问诊',
      chiefComplaint: '最近两周反复胸闷、气短，活动后更明显。',
    })
    expect(sendAiConsultationMessage).toHaveBeenCalledWith(201, {
      content: '最近两周反复胸闷、气短，活动后更明显。',
      baseSequenceNo: 0,
      clientMessageId: expect.stringMatching(
        /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
      ),
    })
    expect(wrapper.find('.composer__input').element.value).toBe('')
  })

  it('发送消息成功后更新聊天记录，不调用已移除的历史列表接口', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.composer__input').setValue('最近胸闷更明显')
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(sendAiConsultationMessage).toHaveBeenCalledWith(101, {
      content: '最近胸闷更明显',
      baseSequenceNo: 2,
      clientMessageId: expect.stringMatching(
        /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
      ),
    })
    expect(wrapper.find('.composer__input').element.value).toBe('')
    expect(wrapper.text()).toContain('请输入新一轮症状')
    expect(wrapper.text()).toContain('收到，请继续补充。')
  })

  it('发送失败保留输入，重试复用 clientMessageId', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    sendAiConsultationMessage
      .mockRejectedValueOnce({
        apiStatus: 503,
        message: 'AI service is temporarily unavailable',
      })
      .mockResolvedValueOnce(sendResponse())
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.composer__input').setValue('请不要丢失这段输入')
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(wrapper.find('.send-error').text()).toContain('AI 问诊服务暂时不可用')
    expect(wrapper.find('.composer__input').element.value).toBe('请不要丢失这段输入')
    expect(wrapper.findAll('.msg--patient')).toHaveLength(1)

    const firstClientId = sendAiConsultationMessage.mock.calls[0][1].clientMessageId
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(sendAiConsultationMessage).toHaveBeenCalledTimes(2)
    expect(sendAiConsultationMessage.mock.calls[1][1].clientMessageId).toBe(firstClientId)
    expect(wrapper.find('.composer__input').element.value).toBe('')
  })

  it('后端自动结束问诊后禁止继续发送，不显示右侧报告区域', async () => {
    successSpy()
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    sendAiConsultationMessage.mockResolvedValue(
      sendResponse({
        consultation: completedConsultation({ lastSequenceNo: 4 }),
        report: report(),
        reportGenerationFailed: false,
      }),
    )
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.composer__input').setValue('补充最后一条信息')
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('已完成')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
    expect(completeAiConsultation).not.toHaveBeenCalled()
    expect(wrapper.find('.report-panel').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('报告状态')
  })

  it('结束问诊位于输入区右下方，确认后更新状态并隐藏操作按钮', async () => {
    const success = successSpy()
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    getAiConsultation.mockResolvedValue(consultation({ shouldSuggestEnd: true }))
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    completeAiConsultation.mockResolvedValue(completedResponse())
    const wrapper = await mountView({ queryId: 101 })

    expect(wrapper.find('.chat-head .end-consult-btn').exists()).toBe(false)
    expect(wrapper.find('.composer__actions .end-consult-btn').exists()).toBe(true)
    expect(wrapper.find('.composer__actions .cancel-consult-btn').exists()).toBe(true)

    await wrapper.find('.end-consult-btn').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledTimes(1)
    expect(completeAiConsultation).toHaveBeenCalledWith(101, {
      allowIncomplete: false,
    })
    expect(success).toHaveBeenCalledWith('问诊已结束，报告已生成，等待医生审核')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.end-consult-btn').exists()).toBe(false)
    expect(wrapper.find('.cancel-consult-btn').exists()).toBe(false)
  })

  it('信息不完整时允许提前结束，确认信息保留缺口', async () => {
    successSpy()
    let confirmMessage = ''
    const confirm = vi
      .spyOn(ElMessageBox, 'confirm')
      .mockImplementation((message) => {
        confirmMessage = message
        return Promise.resolve('confirm')
      })
    getAiConsultation.mockResolvedValue(
      consultation({
        shouldSuggestEnd: false,
        informationGaps: ['症状特点', '相关既往史'],
      }),
    )
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    completeAiConsultation.mockResolvedValue(
      completedResponse({
        shouldSuggestEnd: false,
        informationGaps: ['症状特点', '相关既往史'],
      }),
    )
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.end-consult-btn').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledTimes(1)
    expect(confirmMessage).toContain('仍需补充：症状特点、相关既往史')
    expect(completeAiConsultation).toHaveBeenCalledWith(101, {
      allowIncomplete: true,
    })
    expect(wrapper.find('.gap-panel').exists()).toBe(false)
  })

  it('结束问诊返回 409 时提示信息不完整并保持进行中', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    completeAiConsultation.mockRejectedValue({
      apiStatus: 409,
      message: 'Consultation still requires more information before completion',
    })
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.end-consult-btn').trigger('click')
    await flushPromises()

    expect(wrapper.find('.action-error').text()).toContain('信息尚不完整')
    expect(wrapper.find('.end-consult-btn').exists()).toBe(true)
    expect(wrapper.text()).toContain('进行中')
  })

  it('取消问诊后更新状态并禁止继续发送', async () => {
    const success = successSpy()
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    cancelAiConsultation.mockResolvedValue(cancelledConsultation())
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.cancel-consult-btn').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledTimes(1)
    expect(cancelAiConsultation).toHaveBeenCalledWith(101)
    expect(success).toHaveBeenCalledWith('问诊已取消，未生成报告')
    expect(wrapper.text()).toContain('已取消')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.end-consult-btn').exists()).toBe(false)
    expect(wrapper.find('.cancel-consult-btn').exists()).toBe(false)
  })

  it('点击手机扫码上传后展示二维码，轮询接收手机附件并可用自动内容发送', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    const uploaded = {
      uploadId: 'upload-qr-1',
      kind: 'file',
      fileName: 'report.pdf',
      mimeType: 'application/pdf',
      sizeBytes: 12,
    }
    getAttachmentUploadSession.mockResolvedValue(
      qrSessionInfo({
        attachments: [uploaded],
        remaining: 4,
      }),
    )
    const sentFile = {
      ...patientMessage(3, 3, '已发送文件：report.pdf'),
      contentType: 'file',
      attachments: [
        {
          id: 901,
          kind: 'file',
          fileName: 'report.pdf',
          mimeType: 'application/pdf',
          sizeBytes: 12,
        },
      ],
    }
    sendAiConsultationMessage.mockResolvedValue(
      sendResponse({ patientMessage: sentFile }),
    )
    const wrapper = await mountView({ queryId: 101 })
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })

    await wrapper.find('.composer__attach').trigger('click')
    await flushPromises()

    expect(createAttachmentUploadSession).toHaveBeenCalledWith({
      consultationId: 101,
    })
    expect(
      wrapper.find('.qr-upload-dialog__code svg path').exists(),
    ).toBe(true)
    expect(wrapper.find('.composer__file-input').exists()).toBe(false)
    expect(wrapper.find('.composer__attachment').text()).toContain('report.pdf')

    await wrapper.find('.el-dialog__footer .el-button').trigger('click')
    await flushPromises()
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(sendAiConsultationMessage).toHaveBeenCalledWith(101, {
      content: '已发送文件：report.pdf',
      baseSequenceNo: 2,
      clientMessageId: expect.any(String),
      attachmentUploadIds: ['upload-qr-1'],
    })
    expect(wrapper.find('.composer__attachment').exists()).toBe(false)
    expect(wrapper.text()).toContain('已发送文件：report.pdf')
  })

  it('扫码上传会话关闭时会撤销二维码，手机上未完成的上传不能再继续', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.composer__attach').trigger('click')
    await flushPromises()
    expect(createAttachmentUploadSession).toHaveBeenCalledTimes(1)

    await wrapper.find('.el-dialog__footer .el-button').trigger('click')
    await flushPromises()

    expect(revokeAttachmentUploadSession).toHaveBeenCalledWith(301)
  })

  it('报告生成失败时提示联系医护人员，不再提供右侧报告重试入口', async () => {
    const warning = warningSpy()
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    completeAiConsultation.mockResolvedValue(failedReportResponse())
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.end-consult-btn').trigger('click')
    await flushPromises()

    expect(warning).toHaveBeenCalledWith('问诊已提前结束，但报告生成失败，请联系医护工作人员')
    expect(wrapper.find('.report-retry-btn').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('报告生成失败')
  })

  it('语音输入识别结果会填入问诊输入框', async () => {
    let recognitionInstance = null
    class FakeSpeechRecognition {
      constructor() {
        recognitionInstance = this
        this.lang = ''
        this.interimResults = false
        this.continuous = false
      }

      start() {
        this.onstart?.()
      }

      stop() {
        this.onend?.()
      }
    }
    window.SpeechRecognition = FakeSpeechRecognition
    const wrapper = await mountView()

    expect(wrapper.find('.composer__voice-button').attributes('title')).toBe('语音输入')
    await wrapper.find('.composer__voice-button').trigger('click')
    await flushPromises()
    expect(recognitionInstance).toBeTruthy()
    expect(wrapper.find('.composer__voice-button').attributes('aria-pressed')).toBe('true')

    recognitionInstance.onresult({
      resultIndex: 0,
      results: [{ 0: { transcript: '最近头晕乏力三天' }, isFinal: true }],
    })
    await flushPromises()

    expect(wrapper.find('.composer__input').element.value).toBe('最近头晕乏力三天')
  })

  it('语音识别失败时使用即时提示并恢复原输入', async () => {
    const warning = warningSpy()
    let recognitionInstance = null
    class FakeSpeechRecognition {
      constructor() {
        recognitionInstance = this
        this.lang = ''
        this.interimResults = false
        this.continuous = false
      }

      start() {
        this.onstart?.()
      }

      stop() {
        this.onend?.()
      }

      abort() {
        this.onend?.()
      }
    }
    window.SpeechRecognition = FakeSpeechRecognition
    const wrapper = await mountView()
    await wrapper.find('.composer__input').setValue('已有内容')
    await wrapper.find('.composer__voice-button').trigger('click')
    await flushPromises()

    recognitionInstance.onresult({
      resultIndex: 0,
      results: [{ 0: { transcript: '测试语音' }, isFinal: false }],
    })
    await flushPromises()
    expect(wrapper.find('.composer__input').element.value).toBe('已有内容 测试语音')

    recognitionInstance.onerror({ error: 'network' })
    await flushPromises()

    expect(warning).toHaveBeenCalledWith('语音输入暂不可用，请使用文字输入')
    expect(wrapper.find('.composer__voice-button').attributes('aria-pressed')).toBe('false')
    expect(wrapper.find('.composer__input').element.value).toBe('已有内容')
    expect(wrapper.find('.composer__voice-error').exists()).toBe(false)
  })

  it('问诊消息不写入 localStorage，退出登录后清理页面数据', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(1, 1, '不应持久化的问诊消息'), mainMessage()]),
    )
    const wrapper = await mountView({ queryId: 101 })

    expect(storageDump()).not.toContain('不应持久化的问诊消息')
    expect(wrapper.text()).toContain('不应持久化的问诊消息')

    authStore.logout()
    await flushPromises()

    expect(wrapper.text()).not.toContain('不应持久化的问诊消息')
  })
})
