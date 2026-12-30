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
  listAiConsultations,
  sendAiConsultationMessage,
  uploadAiConsultationAttachment,
} from '@/api/aiConsultations'
import { listPatientReports } from '@/api/patientReports'
import { useAuthStore } from '../stores/auth'
import { clearStoredSession, writeStoredSession } from '@/utils/auth'

vi.mock('@/api/aiConsultations', () => ({
  cancelAiConsultation: vi.fn(),
  completeAiConsultation: vi.fn(),
  createAiConsultation: vi.fn(),
  downloadAiConsultationAttachment: vi.fn(),
  getAiConsultation: vi.fn(),
  listAiConsultationMessages: vi.fn(),
  listAiConsultations: vi.fn(),
  sendAiConsultationMessage: vi.fn(),
  uploadAiConsultationAttachment: vi.fn(),
}))

vi.mock('@/api/patientReports', () => ({
  listPatientReports: vi.fn(),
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

function listResponse(items = [consultation()], overrides = {}) {
  return {
    items,
    page: 1,
    pageSize: 5,
    total: items.length,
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
  listAiConsultations.mockReset().mockResolvedValue(listResponse())
  getAiConsultation.mockReset().mockResolvedValue(consultation())
  listAiConsultationMessages
    .mockReset()
    .mockResolvedValue(messagePage([]))
  createAiConsultation.mockReset().mockResolvedValue(
    consultation({ id: 201, consultationNo: 'AIC-20260301-NEW', title: 'AI 智能问诊' }),
  )
  sendAiConsultationMessage.mockReset().mockResolvedValue(sendResponse())
  uploadAiConsultationAttachment.mockReset()
  downloadAiConsultationAttachment.mockReset()
  completeAiConsultation.mockReset().mockResolvedValue(completedResponse())
  cancelAiConsultation.mockReset().mockResolvedValue(cancelledConsultation())
  listPatientReports.mockReset().mockResolvedValue({
    items: [],
    page: 1,
    pageSize: 100,
    total: 0,
  })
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

function consultationItems(wrapper) {
  return wrapper.findAll('.consultation-item')
}

function quickChip(wrapper) {
  return wrapper.find('.welcome__chips .quick-chip, .composer__chips .quick-chip')
}

function reportStatusText(wrapper) {
  return wrapper.find('.report-status')?.text() || ''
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
  vi.restoreAllMocks()
  clearStoredSession()
  window.localStorage.clear()
})

describe('患者端 AI 问诊真实 API', () => {
  it('加载当前患者问诊列表并展示标题、编号、状态和创建时间', async () => {
    const wrapper = await mountView()

    expect(listAiConsultations).toHaveBeenCalledWith({ page: 1, pageSize: 5 })
    expect(consultationItems(wrapper)).toHaveLength(1)
    expect(wrapper.text()).toContain('胸痛问诊')
    expect(wrapper.text()).toContain('AIC-20260301-ABC001')
    expect(wrapper.text()).toContain('进行中')
    expect(wrapper.text()).toContain('2026-03-01 09:00:00')
    expect(wrapper.text()).toContain('我的问诊')
    expect(wrapper.text()).toContain('真实 API')
    expect(wrapper.text()).not.toContain('Mock 预览')
    expect(getAiConsultation).not.toHaveBeenCalled()
  })

  it('空列表展示空状态', async () => {
    listAiConsultations.mockResolvedValue({
      items: [],
      page: 1,
      pageSize: 5,
      total: 0,
    })
    const wrapper = await mountView()

    expect(wrapper.text()).toContain('暂无问诊记录')
    expect(consultationItems(wrapper)).toHaveLength(0)
  })

  it('列表请求失败显示错误且不回退 Mock', async () => {
    listAiConsultations.mockRejectedValue({
      apiStatus: 503,
      message: 'AI consultation persistence is unavailable',
    })
    const wrapper = await mountView()

    expect(wrapper.find('.list-error').text()).toContain('AI 问诊服务暂时不可用')
    expect(consultationItems(wrapper)).toHaveLength(0)
    expect(wrapper.text()).not.toContain('Mock 预览')
    expect(wrapper.text()).not.toContain('心血管智能体')
  })

  it.each([
    [401, '登录状态已失效，请重新登录'],
    [403, '当前账号没有患者问诊权限'],
  ])('列表 HTTP %s 按患者问诊权限错误展示', async (status, expected) => {
    listAiConsultations.mockRejectedValue({ apiStatus: status })
    const wrapper = await mountView()

    expect(wrapper.find('.list-error').text()).toContain(expected)
    expect(consultationItems(wrapper)).toHaveLength(0)
  })

  it('点击刷新重新从后端获取列表', async () => {
    const wrapper = await mountView()
    expect(listAiConsultations).toHaveBeenCalledTimes(1)

    const refreshButton = wrapper
      .find('.history-head')
      .findAll('button')
      .find((button) => button.text() === '刷新')
    await refreshButton.trigger('click')
    await flushPromises()

    expect(listAiConsultations).toHaveBeenCalledTimes(2)
  })

  it('按后端分页参数加载下一页', async () => {
    listAiConsultations
      .mockResolvedValueOnce(
        listResponse([consultation()], { total: 6 }),
      )
      .mockResolvedValueOnce(
        listResponse(
          [consultation({ id: 102, consultationNo: 'AIC-20260301-P2', title: '第二页问诊' })],
          { page: 2, total: 6 },
        ),
      )
    const wrapper = await mountView()

    const secondPage = wrapper
      .findAll('.el-pager li')
      .find((item) => item.text() === '2')
    expect(secondPage).toBeTruthy()
    await secondPage.trigger('click')
    await flushPromises()

    expect(listAiConsultations).toHaveBeenLastCalledWith({ page: 2, pageSize: 5 })
    expect(wrapper.text()).toContain('第二页问诊')
  })

  it('点击列表记录进入详情、更新 URL 并加载历史消息', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    const wrapper = await mountView()

    await consultationItems(wrapper)[0].trigger('click')
    await flushPromises()
    await vi.waitFor(() => {
      expect(router.currentRoute.value.query.consultationId).toBe('101')
    })

    expect(getAiConsultation).toHaveBeenCalledWith(101)
    expect(listAiConsultationMessages).toHaveBeenCalledWith(101, {
      afterSequenceNo: 0,
      limit: 200,
    })
    expect(wrapper.text()).toContain('胸痛问诊')
    expect(wrapper.text()).toContain('患者')
    expect(wrapper.text()).toContain('AI 主智能体')
    expect(wrapper.find('.consultation-item--active').exists()).toBe(true)
  })

  it('历史消息按后端返回顺序展示并加载多个游标页，不展示内部消息', async () => {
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

  it('修改 URL 为其他问诊 ID 时使用 Token 请求并展示 404，不展示其他患者数据', async () => {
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

  it('创建问诊成功后进入详情、更新 URL 并刷新列表', async () => {
    const created = consultation({
      id: 201,
      consultationNo: 'AIC-20260301-NEW',
      title: 'AI 智能问诊',
      chiefComplaint: null,
      lastSequenceNo: 0,
    })
    createAiConsultation.mockResolvedValue(created)
    getAiConsultation.mockResolvedValue(created)
    listAiConsultations
      .mockResolvedValueOnce(listResponse())
      .mockResolvedValueOnce(listResponse([consultation(), created]))
    const wrapper = await mountView()

    await wrapper.find('.new-consultation-btn').trigger('click')
    await flushPromises()
    await vi.waitFor(() => {
      expect(router.currentRoute.value.query.consultationId).toBe('201')
    })

    expect(createAiConsultation).toHaveBeenCalledWith({ title: 'AI 智能问诊' })
    const createdPayload = createAiConsultation.mock.calls[0][0]
    expect(createdPayload).not.toHaveProperty('patientId')
    expect(listAiConsultations).toHaveBeenCalledTimes(2)
    expect(getAiConsultation).toHaveBeenCalledWith(201)
    expect(consultationItems(wrapper)).toHaveLength(2)
    expect(wrapper.text()).toContain('AIC-20260301-NEW')
  })

  it('创建问诊失败显示明确错误且不伪造问诊 ID', async () => {
    createAiConsultation.mockRejectedValue({
      apiStatus: 503,
      message: 'AI consultation persistence is unavailable',
    })
    const wrapper = await mountView()

    await wrapper.find('.new-consultation-btn').trigger('click')
    await flushPromises()

    expect(createAiConsultation).toHaveBeenCalledTimes(1)
    expect(wrapper.find('.composer__error').text()).toContain('AI 问诊服务暂时不可用')
    expect(router.currentRoute.value.query.consultationId).toBeUndefined()
    expect(getAiConsultation).not.toHaveBeenCalled()
  })

  it('创建期间的重复点击只调用一次创建接口', async () => {
    let resolveCreate
    createAiConsultation.mockReturnValue(
      new Promise((resolve) => {
        resolveCreate = resolve
      }),
    )
    const wrapper = await mountView()
    const button = wrapper.find('.new-consultation-btn')

    await button.trigger('click')
    await flushPromises()
    expect(button.attributes('disabled')).toBeDefined()
    await button.trigger('click')
    await flushPromises()
    expect(createAiConsultation).toHaveBeenCalledTimes(1)

    resolveCreate(
      consultation({ id: 201, consultationNo: 'AIC-20260301-NEW', title: 'AI 智能问诊' }),
    )
    await flushPromises()
  })

  it('未选择问诊时发送第一条消息会先创建问诊，再携带 baseSequenceNo 发送', async () => {
    const created = consultation({
      id: 201,
      consultationNo: 'AIC-20260301-NEW',
      title: 'AI 智能问诊',
      chiefComplaint: '最近两周反复胸闷、气短，活动后更明显。',
      lastSequenceNo: 0,
    })
    createAiConsultation.mockResolvedValue(created)
    getAiConsultation.mockResolvedValue(created)
    listAiConsultations
      .mockResolvedValueOnce(listResponse())
      .mockResolvedValueOnce(listResponse([created]))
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

  it('发送消息成功后使用后端返回的消息更新聊天记录', async () => {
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
    expect(wrapper.text()).toContain('AI 主智能体')
  })

  it('发送失败保留尚未成功发送的输入，重试复用 clientMessageId', async () => {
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

  it('发送期间禁用按钮，重复点击不会发出第二个请求', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    let resolveSend
    sendAiConsultationMessage.mockReturnValue(
      new Promise((resolve) => {
        resolveSend = resolve
      }),
    )
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.composer__input').setValue('重复点击测试')
    const sendButton = wrapper.find('.composer__send')
    await sendButton.trigger('click')
    await flushPromises()
    expect(sendButton.attributes('disabled')).toBeDefined()
    expect(wrapper.findAll('.msg')).toHaveLength(2)

    await sendButton.trigger('click')
    await flushPromises()
    expect(sendAiConsultationMessage).toHaveBeenCalledTimes(1)

    resolveSend(sendResponse())
    await flushPromises()
  })

  it('后端在发送消息时自动结束问诊，页面显示报告状态并禁止继续发送', async () => {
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

    expect(reportStatusText(wrapper)).toBe('待医生审核')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
    expect(completeAiConsultation).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('已完成')
  })

  it('结束问诊前确认，成功后更新状态、报告和列表并禁止继续发送', async () => {
    const success = successSpy()
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    getAiConsultation.mockResolvedValue(consultation({ shouldSuggestEnd: true }))
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    completeAiConsultation.mockResolvedValue(completedResponse())
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.end-consult-btn').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledTimes(1)
    expect(completeAiConsultation).toHaveBeenCalledWith(101, {
      allowIncomplete: false,
    })
    expect(success).toHaveBeenCalledWith('问诊已结束，报告已生成，等待医生审核')
    expect(reportStatusText(wrapper)).toBe('待医生审核')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.end-consult-btn').exists()).toBe(false)
    expect(wrapper.find('.cancel-consult-btn').exists()).toBe(false)
  })

  it('信息不完整时展示待补充项，并允许患者提前结束且保留信息缺口', async () => {
    const success = successSpy()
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

    expect(wrapper.find('.gap-panel').text()).toContain('结束前待补充')
    expect(wrapper.find('.gap-panel').text()).toContain('症状特点')

    await wrapper.find('.end-consult-btn').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledTimes(1)
    expect(confirmMessage).toContain('仍需补充：症状特点、相关既往史')
    expect(completeAiConsultation).toHaveBeenCalledWith(101, {
      allowIncomplete: true,
    })
    expect(success).toHaveBeenCalledWith(
      '问诊已提前结束，报告已生成并保留信息缺口，等待医生审核',
    )
    expect(reportStatusText(wrapper)).toBe('待医生审核')
    expect(wrapper.find('.gap-panel').text()).toContain('结束时信息缺口')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
  })

  it('结束问诊返回 409 时提示信息不完整，保持进行中状态', async () => {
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

  it('上传文件后可用自动生成的内容发送，成功后清空待发送附件', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    uploadAiConsultationAttachment.mockResolvedValue({
      uploadId: 'upload-file-1',
      kind: 'file',
      fileName: 'report.pdf',
      mimeType: 'application/pdf',
      sizeBytes: 12,
    })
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
    const file = new File(['report-body'], 'report.pdf', {
      type: 'application/pdf',
    })
    const input = wrapper.find('.composer__file-input')
    Object.defineProperty(input.element, 'files', {
      value: [file],
      configurable: true,
    })

    await input.trigger('change')
    await flushPromises()

    expect(uploadAiConsultationAttachment).toHaveBeenCalledWith(file)
    expect(wrapper.find('.composer__attachment').text()).toContain('report.pdf')
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(sendAiConsultationMessage).toHaveBeenCalledWith(101, {
      content: '已发送文件：report.pdf',
      baseSequenceNo: 2,
      clientMessageId: expect.any(String),
      attachmentUploadIds: ['upload-file-1'],
    })
    expect(wrapper.find('.composer__attachment').exists()).toBe(false)
    expect(wrapper.text()).toContain('已发送文件：report.pdf')
  })

  it('发送消息返回 422 时保留输入并提示校验失败', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    sendAiConsultationMessage.mockRejectedValue({
      apiStatus: 422,
      message: 'Request validation failed',
    })
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.composer__input').setValue('不符合校验的输入')
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(wrapper.find('.send-error').text()).toContain('请求参数或消息内容不符合后端校验要求')
    expect(wrapper.find('.composer__input').element.value).toBe('不符合校验的输入')
  })

  it('重复点击结束问诊只发起一次请求', async () => {
    let resolveConfirm
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockReturnValue(
      new Promise((resolve) => {
        resolveConfirm = resolve
      }),
    )
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    const wrapper = await mountView({ queryId: 101 })
    const button = wrapper.find('.end-consult-btn')

    await button.trigger('click')
    await flushPromises()
    expect(button.attributes('disabled')).toBeDefined()
    await button.trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledTimes(1)
    resolveConfirm('confirm')
    await flushPromises()
    expect(completeAiConsultation).toHaveBeenCalledTimes(1)
  })

  it('报告生成失败时明确提示，并可复用结束接口重试生成报告', async () => {
    const warning = warningSpy()
    const success = successSpy()
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    completeAiConsultation
      .mockResolvedValueOnce(failedReportResponse())
      .mockResolvedValueOnce(completedResponse())
    const wrapper = await mountView({ queryId: 101 })

    await wrapper.find('.end-consult-btn').trigger('click')
    await flushPromises()

    expect(warning).toHaveBeenCalledWith('问诊已提前结束，但报告生成失败，请重试生成报告')
    expect(reportStatusText(wrapper)).toBe('报告生成失败')
    expect(completeAiConsultation).toHaveBeenNthCalledWith(1, 101, {
      allowIncomplete: true,
    })
    const retryButton = wrapper.find('.report-retry-btn')
    expect(retryButton.exists()).toBe(true)

    await retryButton.trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledTimes(2)
    expect(completeAiConsultation).toHaveBeenCalledTimes(2)
    expect(completeAiConsultation).toHaveBeenNthCalledWith(2, 101, {
      allowIncomplete: true,
    })
    expect(success).toHaveBeenCalledWith('报告已生成，等待医生审核')
    expect(reportStatusText(wrapper)).toBe('待医生审核')
    expect(wrapper.find('.report-retry-btn').exists()).toBe(false)
  })

  it('取消问诊后更新真实状态、不生成报告并禁止继续发送', async () => {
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
    expect(reportStatusText(wrapper)).toBe('已取消，不生成报告')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.end-consult-btn').exists()).toBe(false)
    expect(wrapper.find('.cancel-consult-btn').exists()).toBe(false)
  })

  it('已完成问诊从报告列表恢复报告状态，不展示报告正文', async () => {
    getAiConsultation.mockResolvedValue(completedConsultation())
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(), mainMessage()]),
    )
    listPatientReports.mockResolvedValue({
      items: [{ ...report(), content: { summary: 'SECRET_REPORT_BODY' } }],
      page: 1,
      pageSize: 100,
      total: 1,
    })
    const wrapper = await mountView({ queryId: 101 })

    expect(listPatientReports).toHaveBeenCalledWith({ page: 1, pageSize: 100 })
    expect(reportStatusText(wrapper)).toBe('待医生审核')
    expect(wrapper.text()).not.toContain('SECRET_REPORT_BODY')
    expect(storageDump()).not.toContain('SECRET_REPORT_BODY')
    expect(wrapper.find('.composer__input').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.composer__send').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.end-consult-btn').exists()).toBe(false)
  })

  it('问诊消息和报告正文不写入 localStorage，退出登录清理页面数据', async () => {
    listAiConsultationMessages.mockResolvedValue(
      messagePage([patientMessage(1, 1, '不应持久化的问诊消息'), mainMessage()]),
    )
    const wrapper = await mountView({ queryId: 101 })

    expect(storageDump()).not.toContain('不应持久化的问诊消息')
    expect(window.localStorage.getItem('medbuddy:report-store-v3')).toBeNull()
    expect(wrapper.text()).toContain('不应持久化的问诊消息')

    authStore.logout()
    await flushPromises()

    expect(wrapper.text()).not.toContain('不应持久化的问诊消息')
    expect(consultationItems(wrapper)).toHaveLength(0)
  })
})
