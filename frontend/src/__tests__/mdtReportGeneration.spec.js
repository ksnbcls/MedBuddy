import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useMdtStore } from '../stores/mdt'
import { useReportsStore } from '../stores/reports'

function freshStores() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return {
    mdtStore: useMdtStore(pinia),
    reportsStore: useReportsStore(pinia),
  }
}

function createTask(mdtStore, overrides = {}) {
  return mdtStore.createTask({
    patientId: 'P20260001',
    topic: '糖尿病随访多学科会诊',
    reason: '血糖控制欠佳，需内分泌、营养与用药安全共同评估。',
    scheduledAt: '2026-12-20 15:00',
    doctorIds: ['D02', 'D03'],
    chiefDoctorId: 'D01',
    ...overrides,
  })
}

describe('MDT 报告自动生成与联动', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('会诊结束自动生成待审核 MDT 报告并写回 reportId', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore)

    expect(mdtStore.completeTask(task.id)).toBe(true)
    const completed = mdtStore.getTask(task.id)
    const report = reportsStore.getReportById(completed.reportId)

    expect(completed.taskStatus).toBe('completed')
    expect(report).toBeTruthy()
    expect(report.reportType).toBe('mdt_consultation')
    expect(report.sourceId).toBe(task.taskId)
    expect(report.patientId).toBe('P20260001')
    expect(report.reviewerId).toBe('D01')
    expect(report.status).toBe('pending_review')
    expect(report.version).toBe(1)
    expect(report.title).toContain('糖尿病随访多学科会诊')
    expect(report.history[0].action).toBe('created')
  })

  it('重复结束和重复生成不会创建重复报告', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore)
    const before = reportsStore.getAllReports().length

    mdtStore.completeTask(task.id)
    const firstReportId = mdtStore.getTask(task.id).reportId
    mdtStore.completeTask(task.id)
    const secondReportId = mdtStore.getTask(task.id).reportId

    expect(secondReportId).toBe(firstReportId)
    expect(reportsStore.getAllReports()).toHaveLength(before + 1)
    expect(
      reportsStore
        .getAllReports()
        .filter(
          (report) =>
            report.reportType === 'mdt_consultation' && report.sourceId === task.taskId,
        ),
    ).toHaveLength(1)

    const again = reportsStore.generateMdtReportDraft({
      taskId: task.taskId,
      patientId: task.patientId,
      doctorId: 'D01',
      title: '重复生成',
      content: { summary: '不应覆盖' },
    })
    expect(again.reportId).toBe(firstReportId)
    expect(again.content.summary).not.toBe('不应覆盖')
  })

  it('已有报告不会被覆盖，医生修改版本保留', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore)

    mdtStore.completeTask(task.id)
    const reportId = mdtStore.getTask(task.id).reportId
    reportsStore.editReport(
      reportId,
      { summary: '医生已经修改的摘要' },
      { actorId: 'D01', actorName: '王医生' },
    )
    const version = reportsStore.getReportById(reportId).version

    mdtStore.completeTask(task.id)
    const report = reportsStore.getReportById(reportId)
    expect(report.content.summary).toBe('医生已经修改的摘要')
    expect(report.version).toBe(version)
    expect(mdtStore.getTask(task.id).reportId).toBe(reportId)
  })

  it('取消的会诊不生成报告', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore)
    task.taskStatus = 'cancelled'
    task.status = 'cancelled'

    expect(mdtStore.completeTask(task.id)).toBe(false)
    expect(mdtStore.getTask(task.id).reportId).toBe('')
    expect(
      reportsStore.getReportBySource('mdt_consultation', task.taskId),
    ).toBeNull()
  })

  it('AI 内部消息与待确认消息不会进入报告正文', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore)
    mdtStore.publicMessages.push(
      {
        id: 'AI-INTERNAL-1',
        taskId: task.taskId,
        senderRole: 'ai',
        senderName: '主智能体',
        content: 'AI_INTERNAL_SECRET',
        messageType: 'ai_internal',
        createdAt: '2026-12-20 15:05',
      },
      {
        id: 'AI-PENDING-1',
        taskId: task.taskId,
        senderRole: 'ai',
        senderName: '专科智能体',
        content: 'AI_PENDING_SECRET',
        messageType: 'ai_public_pending',
        createdAt: '2026-12-20 15:06',
      },
      {
        id: 'DOC-PUBLIC-1',
        taskId: task.taskId,
        senderRole: 'doctor',
        senderName: '王医生',
        content: '公开讨论：建议结合近期血糖记录评估。',
        messageType: 'doctor_public',
        createdAt: '2026-12-20 15:07',
      },
    )

    mdtStore.completeTask(task.id)
    const report = reportsStore.getReportById(mdtStore.getTask(task.id).reportId)
    const text = JSON.stringify(report.content)
    expect(text).not.toContain('AI_INTERNAL_SECRET')
    expect(text).not.toContain('AI_PENDING_SECRET')
    expect(text).toContain('公开讨论：建议结合近期血糖记录评估。')
  })

  it('自动生成的报告进入医生审核流程，签发后患者可查看', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore)
    mdtStore.completeTask(task.id)
    const reportId = mdtStore.getTask(task.id).reportId

    expect(
      reportsStore.getReportsByReviewer('D01').some((item) => item.reportId === reportId),
    ).toBe(true)
    expect(reportsStore.getPatientReportStatus(reportId, 'P20260001').status).toBe(
      'pending_review',
    )
    expect(reportsStore.getPublishedReportById(reportId, 'P20260001')).toBeNull()

    reportsStore.startReview(reportId, { actorId: 'D01', actorName: '王医生' })
    reportsStore.approveReport(reportId, {
      actorId: 'D01',
      actorName: '王医生',
      comment: '同意签发',
    })
    reportsStore.publishReport(reportId, { actorId: 'D01', actorName: '王医生' })

    expect(reportsStore.getPublishedReportById(reportId, 'P20260001')).not.toBeNull()
    expect(reportsStore.getPublishedReportById(reportId, 'P20260002')).toBeNull()
  })

  it('task.id 与 taskId 不同时仍按真实 taskId 关联报告', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore)
    task.id = 'PMDT-AUDIT-01'
    task.taskId = 'MDT-AUDIT-01'

    expect(mdtStore.completeTask('PMDT-AUDIT-01')).toBe(true)
    const linked = mdtStore.getTask('MDT-AUDIT-01')
    const report = reportsStore.getReportById(linked.reportId)

    expect(linked.id).toBe('PMDT-AUDIT-01')
    expect(report.sourceId).toBe('MDT-AUDIT-01')
    expect(linked.reportId).toBe(report.reportId)
    expect(reportsStore.getReportBySource('mdt_consultation', 'PMDT-AUDIT-01')).toBeNull()
  })

  it('页面消息与共享 Store 消息合并时按 messageId 去重', () => {
    const { mdtStore } = freshStores()
    const task = createTask(mdtStore)

    mdtStore.publicMessages.push({
      id: 'PUB-M-DUP-1',
      messageId: 'M-DUP-1',
      taskId: task.taskId,
      senderRole: 'doctor',
      senderName: '王医生',
      content: '共享 Store 中的公开讨论。',
      messageType: 'doctor_public',
      createdAt: '2026-12-20 15:10',
    })
    mdtStore.publicMessages.push({
      id: 'MSG-STORE-ONLY',
      taskId: task.taskId,
      senderRole: 'doctor',
      senderName: '李主任',
      content: '仅存在于共享 Store 的医生回复。',
      messageType: 'doctor_public',
      createdAt: '2026-12-20 15:11',
    })
    mdtStore.publicMessages.push({
      id: 'AI-INTERNAL-AUDIT',
      taskId: task.taskId,
      senderRole: 'ai',
      senderName: '主智能体',
      content: 'AI 内部消息不应合并。',
      messageType: 'ai_internal',
      createdAt: '2026-12-20 15:12',
    })

    const pageMessages = [
      { id: 'M-DUP-1', type: 'doctor', content: '页面中的同一条公开讨论。' },
      { id: 'M-PAGE-ONLY', type: 'doctor', content: '仅存在于页面的公开讨论。' },
      { id: 'M-AI-1', type: 'main_agent', content: '页面 AI 内部消息。' },
    ]
    const merged = mdtStore.getDoctorPublicDiscussion(
      task.id,
      task.patientId,
      pageMessages,
    )

    expect(merged).toHaveLength(3)
    expect(merged.map((item) => item.messageId)).toEqual([
      'M-DUP-1',
      'M-PAGE-ONLY',
      'MSG-STORE-ONLY',
    ])
    expect(merged.map((item) => item.content)).not.toContain('AI 内部消息不应合并。')
    expect(merged.map((item) => item.content)).not.toContain('页面 AI 内部消息。')
  })

  it('报告创建失败时不结束任务，修复后重试可生成且不重复', () => {
    const { mdtStore, reportsStore } = freshStores()
    const task = createTask(mdtStore, { patientId: '' })
    const before = reportsStore.getAllReports().length

    expect(mdtStore.completeTask(task.id)).toBe(false)
    expect(task.taskStatus).toBe('scheduled')
    expect(task.reportId).toBe('')
    expect(reportsStore.getAllReports()).toHaveLength(before)

    task.patientId = 'P20260001'
    expect(mdtStore.completeTask(task.id)).toBe(true)
    const reportId = task.reportId
    expect(reportId).toBeTruthy()
    expect(task.taskStatus).toBe('completed')

    expect(mdtStore.completeTask(task.id)).toBe(true)
    expect(task.reportId).toBe(reportId)
    expect(
      reportsStore
        .getAllReports()
        .filter(
          (report) =>
            report.reportType === 'mdt_consultation' &&
            report.sourceId === task.taskId,
        ),
    ).toHaveLength(1)
  })

  it('历史 MDT 任务的 reportId 与报告来源一一对应', () => {
    const { mdtStore, reportsStore } = freshStores()
    const linked = mdtStore.tasks.filter((task) => task.reportId)

    const reportIds = linked.map((task) => task.reportId)
    expect(new Set(reportIds).size).toBe(reportIds.length)

    linked.forEach((task) => {
      const report = reportsStore.getReportById(task.reportId)
      expect(report).toBeTruthy()
      expect(report.reportType).toBe('mdt_consultation')
      expect(report.sourceId).toBe(task.taskId)
      expect(report.patientId).toBe(task.patientId)
    })

    expect(mdtStore.getTask('MDT-20261205-01').reportId).toBe('')
    expect(
      reportsStore
        .getAllReports()
        .filter(
          (report) =>
            report.reportType === 'mdt_consultation' &&
            report.sourceId === 'MDT-20261205-01',
        ),
    ).toHaveLength(0)
  })
})
