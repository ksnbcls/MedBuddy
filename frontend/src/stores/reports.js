import { ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { seedReports } from '@/mock/reports/seedReports'
import { useDoctorRelationsStore } from './doctorRelations'

export const REPORT_STORE_KEY = 'medbuddy:report-store-v2'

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

export const useReportsStore = defineStore('reports', () => {
  let reportSequence = 0
  const persisted = readJson(REPORT_STORE_KEY, null)
  const reports = ref(
    persisted ??
      seedReports.map((item) => ({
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
      })),
  )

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
      }))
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

  function defaultReviewerId(patientId) {
    try {
      const relationsStore = useDoctorRelationsStore()
      const accepted = relationsStore.getAcceptedDoctors(patientId)
      const primary = accepted
        .slice()
        .sort((a, b) => a.relation.createdAt.localeCompare(b.relation.createdAt))[0]
      return primary?.doctor?.id ?? null
    } catch {
      return null
    }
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
  }) {
    const now = nowText()
    reportSequence += 1
    const report = {
      reportId: `RPT-${reportType === 'ai_consultation' ? 'AI' : 'MDT'}-${Date.now()}-${reportSequence}`,
      reportType,
      patientId,
      doctorId,
      reviewerId:
        reviewerId ?? doctorId ?? (reportType === 'ai_consultation' ? defaultReviewerId(patientId) : null),
      sourceId,
      title,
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
    })
  }

  function addConsultationReport({ patientId, topic, summary, advice = [] }) {
    const cleanTopic = String(topic ?? '').trim() || '健康咨询'
    const shortTopic =
      cleanTopic.length > 14 ? `${cleanTopic.slice(0, 14)}…` : cleanTopic

    return createReport({
      reportType: 'ai_consultation',
      patientId,
      sourceId: `CONSULT-${Date.now()}`,
      title: `AI 问诊报告 · ${shortTopic}`,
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

  function approveReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'reviewing') return false
    if (report.reviewerId && actor.actorId && report.reviewerId !== actor.actorId) return false

    report.status = 'approved'
    report.reviewComment = actor.comment ?? ''
    report.reviewedAt = nowText()
    report.updatedAt = report.reviewedAt
    addHistory(report, 'approved', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: report.reviewComment,
    })
    return true
  }

  function returnReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'reviewing') return false
    if (!actor.comment?.trim()) return false

    report.status = 'returned'
    report.returnReason = actor.comment.trim()
    report.updatedAt = nowText()
    addHistory(report, 'returned', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: report.returnReason,
    })
    return true
  }

  function resubmitReport(reportId, actor = {}) {
    const report = getReportById(reportId)
    if (!report || report.status !== 'returned') return false

    report.status = 'pending_review'
    report.returnReason = ''
    report.updatedAt = nowText()
    addHistory(report, 'resubmitted', {
      actorId: actor.actorId,
      actorName: actor.actorName,
      comment: actor.comment ?? '',
    })
    return true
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
    getPublishedPatientReports,
    getPublishedReportById,
    getPatientReportStatus,
    getReportBySource,
    getReportForDoctor,
    getReportsByType,
    getReportsByReviewer,
    getPublicPendingReports,
    createReport,
    generateMdtReportDraft,
    editReport,
    startReview,
    approveReport,
    returnReport,
    resubmitReport,
    publishReport,
    claimReport,
    addConsultationReport,
  }
})
