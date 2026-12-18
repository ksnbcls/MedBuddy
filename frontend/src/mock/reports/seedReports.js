/**
 * 统一报告种子数据（阶段 1）
 * 由患者端历史报告与医生端 MDT 报告迁移而来，Store 是运行时唯一数据源。
 * 旧页面的 mock 文件暂时保留，作为兼容投影。
 */

import { reports as doctorReports } from '@/mock/doctor/reports'
import { patientReports } from '@/mock/patient/reports'

const now = '2026-12-11 09:00'

function seedHistory(status, reviewerId = 'D01', comment = '') {
  if (status === 'published') {
    return [
      {
        action: 'published',
        actorId: reviewerId,
        actorName: '王医生',
        version: 1,
        at: '2026-12-07 16:30',
        comment: '审核通过并签发。',
      },
    ]
  }
  if (status === 'approved') {
    return [
      {
        action: 'approved',
        actorId: reviewerId,
        actorName: '王医生',
        version: 1,
        at: '2026-12-07 16:10',
        comment,
      },
    ]
  }
  if (status === 'returned') {
    return [
      {
        action: 'returned',
        actorId: reviewerId,
        actorName: '王医生',
        version: 1,
        at: '2026-12-04 10:35',
        comment,
      },
    ]
  }
  return [
    {
      action: 'created',
      actorId: 'AI',
      actorName: 'AI 报告生成器',
      version: 1,
      at: '2026-12-07 11:20',
      comment: '',
    },
  ]
}

const aiReports = patientReports
  .filter((item) => item.type === '问诊报告')
  .map((item, index) => {
    const hasDoctorOpinion = Boolean(item.doctorOpinion)
    const status = hasDoctorOpinion ? 'published' : 'pending_review'
    return {
      reportId: `RPT-AI-${item.id}`,
      reportType: 'ai_consultation',
      patientId: item.patientId,
      doctorId: hasDoctorOpinion ? 'D01' : null,
      reviewerId: hasDoctorOpinion ? 'D01' : null,
      sourceId: `CONSULT-${item.id}`,
      title: item.name,
      content: {
        summary: item.summary,
        sections: [],
        advice: [...item.aiAdvice],
        conclusion: item.doctorOpinion || '',
        followUp: [...item.followUp],
      },
      status,
      version: 1,
      reviewComment: item.doctorOpinion || '',
      returnReason: '',
      createdAt: `${item.date} 09:00`,
      updatedAt: `${item.date} 09:00`,
      reviewedAt: hasDoctorOpinion ? `${item.date} 10:00` : null,
      publishedAt: status === 'published' ? `${item.date} 11:00` : null,
      history: seedHistory(status, 'D01', item.doctorOpinion || ''),
      legacyId: item.id,
      generated: false,
      priority: index === 0 ? '中' : '低',
      department: '心血管内科',
      feeType: 'platform',
      feeAmount: 0,
      feeConfirmedAt: '',
      reviewTasks: [],
    }
  })

const doctorMdtReports = doctorReports.map((item) => {
  const statusMap = {
    待审核: 'pending_review',
    已通过: 'approved',
    已驳回: 'returned',
  }
  const status = statusMap[item.status] ?? 'pending_review'
  const reviewerId = 'D01'
  const paidFees = {
    'CR-20261206-01': 199,
    'CR-20261205-02': 99,
  }
  const feeAmount = paidFees[item.id] ?? 0
  return {
    reportId: `RPT-MDT-${item.mdtId}`,
    reportType: 'mdt_consultation',
    patientId: item.patientId,
    doctorId: 'D01',
    reviewerId,
    sourceId: item.mdtId,
    title: item.name,
    content: {
      summary: item.caseSummary,
      sections: [
        {
          key: 'specialistOpinions',
          title: '专科意见',
          items: item.specialistOpinions.map((opinion) => `${opinion.agent}：${opinion.opinion}`),
        },
        { key: 'discussion', title: '医生讨论', items: [...item.doctorDiscussion] },
        { key: 'risks', title: '风险提示', items: [...item.risks] },
      ],
      advice: [],
      conclusion: item.conclusion,
      followUp: [...item.followUp],
    },
    status,
    version: 1,
    reviewComment: item.reviewOpinion || '',
    returnReason: status === 'returned' ? item.reviewOpinion : '',
    createdAt: item.submittedAt,
    updatedAt: item.reviewedAt || item.submittedAt,
    reviewedAt: item.reviewedAt || null,
    publishedAt: null,
    history: seedHistory(status, reviewerId, item.reviewOpinion || ''),
    legacyId: item.id,
    legacyMdtId: item.mdtId,
    priority: item.priority,
    department: item.department,
    participants: [...item.participants],
    feeType: feeAmount > 0 ? 'paid' : 'free',
    feeAmount,
    feeConfirmedAt: item.submittedAt,
    reviewTasks: [],
  }
})

const patientOnlyMdt = patientReports
  .filter((item) => item.type === '会诊报告' && !item.id.startsWith('PR-20261207'))
  .map((item) => ({
    reportId: `RPT-MDT-${item.id}`,
    reportType: 'mdt_consultation',
    patientId: item.patientId,
    doctorId: 'D01',
    reviewerId: 'D01',
    sourceId: 'MDT-20260712-01',
    title: item.name,
    content: {
      summary: item.summary,
      sections: [{ key: 'participants', title: '参与专家', items: [...item.participants] }],
      advice: [...item.aiAdvice],
      conclusion: item.doctorOpinion,
      followUp: [...item.followUp],
    },
    status: 'published',
    version: 1,
    reviewComment: item.doctorOpinion,
    returnReason: '',
    createdAt: `${item.date} 09:40`,
    updatedAt: item.reviewedAt,
    reviewedAt: item.reviewedAt,
    publishedAt: item.reviewedAt,
    history: seedHistory('published', 'D01'),
    legacyId: item.id,
    priority: '中',
    department: '心血管内科',
    participants: [...item.participants],
    feeType: item.id === 'PR-20261207-04' ? 'paid' : 'free',
    feeAmount: item.id === 'PR-20261207-04' ? 199 : 0,
    feeConfirmedAt: item.reviewedAt,
    reviewTasks: [],
  }))

export const seedReports = [...aiReports, ...doctorMdtReports, ...patientOnlyMdt]

export const REPORT_SOURCE_NOTE = `统一报告种子生成于 ${now}`
