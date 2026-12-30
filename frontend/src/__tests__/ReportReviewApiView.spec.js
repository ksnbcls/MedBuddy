import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessage, ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import ReportReviewView from '../views/doctor/ReportReviewView.vue'
import {
  approveDoctorReport,
  getDoctorReportDetail,
  getPendingDoctorReports,
  returnDoctorReport,
} from '@/api/doctorReports'
import { useAuthStore } from '../stores/auth'
import { useReportsStore } from '../stores/reports'
import { clearStoredSession, writeStoredSession } from '@/utils/auth'

vi.mock('@/api/doctorReports', () => ({
  getPendingDoctorReports: vi.fn(),
  getDoctorReportDetail: vi.fn(),
  downloadDoctorReportAttachment: vi.fn(),
  approveDoctorReport: vi.fn(),
  returnDoctorReport: vi.fn(),
}))

const mountedWrappers = []

function pendingItem(overrides = {}) {
  return {
    id: 101,
    reportNo: 'R20260301001',
    reportType: 'ai_consultation',
    aiConsultationId: 301,
    title: '胸痛 AI 问诊报告',
    patientId: 501,
    patientName: '张明远',
    reviewStatus: 'pending_review',
    reviewerDoctorId: 202,
    preferredReviewerDoctorId: 202,
    reviewTask: {
      id: 701,
      doctorId: 202,
      status: 'pending_accept',
      outcome: null,
      reason: null,
      createdAt: '2026-03-01T09:00:00',
      acceptedAt: null,
      completedAt: null,
      closedAt: null,
    },
    createdAt: '2026-03-01T09:00:00',
    updatedAt: '2026-03-01T09:00:00',
    ...overrides,
  }
}

function listResponse(overrides = {}) {
  return {
    items: [pendingItem()],
    page: 1,
    pageSize: 8,
    total: 1,
    ...overrides,
  }
}

function reportDetail(overrides = {}) {
  return {
    ...pendingItem(),
    reviewerComment: null,
    publishedAt: null,
    content: {
      summary: '胸痛两天，需排除心血管急症。',
      sections: [
        {
          key: 'symptoms',
          title: '症状分析',
          items: ['胸痛持续两天', '活动后加重'],
        },
      ],
      advice: ['尽快完成心电图和心肌酶检查'],
      conclusion: '建议尽快线下就诊，完善心脏相关检查。',
      followUp: ['根据检查结果复诊'],
      informationGaps: ['尚缺少既往病史'],
      riskLevel: 'high',
      recommendedDepartment: '心血管内科',
      disclaimer: '本报告由 AI 辅助生成，仅供健康咨询参考。',
    },
    patient: {
      id: 501,
      patientNo: 'P20260001',
      realName: '张明远',
      gender: '男',
      birthDate: '1990-01-01',
    },
    consultation: {
      id: 301,
      consultationNo: 'C20260301001',
      title: '胸痛问诊',
      chiefComplaint: '胸痛两天，活动后加重',
      status: 'ongoing',
      riskLevel: 'high',
      startedAt: '2026-03-01T09:00:00',
      endedAt: '2026-03-01T09:20:00',
    },
    messages: [
      {
        id: 1,
        consultationId: 301,
        sequenceNo: 1,
        senderType: 'patient',
        agentName: null,
        contentType: 'text',
        content: '胸痛两天，活动后加重',
        createdAt: '2026-03-01T09:01:00',
      },
      {
        id: 2,
        consultationId: 301,
        sequenceNo: 2,
        senderType: 'main_agent',
        agentName: '主诊智能体',
        contentType: 'text',
        content: '请补充疼痛性质和持续时间。',
        createdAt: '2026-03-01T09:02:00',
      },
      {
        id: 3,
        consultationId: 301,
        sequenceNo: 3,
        senderType: 'specialist_agent',
        agentName: '心内科智能体',
        contentType: 'text',
        content: '建议优先排查急性冠脉综合征。',
        createdAt: '2026-03-01T09:03:00',
      },
    ],
    ...overrides,
  }
}

function approvedDetail(overrides = {}) {
  const base = reportDetail()
  return {
    ...base,
    reviewStatus: 'approved',
    reviewerDoctorId: 202,
    reviewerComment: '同意发布',
    publishedAt: '2026-03-01T10:30:00',
    reviewTask: {
      ...base.reviewTask,
      status: 'completed',
      outcome: 'approved',
      acceptedAt: '2026-03-01T10:00:00',
      completedAt: '2026-03-01T10:30:00',
      closedAt: '2026-03-01T10:30:00',
    },
    ...overrides,
  }
}

