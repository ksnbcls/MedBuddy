import { beforeEach, describe, expect, it, vi } from 'vitest'

import request from '@/api/request'
import {
  approveDoctorReport,
  downloadDoctorReportAttachment,
  getDoctorReportDetail,
  getPendingDoctorReports,
  returnDoctorReport,
} from '@/api/doctorReports'

vi.mock('@/api/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

describe('医生报告审核 API 模块', () => {
  beforeEach(() => {
    request.get.mockReset()
    request.post.mockReset()
  })

  it('待审核列表使用后端 page/pageSize 分页参数', () => {
    getPendingDoctorReports({ page: 2, pageSize: 8 })

    expect(request.get).toHaveBeenCalledWith('/doctor/medical-reports/pending', {
      params: { page: 2, pageSize: 8 },
    })
  })

  it('详情按报告 ID 请求真实接口', () => {
    getDoctorReportDetail(101)

    expect(request.get).toHaveBeenCalledWith('/doctor/medical-reports/101')
  })

  it('报告附件从医生审核报告路由下载，图片预览请求静默失败', () => {
    downloadDoctorReportAttachment(101, 11)

    expect(request.get).toHaveBeenCalledWith(
      '/doctor/medical-reports/101/attachments/11',
      {
        responseType: 'blob',
        timeout: 60000,
        skipErrorMessage: false,
      },
    )

    request.get.mockClear()
    downloadDoctorReportAttachment(101, 11, { silent: true })
    expect(request.get).toHaveBeenCalledWith(
      '/doctor/medical-reports/101/attachments/11',
      {
        responseType: 'blob',
        timeout: 60000,
        skipErrorMessage: true,
      },
    )
  })

  it('审核通过可选意见，空意见提交空对象且不携带医生 ID', () => {
    approveDoctorReport(101, { comment: '  同意发布  ' })
    expect(request.post).toHaveBeenCalledWith(
      '/doctor/medical-reports/101/approve',
      { comment: '同意发布' },
    )

    request.post.mockClear()
    approveDoctorReport(101, { comment: '   ' })
    expect(request.post).toHaveBeenCalledWith(
      '/doctor/medical-reports/101/approve',
      {},
    )
  })

  it('退回必须提交 reason，前端只做 trim 后交给后端校验', () => {
    returnDoctorReport(101, { reason: '  请补充检查依据  ' })

    expect(request.post).toHaveBeenCalledWith(
      '/doctor/medical-reports/101/return',
      { reason: '请补充检查依据' },
    )
  })
})
