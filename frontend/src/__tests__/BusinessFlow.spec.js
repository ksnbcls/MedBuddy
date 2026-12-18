import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useReportsStore } from '../stores/reports'
import { useBillingStore } from '../stores/billing'
import { useDoctorRelationsStore } from '../stores/doctorRelations'
import { useMdtStore } from '../stores/mdt'

function stores() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return {
    reports: useReportsStore(pinia),
    billing: useBillingStore(pinia),
    relations: useDoctorRelationsStore(pinia),
    mdt: useMdtStore(pinia),
  }
}

describe('三端核心业务流程', () => {
  beforeEach(() => window.localStorage.clear())

  it('AI 报告：选择医生、接受任务、审核通过、订单快照、支付解锁', () => {
    const { reports, billing } = stores()
    const report = reports.addConsultationReport({
      patientId: 'P20260001',
      topic: '胸闷',
      department: '心血管内科',
      summary: '摘要',
    })
    expect(billing.canViewReport(report, 'P20260001')).toBe(false)
    expect(reports.requestReviewer(report.reportId, 'D01').ok).toBe(true)
    const task = reports.getActiveReviewTask(report)
    expect(task.status).toBe('pending_accept')

    expect(reports.acceptReviewTask(report.reportId, 'D01', { actorName: '王医生' })).toBe(true)
    expect(report.status).toBe('reviewing')
    expect(reports.approveReport(report.reportId, { actorId: 'D01', actorName: '王医生' })).toBe(true)
    expect(report.status).toBe('approved')

    const order = billing.getLatestOrderForReport(report.reportId)
    expect(order.amount).toBe(19.9)
    expect(order.status).toBe('pending')
    expect(billing.canViewReport(report, 'P20260001')).toBe(false)

    billing.setAiReportPrice(29.9)
    expect(order.amount).toBe(19.9)
    billing.payOrder(order.id)
    reports.markReportAccessGranted(report.reportId, order.paidAt, { actorName: '患者' })
    expect(billing.canViewReport(report, 'P20260001')).toBe(true)
    expect(reports.getReportById(report.reportId).reviewTasks[0].status).toBe('completed')

    const nextReport = reports.addConsultationReport({
      patientId: 'P20260001',
      topic: '调价后的新报告',
      department: '心血管内科',
      summary: '摘要',
    })
    reports.requestReviewer(nextReport.reportId, 'D01')
    reports.acceptReviewTask(nextReport.reportId, 'D01', { actorName: '王医生' })
    reports.approveReport(nextReport.reportId, { actorId: 'D01', actorName: '王医生' })
    expect(billing.getLatestOrderForReport(nextReport.reportId).amount).toBe(29.9)
    expect(order.amount).toBe(19.9)
  })

  it('AI 报告：无关联医生先建立关系，医生接受后生成任务；更换医生保留历史任务', () => {
    const { reports, relations } = stores()
    const report = reports.addConsultationReport({
      patientId: 'P20260099',
      topic: '咳嗽',
      department: '呼吸内科',
      summary: '摘要',
    })
    const first = reports.requestReviewer(report.reportId, 'D02')
    expect(first.reason).toBe('relation_pending')
    expect(reports.getActiveReviewTask(report)).toBeNull()
    const application = relations.getPatientApplications('P20260099')[0]
    expect(application.status).toBe('pending')
    expect(relations.acceptPatientApplication(application.id)).toBe(true)
    expect(reports.onRelationAccepted('P20260099', 'D02')).toHaveLength(1)
    expect(reports.getActiveReviewTask(report).doctorId).toBe('D02')
  })

  it('AI 报告：更换审核医生时不覆盖旧任务，历史保留', () => {
    const { reports } = stores()
    const report = reports.addConsultationReport({
      patientId: 'P20260001',
      topic: '更换医生测试',
      department: '心血管内科',
      summary: '摘要',
    })
    reports.requestReviewer(report.reportId, 'D01')
    reports.acceptReviewTask(report.reportId, 'D01', { actorName: '王医生' })
    const replacement = reports.requestReviewer(report.reportId, 'D05')
    expect(replacement.ok).toBe(true)
    expect(report.reviewerId).toBe('D05')
    expect(report.reviewTasks).toHaveLength(2)
    expect(report.reviewTasks[0].status).toBe('cancelled')
    expect(report.reviewTasks[0].doctorId).toBe('D01')
    expect(report.reviewTasks[1].status).toBe('pending_accept')
    expect(report.reviewTasks[1].doctorId).toBe('D05')
  })

  it('MDT：收费确认、调价重新确认、最终意见自动审核、支付解锁', () => {
    const { reports, billing, mdt } = stores()
    const task = mdt.createTask({
      patientId: 'P20260001',
      topic: '收费会诊',
      reason: '评估',
      scheduledAt: '2026-12-20 15:00',
      doctorIds: ['D02'],
      chiefDoctorId: 'D01',
      feeType: 'paid',
      feeAmount: 199,
      summary: '主诉',
    })
    mdt.acceptInvitation(task.id)
    expect(mdt.getTask(task.id).feeConfirmedAmount).toBe(199)

    mdt.adjustMdtFee(task.id, { feeType: 'paid', feeAmount: 299 }, { operator: '王医生' })
    expect(mdt.getTask(task.id).feeConfirmedAt).toBe('')
    expect(mdt.beginCollaboration(task.id)).toBe(false)
    expect(mdt.confirmFee(task.id, 'P20260001')).toBe(true)
    expect(mdt.getTask(task.id).feeConfirmedAmount).toBe(299)

    mdt.beginCollaboration(task.id)
    mdt.startAiCollaboration(task.id)
    mdt.finishAiCollaboration(task.id)
    expect(mdt.confirmCollaboration(task.id)).toBe(true)
    const report = reports.getReportBySource('mdt_consultation', task.taskId)
    expect(report.status).toBe('approved')
    expect(report.reviewTasks).toHaveLength(0)
    const order = billing.getLatestOrderForReport(report.reportId)
    expect(order.amount).toBe(299)
    expect(billing.canViewReport(report, 'P20260001')).toBe(false)
    billing.payOrder(order.id)
    reports.markReportAccessGranted(report.reportId, order.paidAt, { actorName: '患者' })
    expect(billing.canViewReport(report, 'P20260001')).toBe(true)
  })

  it('MDT：免费会诊不生成订单，自动审核后直接开放', () => {
    const { reports, billing, mdt } = stores()
    const task = mdt.createTask({
      patientId: 'P20260001',
      topic: '免费会诊',
      reason: '评估',
      scheduledAt: '2026-12-21 15:00',
      doctorIds: ['D02'],
      chiefDoctorId: 'D01',
      feeType: 'free',
      feeAmount: 0,
      summary: '主诉',
    })
    mdt.acceptInvitation(task.id)
    mdt.beginCollaboration(task.id)
    mdt.startAiCollaboration(task.id)
    mdt.finishAiCollaboration(task.id)
    expect(mdt.confirmCollaboration(task.id)).toBe(true)
    const report = reports.getReportBySource('mdt_consultation', task.taskId)
    expect(billing.getLatestOrderForReport(report.reportId)).toBeNull()
    expect(billing.canViewReport(report, 'P20260001')).toBe(true)
  })

  it('ASR 原始转写与人工修正文本同时保留', () => {
    const { mdt } = stores()
    const messages = mdt.getRawConversationMessages('MDT-20261207-01')
    expect(messages.some((item) => item.contentOrigin === 'asr')).toBe(true)
    const corrected = messages.find((item) => item.contentOrigin === 'corrected')
    expect(corrected.content).not.toBe(corrected.rawContent)
    expect(corrected.rawContent).toContain('语音转写')
  })
})
