import { ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { seedReports } from '@/mock/reports/seedReports'
import { useDoctorRelationsStore } from './doctorRelations'
import { useBillingStore } from './billing'
import { useAuditStore } from './audit'

export const REPORT_STORE_KEY = 'medbuddy:report-store-v3'

function resolveStorage() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) return window.localStorage
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) return globalThis.localStorage
    return null
  } catch {
    return null
  }
}

function readJson(key, fallback) {
  try {
    const raw = resolveStorage()?.getItem(key)
    const parsed = raw ? JSON.parse(raw) : null
    return parsed ?? fallback
  } catch {
    return fallback
  }
}

function writeJson(key, value) {
  try {
    resolveStorage()?.setItem(key, JSON.stringify(value))
  } catch {
    // localStorage 不可用时仅保留内存状态
  }
}

function nowText() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

function seedReviewTasks(report) {
  if (report.reportType !== 'ai_consultation' || !report.reviewerId) return []
  const completed = ['approved', 'published', 'returned'].includes(report.status)
  const outcome = report.status === 'returned' ? 'returned' : 'approved'
  return [
    {
      id: `RVT-${report.reportId}-1`,
      reportId: report.reportId,
      doctorId: report.reviewerId,
      patientId: report.patientId,
      status: completed ? 'completed' : 'pending_accept',
      outcome: completed ? outcome : '',
      createdAt: report.createdAt,
      acceptedAt: completed ? report.reviewedAt || report.createdAt : '',
      completedAt: completed ? report.reviewedAt || report.createdAt : '',
      closedAt: completed ? report.reviewedAt || report.createdAt : '',
      reason: '',
      operator: '',
    },
  ]
}

function hydrateReport(item) {
  const feeType =
    item.feeType ??
    (item.reportType === 'ai_consultation'
      ? 'platform'
      : Number(item.feeAmount) > 0
        ? 'paid'
        : 'free')
  const reviewTasks =
    item.reviewTasks?.length > 0
      ? item.reviewTasks.map((task) => ({ ...task }))
      : seedReviewTasks(item)
  const activeTask = reviewTasks.find((task) => ['pending_accept', 'accepted'].includes(task.status))
  return {
    ...item,
    content: {
      ...item.content,
      sections: item.content.sections.map((section) => ({
        ...section,
        items: [...section.items],
      })),
      advice: [...item.content.advice],
      followUp: [...item.content.followUp],
    },
    history: item.history.map((entry) => ({ ...entry })),
    reviewerId: item.reviewerId ?? null,
    preferredReviewerId: item.preferredReviewerId ?? null,
    reviewTaskId: item.reviewTaskId ?? activeTask?.id ?? '',
    reviewTasks,
    department: item.department ?? '全科医学科',
    feeType,
    feeAmount: Number(item.feeAmount ?? 0),
    feeConfirmedAt: item.feeConfirmedAt ?? '',
    paymentOrderId: item.paymentOrderId ?? '',
    publishedAt: item.publishedAt ?? null,
  }
}

