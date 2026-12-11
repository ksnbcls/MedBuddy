/**
 * 患者端会诊中心演示数据（虚构）
 * 沿用医生端 MDT 任务的核心字段，并单独记录患者参与状态。
 * 患者参与状态：invited / accepted / declined / joined / attended / absent
 * 会诊任务状态：scheduled / in_progress / completed / cancelled
 */

import { doctors as doctorDirectory } from './doctors'

function doctorOf(doctorId) {
  return doctorDirectory.find((item) => item.id === doctorId) ?? null
}

const seed = [
  {
    id: 'PMDT-20261212-01',
    taskId: 'MDT-20261212-01',
    patientId: 'P20260001',
    topic: '胸闷症状复查多学科会诊',
    status: 'scheduled',
    participation: 'invited',
    chiefDoctorId: 'D01',
    doctorIds: ['D01', 'D02', 'D03'],
    scheduledAt: '2026-12-12 15:00',
    invitedAt: '2026-12-10 09:20',
    reason: '近期胸闷症状反复，结合肺结节随访结果，需多学科讨论后续检查与随访方案。',
    inviteMessage: '邀请您参加本次多学科会诊，届时可与医生沟通症状变化与检查安排。',
    declineReason: '',
    reportStatus: 'none',
    reportId: '',
  },
  {
    id: 'PMDT-20261215-01',
    taskId: 'MDT-20261215-01',
    patientId: 'P20260001',
    topic: '血压与血脂联合管理会诊',
    status: 'scheduled',
    participation: 'accepted',
    chiefDoctorId: 'D01',
    doctorIds: ['D01', 'D04'],
    scheduledAt: '2026-12-15 10:30',
    invitedAt: '2026-12-09 16:40',
    reason: '近期家庭血压波动，血脂复查结果需要结合用药方案进行综合评估。',
    inviteMessage: '邀请您参加血压与血脂联合管理会诊，请携带近期血压记录。',
    declineReason: '',
    reportStatus: 'none',
    reportId: '',
  },
  {
    id: 'PMDT-20261207-01',
    taskId: 'MDT-20261207-01',
    patientId: 'P20260001',
    topic: '反复胸痛伴气短：冠心病风险评估',
    status: 'in_progress',
    participation: 'accepted',
    chiefDoctorId: 'D01',
    doctorIds: ['D01', 'D02', 'D03', 'D04'],
    scheduledAt: '2026-12-07 09:40',
    invitedAt: '2026-12-06 18:00',
    reason: '反复胸闷、气短 2 周，需心血管、呼吸与影像多学科共同评估。',
    inviteMessage: '邀请您参加本次会诊，医生将结合近期检查结果讨论后续方案。',
    declineReason: '',
    reportStatus: 'pending_review',
    reportId: 'RPT-MDT-MDT-20261207-01',
  },
  {
    id: 'PMDT-20261205-01',
    taskId: 'MDT-20261205-01',
    patientId: 'P20260001',
    topic: '反复胸痛伴气短：冠心病风险评估',
    status: 'completed',
    participation: 'attended',
    chiefDoctorId: 'D01',
    doctorIds: ['D01', 'D02', 'D03'],
    scheduledAt: '2026-12-05 14:00',
    endedAt: '2026-12-05 15:20',
    invitedAt: '2026-12-04 17:30',
    reason: '反复胸闷、气短，需明确冠脉评估与肺结节随访的优先顺序。',
    inviteMessage: '',
    declineReason: '',
    reportStatus: 'none',
    reportId: '',
  },
  {
    id: 'PMDT-20261128-01',
    taskId: 'MDT-20261128-01',
    patientId: 'P20260001',
    topic: '肺结节随访方案会诊',
    status: 'completed',
    participation: 'absent',
    chiefDoctorId: 'D03',
    doctorIds: ['D03', 'D02'],
    scheduledAt: '2026-11-28 11:00',
    endedAt: '2026-11-28 11:45',
    invitedAt: '2026-11-26 10:20',
    reason: '右肺上叶磨玻璃结节随访 6 个月，需讨论复查周期与影像变化。',
    inviteMessage: '',
    declineReason: '',
    reportStatus: 'pending_review',
    reportId: '',
  },
  {
    id: 'PMDT-20261213-02',
    taskId: 'MDT-20261213-02',
    patientId: 'P20260002',
    topic: '甲状腺结节复查多学科会诊',
    status: 'scheduled',
    participation: 'invited',
    chiefDoctorId: 'D02',
    doctorIds: ['D02', 'D03'],
    scheduledAt: '2026-12-13 09:30',
    invitedAt: '2026-12-10 11:15',
    reason: '甲状腺结节复查结果需要结合影像与内分泌意见。',
    inviteMessage: '邀请您参加甲状腺结节复查会诊。',
    declineReason: '',
    reportStatus: 'none',
    reportId: '',
  },
]

export const patientMdtConsultations = seed.map((item) => ({
  ...item,
  chiefDoctor: doctorOf(item.chiefDoctorId),
  doctors: item.doctorIds.map(doctorOf).filter(Boolean),
}))

export const taskStatusLabels = {
  scheduled: '待开始',
  in_progress: '进行中',
  completed: '已完成',
  cancelled: '已取消',
}

export const taskStatusTypes = {
  scheduled: 'info',
  in_progress: 'primary',
  completed: 'success',
  cancelled: 'info',
}

export const participationLabels = {
  invited: '待确认',
  accepted: '已接受',
  declined: '已拒绝',
  joined: '已加入',
  attended: '已参加',
  absent: '未参加',
}

export const participationTypes = {
  invited: 'warning',
  accepted: 'success',
  declined: 'danger',
  joined: 'primary',
  attended: 'success',
  absent: 'info',
}

export const reportStatusLabels = {
  approved: '已签发',
  pending_review: '审核中',
  none: '暂无报告',
}