function returnedDetail(overrides = {}) {
  const base = reportDetail()
  return {
    ...base,
    reviewStatus: 'returned',
    reviewerDoctorId: 202,
    reviewerComment: '请补充必要的检查依据。',
    publishedAt: null,
    reviewTask: {
      ...base.reviewTask,
      status: 'completed',
      outcome: 'returned',
      acceptedAt: '2026-03-01T10:00:00',
      completedAt: '2026-03-01T10:30:00',
      closedAt: '2026-03-01T10:30:00',
    },
    ...overrides,
  }
}

function establishRealDoctor(pinia) {
  writeStoredSession({
    version: 2,
    mode: 'api',
    tokenType: 'Bearer',
    token: 'signed-doctor-token',
    expiresAt: Date.now() + 3600000,
    user: {
      accountId: 102,
      account: 'wang.doctor',
      name: '王医生',
      role: 'doctor',
      patientId: null,
      doctorId: null,
    },
  })
  const auth = useAuthStore(pinia)
  auth.restore()
  return auth
}

function mountView(mode = 'api') {
  const pinia = createPinia()
  setActivePinia(pinia)
  if (mode === 'preview') {
    useAuthStore(pinia).loginPreview({ account: 'wang.doctor', password: '123456' })
  } else {
    establishRealDoctor(pinia)
  }
  const wrapper = mount(ReportReviewView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  mountedWrappers.push(wrapper)
  return { wrapper, pinia }
}

function rowByTitle(wrapper, title) {
  return wrapper.findAll('.el-table__row').find((row) => row.text().includes(title))
}

function storageDump() {
  return Array.from({ length: window.localStorage.length }, (_, index) => {
    const key = window.localStorage.key(index)
    return key ? window.localStorage.getItem(key) : ''
  }).join('')
}

function drawerButton(wrapper, label) {
  return wrapper
    .findAll('.report-review-drawer button, .el-drawer button')
    .find((button) => button.text() === label)
}

async function openDetail(wrapper, title) {
  const row = rowByTitle(wrapper, title)
  expect(row).toBeTruthy()
  const button = row.findAll('button').find((item) => item.text() === '查看详情')
  await button.trigger('click')
  await flushPromises()
}

function mockPageMocks() {
  getPendingDoctorReports.mockResolvedValue(listResponse())
  getDoctorReportDetail.mockResolvedValue(reportDetail())
  approveDoctorReport.mockResolvedValue(approvedDetail())
  returnDoctorReport.mockResolvedValue(returnedDetail())
}

afterEach(() => {
  while (mountedWrappers.length) mountedWrappers.pop().unmount()
  vi.restoreAllMocks()
  clearStoredSession()
})

describe('医生端报告审核真实 API', () => {
  beforeEach(() => {
    window.localStorage.clear()
    getPendingDoctorReports.mockReset()
    getDoctorReportDetail.mockReset()
    approveDoctorReport.mockReset()
    returnDoctorReport.mockReset()
    mockPageMocks()
  })

  it('加载真实待审核列表并展示报告编号、患者、标题、创建时间、状态和任务', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    expect(getPendingDoctorReports).toHaveBeenCalledWith({ page: 1, pageSize: 8 })
    expect(wrapper.text()).toContain('R20260301001')
    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('胸痛 AI 问诊报告')
    expect(wrapper.text()).toContain('2026-03-01 09:00:00')
    expect(wrapper.text()).toContain('待审核')
    expect(wrapper.text()).toContain('待接受')
    expect(wrapper.text()).toContain('任务 #701')
    expect(wrapper.text()).toContain('医生 #202')
    expect(wrapper.text()).toContain('真实 API')
  })

  it('按后端真实分页参数请求下一页', async () => {
    getPendingDoctorReports
      .mockResolvedValueOnce(listResponse({ total: 10 }))
      .mockResolvedValueOnce(
        listResponse({
          page: 2,
          items: [pendingItem({ id: 102, reportNo: 'R20260301002', title: '第二页报告' })],
          total: 10,
        }),
      )
    const { wrapper } = mountView()
    await flushPromises()

    const secondPage = wrapper.findAll('.el-pager li').find((item) => item.text() === '2')
    expect(secondPage).toBeTruthy()
    await secondPage.trigger('click')
    await flushPromises()

    expect(getPendingDoctorReports).toHaveBeenLastCalledWith({ page: 2, pageSize: 8 })
    expect(wrapper.text()).toContain('第二页报告')
  })

  it('显示空列表状态', async () => {
    getPendingDoctorReports.mockResolvedValue({
      items: [],
      page: 1,
      pageSize: 8,
      total: 0,
    })
    const { wrapper } = mountView()
    await flushPromises()

    expect(wrapper.find('.el-table__empty-text').text()).toContain('暂无待审核报告')
  })

  it('列表请求失败显示错误，不回退 Mock 数据', async () => {
    getPendingDoctorReports.mockRejectedValue({
      apiStatus: 403,
      message: 'Doctor role is required',
    })
    const { wrapper } = mountView()
    await flushPromises()

    expect(wrapper.find('.load-error').text()).toContain('当前账号没有医生报告审核权限')
    expect(wrapper.findAll('.el-table__row')).toHaveLength(0)
    expect(wrapper.text()).not.toContain('患者尚未选择医生')
  })

  it('详情加载真实报告、患者基础资料、问诊信息和 AI 正文', async () => {
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    expect(getDoctorReportDetail).toHaveBeenCalledWith(101)
    expect(wrapper.text()).toContain('胸痛问诊')
    expect(wrapper.text()).toContain('P20260001')
    expect(wrapper.text()).toContain('胸痛两天，活动后加重')
    expect(wrapper.text()).toContain('高风险')
    expect(wrapper.text()).toContain('2026-03-01 09:00:00')
    expect(wrapper.text()).toContain('胸痛两天，需排除心血管急症。')
    expect(wrapper.text()).toContain('活动后加重')
    expect(wrapper.text()).toContain('尽快完成心电图和心肌酶检查')
    expect(wrapper.text()).toContain('建议尽快线下就诊，完善心脏相关检查。')
    expect(wrapper.text()).toContain('心血管内科')
    expect(wrapper.text()).toContain('任务 #701')
  })

  it('真实报告详情不写入 localStorage，关闭抽屉后清理详情数据', async () => {
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    expect(window.localStorage.getItem('medbuddy:report-store-v3')).toBeNull()
    expect(storageDump()).not.toContain('胸痛两天，需排除心血管急症。')
    expect(wrapper.text()).toContain('胸痛两天，需排除心血管急症。')

    wrapper.findComponent({ name: 'ElDrawer' }).vm.$emit('close')
    await flushPromises()
    expect(wrapper.findComponent({ name: 'DoctorReportDetailDrawer' }).props('modelValue')).toBe(false)
    expect(wrapper.text()).not.toContain('胸痛两天，需排除心血管急症。')
  })

  it('完整问诊消息按后端返回顺序展示并区分发送者，不展示内部消息', async () => {
    getDoctorReportDetail.mockResolvedValue(
      reportDetail({
        messages: [
          ...reportDetail().messages,
          {
            id: 4,
            consultationId: 301,
            sequenceNo: 4,
            senderType: 'system',
            agentName: '系统',
            contentType: 'text',
            content: '内部系统消息不应展示',
            createdAt: '2026-03-01T09:04:00',
          },
        ],
      }),
    )
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    const messages = wrapper.findAll('.message-item')
    expect(messages).toHaveLength(3)
    expect(messages.map((item) => item.find('strong').text())).toEqual([
      '患者',
      'AI 主智能体',
      '专科智能体',
    ])
    expect(messages.map((item) => item.find('p').text())).toEqual([
      '胸痛两天，活动后加重',
      '请补充疼痛性质和持续时间。',
      '建议优先排查急性冠脉综合征。',
    ])
    expect(wrapper.text()).not.toContain('内部系统消息不应展示')
  })

  it('审核通过成功后更新详情、自动发布并刷新待审核列表', async () => {
    const successSpy = vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    getPendingDoctorReports
      .mockResolvedValueOnce(listResponse())
      .mockResolvedValueOnce(listResponse({ items: [], total: 0 }))
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    await wrapper.find('textarea').setValue('同意发布')
    await drawerButton(wrapper, '审核通过').trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalledTimes(1)
    expect(approveDoctorReport).toHaveBeenCalledWith(101, { comment: '同意发布' })
    expect(successSpy).toHaveBeenCalledWith('审核通过，报告已自动发布')
    expect(getPendingDoctorReports).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('审核通过，报告已自动发布')
    expect(wrapper.text()).toContain('自动发布时间：2026-03-01 10:30:00')
    expect(wrapper.text()).toContain('审核已完成，报告已自动发布，不可重复审核。')
    expect(drawerButton(wrapper, '审核通过')).toBeUndefined()
  })

  it('审核退回成功后展示退回状态和原因并刷新列表', async () => {
    const successSpy = vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    vi.spyOn(ElMessageBox, 'prompt').mockResolvedValue({
      value: '请补充必要的检查依据。',
    })
    getPendingDoctorReports
      .mockResolvedValueOnce(listResponse())
      .mockResolvedValueOnce(listResponse({ items: [], total: 0 }))
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    await drawerButton(wrapper, '退回修改').trigger('click')
    await flushPromises()

    expect(returnDoctorReport).toHaveBeenCalledWith(101, {
      reason: '请补充必要的检查依据。',
    })
    expect(successSpy).toHaveBeenCalledWith('报告已退回修改')
    expect(getPendingDoctorReports).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('退回原因')
    expect(wrapper.text()).toContain('请补充必要的检查依据。')
    expect(wrapper.text()).toContain('报告已退回，不可重复审核。')
    expect(drawerButton(wrapper, '审核通过')).toBeUndefined()
  })

  it('退回原因为纯空白时阻止提交，并校验退回输入', async () => {
    const promptSpy = vi.spyOn(ElMessageBox, 'prompt').mockResolvedValue({
      value: '   ',
    })
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    await drawerButton(wrapper, '退回修改').trigger('click')
    await flushPromises()

    const options = promptSpy.mock.calls[0][2]
    expect(options.inputValidator('   ')).toBe('退回原因不能为空')
    expect(options.inputValidator('补充依据')).toBe(true)
    expect(returnDoctorReport).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('退回原因不能为空')
  })

  it('审核按钮提交期间禁用，重复点击不会重复提交', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    let resolveApprove
    approveDoctorReport.mockReturnValue(
      new Promise((resolve) => {
        resolveApprove = resolve
      }),
    )
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    const button = drawerButton(wrapper, '审核通过')
    await button.trigger('click')
    await flushPromises()

    expect(button.attributes('disabled')).toBeDefined()
    await button.trigger('click')
    await flushPromises()
    expect(approveDoctorReport).toHaveBeenCalledTimes(1)

    resolveApprove(approvedDetail())
    await flushPromises()
    expect(approveDoctorReport).toHaveBeenCalledTimes(1)
  })

  it('详情 404 和审核 409 显示对应业务错误', async () => {
    getDoctorReportDetail.mockRejectedValue({
      apiStatus: 404,
      message: 'medical report was not found',
    })
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    expect(wrapper.find('.el-drawer').text()).toContain('报告不存在，或当前医生无权访问该报告')
  })

  it('审核提交返回 409 时显示状态冲突错误', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    approveDoctorReport.mockRejectedValue({
      apiStatus: 409,
      message: 'medical report has already been reviewed',
    })
    const { wrapper } = mountView()
    await flushPromises()
    await openDetail(wrapper, '胸痛 AI 问诊报告')

    await drawerButton(wrapper, '审核通过').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('报告已被其他医生处理或状态已变化，请刷新后重试')
    expect(approveDoctorReport).toHaveBeenCalledTimes(1)
  })

  it('Mock 预览只使用本地演示数据，不调用真实审核 API', async () => {
    const { wrapper, pinia } = mountView('preview')
    await flushPromises()
    expect(getPendingDoctorReports).not.toHaveBeenCalled()

    const reportsStore = useReportsStore(pinia)
    const report = reportsStore.addConsultationReport({
      patientId: 'P20260001',
      topic: 'Mock 预览审核隔离测试',
      department: '心血管内科',
      summary: 'Mock 摘要',
      advice: ['Mock 建议'],
    })
    reportsStore.requestReviewer(report.reportId, 'D01')
    reportsStore.acceptReviewTask(report.reportId, 'D01', { actorName: '王医生' })
    await flushPromises()

    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await openDetailForPreview(wrapper, 'Mock 预览审核隔离测试')
    await drawerButton(wrapper, '审核通过').trigger('click')
    await flushPromises()

    expect(report.status).toBe('approved')
    expect(getPendingDoctorReports).not.toHaveBeenCalled()
    expect(getDoctorReportDetail).not.toHaveBeenCalled()
    expect(approveDoctorReport).not.toHaveBeenCalled()
    expect(returnDoctorReport).not.toHaveBeenCalled()
  })
})

async function openDetailForPreview(wrapper, title) {
  const row = rowByTitle(wrapper, title)
  expect(row).toBeTruthy()
  const button = row.findAll('button').find((item) => item.text() === '查看详情')
  await button.trigger('click')
  await flushPromises()
}