export const useReportsStore = defineStore('reports', () => {
  let reportSequence = 0
  const persisted = readJson(REPORT_STORE_KEY, null)
  const reports = ref((persisted ?? seedReports).map(hydrateReport))

  watch(
    reports,
    (value) => writeJson(REPORT_STORE_KEY, value),
    { deep: true },
  )

  function getAllReports() {
    return reports.value
  }

  function getReportById(reportId) {
    return reports.value.find((item) => item.reportId === reportId) ?? null
  }

  function getPatientReports(patientId) {
    return reports.value.filter((item) => item.patientId === patientId)
  }

  function getPatientReportSummaries(patientId) {
    return reports.value
      .filter((item) => item.patientId === patientId)
      .map((item) => ({
        reportId: item.reportId,
        reportType: item.reportType,
        title: item.title,
        status: item.status,
        createdAt: item.createdAt,
        updatedAt: item.updatedAt,
        reviewerId: item.reviewerId ?? null,
        preferredReviewerId: item.preferredReviewerId ?? null,
        reviewTaskId: item.reviewTaskId ?? '',
        department: item.department ?? '',
        feeType: item.feeType ?? 'free',
        feeAmount: Number(item.feeAmount ?? 0),
        feeConfirmedAt: item.feeConfirmedAt ?? '',
        publishedAt: item.publishedAt ?? null,
      }))
  }

  function getPatientReportById(reportId, patientId) {
    const report = getReportById(reportId)
    if (!report || report.patientId !== patientId) return null
    return report
  }

  function getPublishedPatientReports(patientId) {
    return reports.value.filter(
      (item) => item.patientId === patientId && item.status === 'published',
    )
  }

  function getPublishedReportById(reportId, patientId) {
    const report = reports.value.find((item) => item.reportId === reportId)
    if (!report) return null
    if (report.patientId !== patientId) return null
    if (report.status !== 'published') return null
    return report
  }

  function getPatientReportStatus(reportId, patientId) {
    return (
      getPatientReportSummaries(patientId).find((item) => item.reportId === reportId) ?? null
    )
  }

  function getReportBySource(reportType, sourceId) {
    return (
      reports.value.find(
        (item) => item.reportType === reportType && item.sourceId === sourceId,
      ) ?? null
    )
  }

  function getReportForDoctor(reportId, doctorId) {
    const report = getReportById(reportId)
    if (!report || !doctorId) return null
    if (report.reviewerId === doctorId) return report
    if (!report.reviewerId && report.status === 'pending_review') return report
    return null
  }

  function getReportsByType(reportType) {
    return reports.value.filter((item) => item.reportType === reportType)
  }

  function getReportsByReviewer(reviewerId) {
    return reports.value.filter((item) => item.reviewerId === reviewerId)
  }

  function getPublicPendingReports() {
    return reports.value.filter(
      (item) => !item.reviewerId && item.status === 'pending_review',
    )
  }

  function getActiveReviewTask(reportOrId) {
    const report = typeof reportOrId === 'string' ? getReportById(reportOrId) : reportOrId
    if (!report) return null
    return (
      report.reviewTasks?.find((task) => ['pending_accept', 'accepted'].includes(task.status)) ??
      null
    )
  }

  function getReviewTaskHistory(reportOrId) {
    const report = typeof reportOrId === 'string' ? getReportById(reportOrId) : reportOrId
    return report?.reviewTasks?.slice().sort((a, b) => b.createdAt.localeCompare(a.createdAt)) ?? []
  }

  function addHistory(report, action, { actorId = '', actorName = '', comment = '' } = {}) {
    report.history.push({
      action,
      actorId,
      actorName,
      version: report.version,
      at: nowText(),
      comment: comment ?? '',
    })
  }

  function createReport({
    reportType,
    patientId,
    doctorId = null,
    reviewerId = null,
    sourceId,
    title,
    content = {},
    status = 'pending_review',
    department = '',
    feeType = null,
    feeAmount = 0,
    feeConfirmedAt = '',
    preferredReviewerId = null,
  }) {
    const now = nowText()
    reportSequence += 1
    const report = {
      reportId: `RPT-${reportType === 'ai_consultation' ? 'AI' : 'MDT'}-${Date.now()}-${reportSequence}`,
      reportType,
      patientId,
      doctorId,
      reviewerId:
        reviewerId ?? (reportType === 'mdt_consultation' ? doctorId ?? null : null),
      preferredReviewerId,
      sourceId,
      title,
      department: department || (reportType === 'ai_consultation' ? '全科医学科' : '多学科会诊'),
      feeType:
        feeType ??
        (reportType === 'ai_consultation' ? 'platform' : Number(feeAmount) > 0 ? 'paid' : 'free'),
      feeAmount: Number(feeAmount ?? 0),
      feeConfirmedAt,
      reviewTaskId: '',
      reviewTasks: [],
      paymentOrderId: '',
      content: {
        summary: content.summary ?? '',
        sections: [...(content.sections ?? [])],
        advice: [...(content.advice ?? [])],
        conclusion: content.conclusion ?? '',
        followUp: [...(content.followUp ?? [])],
      },
      status,
      version: 1,
      reviewComment: '',
      returnReason: '',
      createdAt: now,
      updatedAt: now,
      reviewedAt: null,
      publishedAt: null,
      history: [],
    }
    addHistory(report, 'created', { actorId: 'AI', actorName: 'AI 报告生成器' })
    reports.value.unshift(report)
    return report
  }

  function generateMdtReportDraft({
    taskId,
    patientId,
    doctorId = null,
    reviewerId = null,
    title,
    content,
    feeType = 'free',
    feeAmount = 0,
    feeConfirmedAt = '',
  }) {
    if (!taskId || !patientId) return null
    const existing = getReportBySource('mdt_consultation', taskId)
    if (existing) {
      if (existing.patientId !== patientId) return null
      return existing
    }

    return createReport({
      reportType: 'mdt_consultation',
      patientId,
      doctorId,
      reviewerId: reviewerId ?? doctorId,
      sourceId: taskId,
      title,
      content,
      feeType,
      feeAmount,
      feeConfirmedAt,
    })
  }

  function addConsultationReport({ patientId, topic, summary, advice = [], department = '' }) {
    const cleanTopic = String(topic ?? '').trim() || '健康咨询'
    const shortTopic =
      cleanTopic.length > 14 ? `${cleanTopic.slice(0, 14)}…` : cleanTopic

    return createReport({
      reportType: 'ai_consultation',
      patientId,
      sourceId: `CONSULT-${Date.now()}`,
      title: `AI 问诊报告 · ${shortTopic}`,
      department,
      feeType: 'platform',
      content: {
        summary:
          summary ||
          '本次问诊已完成，AI 多智能体已根据您描述的症状给出初步分析与就医方向建议。',
        advice:
          advice.length > 0
            ? advice
            : ['建议结合症状变化观察，必要时前往相应专科门诊就诊。'],
        followUp: [
          '如症状持续或加重，请及时前往医院就诊。',
          '本报告由 AI 辅助生成，需由医生面诊确认。',
        ],
      },
    })
  }

  function editReport(reportId, content, actor = {}) {
    const report = getReportById(reportId)
    if (!report) return false
    if (['approved', 'published'].includes(report.status)) return false

    report.content = {
      ...report.content,
      ...content,
      sections: [...(content.sections ?? report.content.sections)],
      advice: [...(content.advice ?? report.content.advice)],
      followUp: [...(content.followUp ?? report.content.followUp)],
    }
    report.version += 1
    report.updatedAt = nowText()
    addHistory(report, 'edited', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: actor.comment ?? '修改报告正文',
    })
    return true
  }

  function pushAudit(module, action, target, detail = '', actor = {}) {
    useAuditStore().pushLog({
      module,
      action,
      target,
      detail,
      operator: actor.actorName || actor.operator || '系统',
      role: actor.role || '系统',
    })
  }

  function closeActiveReviewTask(report, status, comment = '', actor = {}) {
    const active = getActiveReviewTask(report)
    if (!active) return
    const now = nowText()
    active.status = status
    active.outcome = status === 'completed' ? active.outcome || '' : status
    active.closedAt = now
    active.reason = comment
    active.operator = actor.actorName || ''
    if (['pending_accept', 'accepted'].includes(active.status)) return
    report.reviewerId = null
    report.preferredReviewerId = null
    report.reviewTaskId = ''
    if (report.status === 'reviewing') report.status = 'pending_review'
    report.updatedAt = now
    addHistory(report, 'review_cancelled', {
      actorId: actor.actorId ?? '',
      actorName: actor.actorName ?? '系统',
      comment,
    })
  }

  function createReviewTaskRecord(report, doctorId, actor = {}) {
    const now = nowText()
    const task = {
      id: `RVT-${Date.now()}-${(report.reviewTasks?.length ?? 0) + 1}`,
      reportId: report.reportId,
      doctorId,
      patientId: report.patientId,
      status: 'pending_accept',
      outcome: '',
      createdAt: now,
      acceptedAt: '',
      completedAt: '',
      closedAt: '',
      reason: '',
      operator: actor.actorName || '患者',
    }
    report.reviewTasks.push(task)
    report.reviewerId = doctorId
    report.preferredReviewerId = doctorId
    report.reviewTaskId = task.id
    report.status = 'pending_review'
    report.returnReason = ''
    report.updatedAt = now
    addHistory(report, 'review_assigned', {
      actorId: actor.actorId ?? report.patientId,
      actorName: actor.actorName ?? '患者',
      comment: '提交审核医生选择，生成审核任务',
    })
    pushAudit(
      '报告审核',
      '分配审核任务',
      `${report.title} · ${doctorId}`,
      `报告 ${report.reportId} 进入待医生接受状态。`,
      { actorName: actor.actorName ?? '患者', role: '患者' },
    )
    return task
  }

  function assignReviewer(reportId, doctorId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.reportType !== 'ai_consultation') {
      return { ok: false, reason: 'invalid_report' }
    }
    if (!['pending_review', 'reviewing'].includes(report.status)) {
      return { ok: false, reason: 'invalid_status' }
    }
    if (!doctorId) return { ok: false, reason: 'doctor_required' }

    const relationsStore = useDoctorRelationsStore()
    const accepted = relationsStore
      .getAcceptedDoctors(report.patientId)
      .some((item) => item.doctor.id === doctorId)
    if (!accepted) return { ok: false, reason: 'relation_required' }

    const active = getActiveReviewTask(report)
    if (active) {
      closeActiveReviewTask(report, 'cancelled', '患者更换审核医生', actor)
    }
    const task = createReviewTaskRecord(report, doctorId, actor)
    return { ok: true, report, task }
  }

  function requestReviewer(reportId, doctorId, message = '患者选择您作为 AI 问诊报告审核医生。') {
    const report = getReportById(reportId)
    if (!report || report.reportType !== 'ai_consultation') {
      return { ok: false, reason: 'invalid_report' }
    }
    if (!doctorId) return { ok: false, reason: 'doctor_required' }
    if (!['pending_review', 'reviewing', 'returned'].includes(report.status)) {
      return { ok: false, reason: 'invalid_status' }
    }

    const relationsStore = useDoctorRelationsStore()
    const relation = relationsStore.latestForDoctor(report.patientId, doctorId)
    if (relation?.status === 'accepted') {
      const assigned = assignReviewer(reportId, doctorId)
      return assigned
    }

    if (relation?.status === 'pending' && relation.initiator === 'doctor') {
      const active = getActiveReviewTask(report)
      if (active) {
        closeActiveReviewTask(report, 'cancelled', '患者重新选择审核医生', {
          actorId: report.patientId,
          actorName: '患者',
        })
      }
      report.preferredReviewerId = doctorId
      report.updatedAt = nowText()
      return { ok: false, reason: 'relation_invitation_pending', relation, report }
    }

    if (!relation || ['rejected', 'cancelled'].includes(relation.status)) {
      relationsStore.applyToDoctor({
        patientId: report.patientId,
        doctorId,
        message,
      })
    }
    const active = getActiveReviewTask(report)
    if (active) {
      closeActiveReviewTask(report, 'cancelled', '患者重新选择审核医生', {
        actorId: report.patientId,
        actorName: '患者',
      })
    }
    report.preferredReviewerId = doctorId
    report.updatedAt = nowText()
    addHistory(report, 'reviewer_requested', {
      actorId: report.patientId,
      actorName: '患者',
      comment: '选择审核医生，等待医患关系确认',
    })
    pushAudit(
      '报告审核',
      '申请审核医生',
      `${report.title} · ${doctorId}`,
      '患者选择审核医生，需医生接受医患关联后生成正式审核任务。',
      { actorName: '患者', role: '患者' },
    )
    return { ok: false, reason: 'relation_pending', report }
  }

  function onRelationAccepted(patientId, doctorId) {
    const created = []
    reports.value
      .filter(
        (report) =>
          report.patientId === patientId &&
          report.reportType === 'ai_consultation' &&
          report.preferredReviewerId === doctorId &&
          report.status === 'pending_review' &&
          !getActiveReviewTask(report),
      )
      .forEach((report) => {
        const task = createReviewTaskRecord(report, doctorId, {
          actorId: doctorId,
          actorName: '系统',
        })
        created.push(task)
      })
    return created
  }

  function onRelationRejected(patientId, doctorId) {
    reports.value
      .filter(
        (report) =>
          report.patientId === patientId &&
          report.reportType === 'ai_consultation' &&
          report.preferredReviewerId === doctorId &&
          !getActiveReviewTask(report),
      )
      .forEach((report) => {
        report.preferredReviewerId = null
        report.updatedAt = nowText()
      })
  }

  function acceptReviewTask(reportId, doctorId, actor = {}) {
    const report = getReportById(reportId)
    const task = getActiveReviewTask(report)
    if (!report || !task || task.doctorId !== doctorId || task.status !== 'pending_accept') {
      return false
    }
    const now = nowText()
    task.status = 'accepted'
    task.acceptedAt = now
    report.status = 'reviewing'
    report.updatedAt = now
    addHistory(report, 'review_accepted', {
      actorId: doctorId,
      actorName: actor.actorName ?? doctorId,
      comment: '医生接受审核任务',
    })
    pushAudit(
      '报告审核',
      '接受审核任务',
      `${report.title} · ${doctorId}`,
      `报告 ${report.reportId} 进入审核中。`,
      { actorName: actor.actorName ?? doctorId, role: '医生' },
    )
    return true
  }

  function rejectReviewTask(reportId, doctorId, reason = '', actor = {}) {
    const report = getReportById(reportId)
    const task = getActiveReviewTask(report)
    if (!report || !task || task.doctorId !== doctorId || task.status !== 'pending_accept') {
      return false
    }
    const now = nowText()
    task.status = 'rejected'
    task.closedAt = now
    task.reason = reason
    report.reviewerId = null
    report.preferredReviewerId = null
    report.reviewTaskId = ''
    report.status = 'pending_review'
    report.updatedAt = now
    addHistory(report, 'review_rejected', {
      actorId: doctorId,
      actorName: actor.actorName ?? doctorId,
      comment: reason || '医生拒绝审核任务',
    })
    pushAudit(
      '报告审核',
      '拒绝审核任务',
      `${report.title} · ${doctorId}`,
      reason || '医生拒绝审核任务，患者可重新选择审核医生。',
      { actorName: actor.actorName ?? doctorId, role: '医生' },
    )
    return true
  }

  function cancelReviewTask(reportId, reason = '患者更换审核医生', actor = {}) {
    const report = getReportById(reportId)
    if (!report) return false
    const active = getActiveReviewTask(report)
    if (!active) return false
    closeActiveReviewTask(report, 'cancelled', reason, actor)
    return true
  }

  function startReview(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'pending_review') return false
    if (report.reviewerId && actor.actorId && report.reviewerId !== actor.actorId) return false

    if (!report.reviewerId) report.reviewerId = actor.actorId ?? null
    report.status = 'reviewing'
    report.updatedAt = nowText()
    addHistory(report, 'started_review', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: '',
    })
    return true
  }

  function completeActiveReviewTask(report, outcome, actor = {}) {
    const active = getActiveReviewTask(report)
    if (!active) return
    const now = nowText()
    active.status = 'completed'
    active.outcome = outcome
    active.completedAt = now
    active.closedAt = now
    active.operator = actor.actorName || ''
    report.reviewTaskId = active.id
  }

  function ensurePaymentOrder(report) {
    const billingStore = useBillingStore()
    const order = billingStore.ensureOrderForReport(report)
    if (order) report.paymentOrderId = order.id
    return order
  }

  function approveReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'reviewing') return false
    if (report.reviewerId && actor.actorId && report.reviewerId !== actor.actorId) return false
    const active = getActiveReviewTask(report)
    if (active && active.status !== 'accepted') return false
    if (active && actor.actorId && active.doctorId !== actor.actorId) return false

    report.status = 'approved'
    report.reviewComment = actor.comment ?? ''
    report.reviewedAt = nowText()
    report.updatedAt = report.reviewedAt
    completeActiveReviewTask(report, 'approved', actor)
    ensurePaymentOrder(report)
    addHistory(report, 'approved', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: report.reviewComment,
    })
    pushAudit(
      '报告审核',
      '审核通过',
      `${report.title} · ${report.reportId}`,
      report.reportType === 'ai_consultation'
        ? 'AI 问诊报告审核通过，生成支付订单。'
        : 'MDT 会诊报告审核通过。',
      { actorName: actor.actorName ?? actor.actorId, role: '医生' },
    )
    return true
  }

  function returnReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'reviewing') return false
    if (!actor.comment?.trim()) return false
    const active = getActiveReviewTask(report)
    if (active && active.status !== 'accepted') return false
    if (active && actor.actorId && active.doctorId !== actor.actorId) return false

    report.status = 'returned'
    report.returnReason = actor.comment.trim()
    report.updatedAt = nowText()
    completeActiveReviewTask(report, 'returned', actor)
    addHistory(report, 'returned', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: report.returnReason,
    })
    pushAudit(
      '报告审核',
      '退回修改',
      `${report.title} · ${report.reportId}`,
      report.returnReason,
      { actorName: actor.actorName ?? actor.actorId, role: '医生' },
    )
    return true
  }

  function resubmitReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'returned') return false

    report.status = 'pending_review'
    report.returnReason = ''
    report.updatedAt = nowText()
    if (report.reportType === 'ai_consultation' && report.reviewerId) {
      createReviewTaskRecord(report, report.reviewerId, {
        actorId: actor.actorId ?? report.reviewerId,
        actorName: actor.actorName ?? '系统',
      })
    }
    addHistory(report, 'resubmitted', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: actor.comment ?? '',
    })
    pushAudit(
      '报告审核',
      '重新提交审核',
      `${report.title} · ${report.reportId}`,
      '报告修改后重新进入审核流程。',
      { actorName: actor.actorName ?? actor.actorId, role: '医生' },
    )
    return true
  }

  function markReportAccessGranted(reportId, at = '', actor = {}) {
    const report = getReportById(reportId)
    if (!report) return false
    if (!report.publishedAt) {
      report.publishedAt = at || nowText()
      report.updatedAt = report.publishedAt
      addHistory(report, 'published', {
        actorId: actor.actorId ?? '',
        actorName: actor.actorName ?? '系统',
        comment: actor.comment ?? '报告支付成功，开放完整内容',
      })
      pushAudit(
        '报告审核',
        '报告发布',
        `${report.title} · ${report.reportId}`,
        actor.comment ?? '报告满足审核与支付条件后向患者开放。',
        { actorName: actor.actorName ?? '系统', role: actor.role ?? '系统' },
      )
    }
    return true
  }

  function completeMdtReview(
    reportId,
    {
      doctorId = '',
      actorName = '',
      comment = '',
      feeType = null,
      feeAmount = null,
      feeConfirmedAt = '',
    } = {},
  ) {
    const report = getReportById(reportId)
    if (!report || report.reportType !== 'mdt_consultation') return null
    const now = nowText()
    if (doctorId) report.reviewerId = doctorId
    if (feeType) report.feeType = feeType
    if (feeAmount !== null && feeAmount !== undefined) report.feeAmount = Number(feeAmount)
    if (feeConfirmedAt) report.feeConfirmedAt = feeConfirmedAt

    if (!['approved', 'published'].includes(report.status)) {
      report.status = 'approved'
      report.reviewComment = comment
      report.reviewedAt = now
      report.updatedAt = now
      addHistory(report, 'approved', {
        actorId: doctorId,
        actorName: actorName || doctorId,
        comment: comment || '主治医生确认最终综合意见，同时完成 MDT 报告审核。',
      })
      pushAudit(
        '报告审核',
        'MDT 报告确认',
        `${report.title} · ${report.reportId}`,
        '主治医生确认最终综合意见，MDT 正式报告审核同步完成。',
        { actorName: actorName || doctorId, role: '医生' },
      )
    }

    const billingStore = useBillingStore()
    if (billingStore.isFreeMdtReport(report)) {
      if (!report.publishedAt) {
        report.publishedAt = now
        report.updatedAt = now
        addHistory(report, 'published', {
          actorId: doctorId,
          actorName: actorName || doctorId,
          comment: '免费 MDT 报告审核确认后直接开放',
        })
        pushAudit(
          '报告审核',
          '报告发布',
          `${report.title} · ${report.reportId}`,
          '免费 MDT 报告审核确认后直接开放。',
          { actorName: actorName || doctorId, role: '医生' },
        )
      }
    } else {
      ensurePaymentOrder(report)
    }
    return report
  }

  function publishReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'approved') return false

    report.status = 'published'
    report.publishedAt = nowText()
    report.updatedAt = report.publishedAt
    addHistory(report, 'published', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: actor.comment ?? '正式签发发布',
    })
    pushAudit(
      '报告审核',
      '报告发布',
      `${report.title} · ${report.reportId}`,
      actor.comment ?? '正式签发发布',
      { actorName: actor.actorName ?? actor.actorId, role: '医生' },
    )
    return true
  }

  function claimReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.reviewerId || report.status !== 'pending_review') return false
    if (!actor.actorId) return false

    report.reviewerId = actor.actorId
    report.updatedAt = nowText()
    addHistory(report, 'claimed', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: '认领公共待审核报告',
    })
    return true
  }

  return {
    reports,
    getAllReports,
    getReportById,
    getPatientReports,
    getPatientReportSummaries,
    getPatientReportById,
    getPublishedPatientReports,
    getPublishedReportById,
    getPatientReportStatus,
    getReportBySource,
    getReportForDoctor,
    getReportsByType,
    getReportsByReviewer,
    getPublicPendingReports,
    getActiveReviewTask,
    getReviewTaskHistory,
    createReport,
    generateMdtReportDraft,
    editReport,
    assignReviewer,
    requestReviewer,
    onRelationAccepted,
    onRelationRejected,
    acceptReviewTask,
    rejectReviewTask,
    cancelReviewTask,
    startReview,
    approveReport,
    returnReport,
    resubmitReport,
    markReportAccessGranted,
    completeMdtReview,
    publishReport,
    claimReport,
    addConsultationReport,
  }
})
