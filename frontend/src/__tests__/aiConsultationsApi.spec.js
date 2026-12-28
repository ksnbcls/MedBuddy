import { beforeEach, describe, expect, it, vi } from 'vitest'

import request from '@/api/request'
import {
  cancelAiConsultation,
  completeAiConsultation,
  createAiConsultation,
  getAiConsultation,
  listAiConsultationMessages,
  listAiConsultations,
  sendAiConsultationMessage,
} from '@/api/aiConsultations'
import { listPatientReports } from '@/api/patientReports'

vi.mock('@/api/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

describe('患者 AI 问诊 API 模块', () => {
  beforeEach(() => {
    request.get.mockReset()
    request.post.mockReset()
  })

  it('创建问诊只发送后端请求字段，不发送 patientId', () => {
    createAiConsultation({ title: 'AI 智能问诊', chiefComplaint: ' 胸闷两天 ' })

    expect(request.post).toHaveBeenCalledWith('/ai-consultations', {
      title: 'AI 智能问诊',
      chiefComplaint: '胸闷两天',
    })
    const payload = request.post.mock.calls[0][1]
    expect(payload).not.toHaveProperty('patientId')
  })

  it('列表使用后端 page/pageSize，状态筛选可选', () => {
    listAiConsultations({ page: 2, pageSize: 5 })
    expect(request.get).toHaveBeenCalledWith('/ai-consultations', {
      params: { page: 2, pageSize: 5 },
    })

    request.get.mockClear()
    listAiConsultations({ page: 1, pageSize: 5, status: 'completed' })
    expect(request.get).toHaveBeenCalledWith('/ai-consultations', {
      params: { page: 1, pageSize: 5, status: 'completed' },
    })
  })

  it('详情按问诊 ID 请求，不附加患者身份参数', () => {
    getAiConsultation(101)

    expect(request.get).toHaveBeenCalledWith('/ai-consultations/101')
  })

  it('消息历史使用 afterSequenceNo 和 limit 游标参数', () => {
    listAiConsultationMessages(101, { afterSequenceNo: 40, limit: 200 })

    expect(request.get).toHaveBeenCalledWith('/ai-consultations/101/messages', {
      params: { afterSequenceNo: 40, limit: 200 },
    })
  })

  it('发送消息携带后端要求的并发控制与幂等字段', () => {
    sendAiConsultationMessage(101, {
      content: '  胸闷两天  ',
      baseSequenceNo: 2,
      clientMessageId: '4f894c4e-b2f0-4cb7-a4cd-0d87a4aa7788',
    })

    expect(request.post).toHaveBeenCalledWith('/ai-consultations/101/messages', {
      content: '胸闷两天',
      baseSequenceNo: 2,
      clientMessageId: '4f894c4e-b2f0-4cb7-a4cd-0d87a4aa7788',
    })
  })

  it('结束和取消使用真实 POST 路由', () => {
    completeAiConsultation(101)
    expect(request.post).toHaveBeenCalledWith('/ai-consultations/101/complete')

    request.post.mockClear()
    cancelAiConsultation(101)
    expect(request.post).toHaveBeenCalledWith('/ai-consultations/101/cancel')
  })

  it('报告状态读取现有的患者报告列表接口', () => {
    listPatientReports({ page: 1, pageSize: 100 })

    expect(request.get).toHaveBeenCalledWith('/medical-reports', {
      params: { page: 1, pageSize: 100 },
    })
  })
})
