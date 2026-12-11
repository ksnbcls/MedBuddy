import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useReportsStore } from '../stores/reports'

function freshStore() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return useReportsStore(pinia)
}

describe('统一报告 Store', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('包含迁移后的 AI 问诊报告与 MDT 会诊报告', () => {
    const store = freshStore()

    expect(store.getAllReports().length).toBeGreaterThan(0)
    expect(store.getReportsByType('ai_consultation').length).toBe(3)
    expect(store.getReportsByType('mdt_consultation').length).toBeGreaterThan(0)
    expect(store.getPatientReports('P20260001').length).toBeGreaterThan(0)
    expect(store.getReportById('RPT-MDT-MDT-20261207-01')?.sourceId).toBe(
      'MDT-20261207-01',
    )
  })

  it('创建 AI 问诊报告时自动分配已关联医生', () => {
    const store = freshStore()

    const report = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      sourceId: 'CONSULT-TEST-01',
      title: 'AI 问诊测试报告',
      content: { summary: '摘要', advice: ['建议'] },
    })

    expect(report.status).toBe('pending_review')
    expect(report.reviewerId).toBe('D01')
    expect(report.version).toBe(1)
    expect(store.getReportById(report.reportId)).toEqual(report)
    expect(report.history.at(-1).action).toBe('created')
    expect(store.getReportForDoctor(report.reportId, 'D02')).toBeNull()
    expect(store.getReportForDoctor(report.reportId, 'D01')).not.toBeNull()
  })

  it('创建 MDT 报告并关联 taskId', () => {
    const store = freshStore()

    const report = store.createReport({
      reportType: 'mdt_consultation',
      patientId: 'P20260001',
      doctorId: 'D01',
      sourceId: 'MDT-TEST-01',
      title: 'MDT 测试报告',
      content: { summary: '会诊摘要', conclusion: '结论' },
    })

    expect(report.reviewerId).toBe('D01')
    expect(report.sourceId).toBe('MDT-TEST-01')
    expect(store.getReportsByReviewer('D01').some((item) => item.reportId === report.reportId)).toBe(
      true,
    )
  })

  it('未关联患者的报告进入公共待审核队列并可认领', () => {
    const store = freshStore()

    const report = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P-NO-DOCTOR',
      sourceId: 'CONSULT-NO-DOCTOR',
      title: '公共待审核报告',
      content: { summary: '摘要' },
    })

    expect(report.reviewerId).toBeNull()
    expect(store.getPublicPendingReports().some((item) => item.reportId === report.reportId)).toBe(
      true,
    )

    expect(store.claimReport(report.reportId, { actorId: 'D02', actorName: '李主任' })).toBe(true)
    expect(report.reviewerId).toBe('D02')
    expect(store.claimReport(report.reportId, { actorId: 'D03', actorName: '赵主任' })).toBe(false)
    expect(report.history.at(-1).action).toBe('claimed')
  })

  it('审核通过、发布与历史记录，审核操作不增加正文版本', () => {
    const store = freshStore()
    const report = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      sourceId: 'CONSULT-TEST-02',
      title: '审核流程报告',
      content: { summary: '摘要' },
    })

    expect(store.startReview(report.reportId, { actorId: 'D01', actorName: '王医生' })).toBe(true)
    expect(report.status).toBe('reviewing')
    expect(report.version).toBe(1)

    expect(
      store.approveReport(report.reportId, {
        actorId: 'D01',
        actorName: '王医生',
        comment: '同意',
      }),
    ).toBe(true)
    expect(report.status).toBe('approved')
    expect(report.reviewedAt).toBeTruthy()
    expect(report.version).toBe(1)

    expect(
      store.publishReport(report.reportId, { actorId: 'D01', actorName: '王医生' }),
    ).toBe(true)
    expect(report.status).toBe('published')
    expect(report.publishedAt).toBeTruthy()
    expect(report.history.map((item) => item.action)).toEqual([
      'created',
      'started_review',
      'approved',
      'published',
    ])
  })

  it('退回必须填写原因，退回后可修改并重新提交', () => {
    const store = freshStore()
    const report = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      sourceId: 'CONSULT-TEST-03',
      title: '退回流程报告',
      content: { summary: '原摘要' },
    })

    store.startReview(report.reportId, { actorId: 'D01', actorName: '王医生' })
    expect(store.returnReport(report.reportId, { actorId: 'D01', comment: '' })).toBe(false)
    expect(report.status).toBe('reviewing')

    expect(
      store.returnReport(report.reportId, {
        actorId: 'D01',
        actorName: '王医生',
        comment: '请补充检查结果',
      }),
    ).toBe(true)
    expect(report.status).toBe('returned')
    expect(report.returnReason).toBe('请补充检查结果')

    expect(
      store.editReport(report.reportId, { summary: '修订后的摘要' }, {
        actorId: 'D01',
        actorName: '王医生',
      }),
    ).toBe(true)
    expect(report.version).toBe(2)

    expect(store.resubmitReport(report.reportId, { actorId: 'D01' })).toBe(true)
    expect(report.status).toBe('pending_review')
    expect(report.returnReason).toBe('')
    expect(report.history.at(-1).action).toBe('resubmitted')
  })

  it('已发布报告不能修改正文', () => {
    const store = freshStore()
    const report = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      sourceId: 'CONSULT-TEST-04',
      title: '只读报告',
      content: { summary: '摘要' },
    })
    store.startReview(report.reportId, { actorId: 'D01' })
    store.approveReport(report.reportId, { actorId: 'D01', comment: '通过' })
    store.publishReport(report.reportId, { actorId: 'D01' })

    expect(store.editReport(report.reportId, { summary: '尝试修改' }, {})).toBe(false)
    expect(report.content.summary).toBe('摘要')
  })

  it('状态机禁止跳步', () => {
    const store = freshStore()
    const report = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      sourceId: 'CONSULT-TEST-05',
      title: '状态机测试',
      content: { summary: '摘要' },
    })

    expect(store.approveReport(report.reportId, { actorId: 'D01' })).toBe(false)
    expect(store.publishReport(report.reportId, { actorId: 'D01' })).toBe(false)
    expect(store.startReview(report.reportId, { actorId: 'D01' })).toBe(true)
    expect(store.startReview(report.reportId, { actorId: 'D01' })).toBe(false)

    store.returnReport(report.reportId, { actorId: 'D01', comment: '补充资料' })
    expect(store.publishReport(report.reportId, { actorId: 'D01' })).toBe(false)
  })

  it('患者安全查询只返回本人且已发布的完整报告', () => {
    const store = freshStore()

    const summaries = store.getPatientReportSummaries('P20260001')
    expect(summaries.length).toBeGreaterThan(0)
    expect(summaries[0]).not.toHaveProperty('content')

    const published = store.getPublishedPatientReports('P20260001')
    expect(published.length).toBeGreaterThan(0)
    published.forEach((report) => {
      expect(report.patientId).toBe('P20260001')
      expect(report.status).toBe('published')
    })

    const pending = summaries.find((item) => item.status === 'pending_review')
    expect(store.getPublishedReportById(pending.reportId, 'P20260001')).toBeNull()

    const approvedReport = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      reviewerId: 'D01',
      sourceId: 'CONSULT-APPROVED-TEST',
      title: '待签发测试报告',
      content: { summary: '待签发内容' },
    })
    store.startReview(approvedReport.reportId, { actorId: 'D01' })
    store.approveReport(approvedReport.reportId, { actorId: 'D01', comment: '通过' })
    expect(
      store.getPublishedReportById(approvedReport.reportId, 'P20260001'),
    ).toBeNull()

    const publishedReport = published[0]
    expect(store.getPublishedReportById(publishedReport.reportId, 'P20260001')).not.toBeNull()
    expect(store.getPublishedReportById(publishedReport.reportId, 'P20260002')).toBeNull()
    expect(store.getPublishedReportById('RPT-NOT-FOUND', 'P20260001')).toBeNull()
    expect(store.getPatientReportStatus(publishedReport.reportId, 'P20260001')?.status).toBe(
      'published',
    )
  })

  it('AI 问诊结束后只创建统一待审核报告，不再双写旧格式', () => {
    const store = freshStore()
    const before = store.getAllReports().length

    const report = store.addConsultationReport({
      patientId: 'P20260001',
      topic: '测试问诊',
      summary: '统一报告摘要',
      advice: ['建议复诊'],
    })

    expect(store.getAllReports()).toHaveLength(before + 1)
    expect(report.reportType).toBe('ai_consultation')
    expect(report.status).toBe('pending_review')
    expect(report.content.summary).toBe('统一报告摘要')
    expect(window.localStorage.getItem('medbuddy:consultation-reports')).toBeNull()
    expect(store.getPublishedReportById(report.reportId, 'P20260001')).toBeNull()
  })
})
