import { ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { patientMdtConsultations } from '@/mock/patient/mdtCenter'
import { mdtTasks } from '@/mock/doctor/mdtRooms'
import { useReportsStore } from './reports'
import { useAuditStore } from './audit'

export const MDT_STORE_KEY = 'medbuddy:mdt-store-v1'

function resolveStorage() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) return window.localStorage
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) return globalThis.localStorage
    return null
  } catch {
    return null
  }
}

function clone(value) {
  return value === undefined ? undefined : JSON.parse(JSON.stringify(value))
}

function readJson(key, fallback) {
  try {
    const raw = resolveStorage()?.getItem(key)
    const parsed = raw ? JSON.parse(raw) : null
    return parsed ?? clone(fallback)
  } catch {
    return clone(fallback)
  }
}

function writeJson(key, value) {
  try {
    resolveStorage()?.setItem(key, JSON.stringify(value))
  } catch {
    // localStorage 不可用时仅保留内存状态
  }
}

const doctorTaskStatus = {
  待开始: 'scheduled',
  进行中: 'in_progress',
  已完成: 'completed',
  已归档: 'completed',
}

function canonicalFromDoctorTask(task) {
  return {
    id: task.id,
    taskId: task.id,
    patientId: task.patientId,
    topic: task.topic,
    status: doctorTaskStatus[task.status] ?? 'scheduled',
    taskStatus: doctorTaskStatus[task.status] ?? 'scheduled',
    participation: 'invited',
    chiefDoctorId: task.initiatorId,
    doctorIds: task.doctors.map((doctor) => doctor.id),
    doctors: task.doctors,
    scheduledAt: task.startedAt,
    invitedAt: task.startedAt,
    reason: task.chiefComplaint,
    inviteMessage: '',
    declineReason: '',
    reportStatus: task.reportStatus ?? 'none',
    reportId: task.reportId ?? '',
    feeType: 'free',
    feeAmount: 0,
    feeConfirmedAmount: 0,
    feeConfirmedAt: task.endedAt || task.startedAt,
    feeRevision: 0,
    collaborationStatus: task.status === '已完成' ? 'awaiting_review' : 'idle',
    aiStep: task.status === '已完成' ? 4 : 0,
    aiRound: 0,
    archivedAt: '',
    archivedBy: '',
    archivedVersion: null,
    createdAt: task.startedAt,
    updatedAt: task.startedAt,
  }
}

const patientSeedFees = {
  'PMDT-20261212-01': { feeType: 'paid', feeAmount: 199 },
  'PMDT-20261215-01': { feeType: 'free', feeAmount: 0 },
  'PMDT-20261207-01': { feeType: 'paid', feeAmount: 299 },
  'PMDT-20261205-01': { feeType: 'free', feeAmount: 0 },
  'PMDT-20261128-01': { feeType: 'free', feeAmount: 0 },
  'PMDT-20261213-02': { feeType: 'free', feeAmount: 0 },
}

const patientSeeds = patientMdtConsultations.map((item) => {
  const fee = patientSeedFees[item.id] ?? { feeType: 'free', feeAmount: 0 }
  const confirmed = ['accepted', 'joined', 'attended'].includes(item.participation)
  return {
    ...item,
    taskId: item.taskId ?? item.id,
    taskStatus: item.status,
    reportId: item.reportId ?? '',
    reportStatus: item.reportStatus ?? 'none',
    feeType: fee.feeType,
    feeAmount: fee.feeAmount,
    feeConfirmedAmount: confirmed ? fee.feeAmount : null,
    feeConfirmedAt: confirmed ? item.invitedAt ?? item.scheduledAt : '',
    feeRevision: 0,
    collaborationStatus: item.status === 'completed' ? 'awaiting_review' : 'idle',
    aiStep: item.status === 'completed' ? 4 : 0,
    aiRound: 0,
    archivedAt: '',
    archivedBy: '',
    archivedVersion: null,
    createdAt: item.invitedAt ?? item.scheduledAt,
    updatedAt: item.invitedAt ?? item.scheduledAt,
  }
})

const existingTaskIds = new Set(patientSeeds.map((item) => item.taskId))
const doctorSeeds = mdtTasks
  .filter((task) => !existingTaskIds.has(task.id))
  .map(canonicalFromDoctorTask)

const seedPublicMessages = mdtTasks.flatMap((task) =>
  (task.messages ?? [])
    .filter((message) => message.type === 'doctor')
    .map((message) => ({
      id: `PUB-${message.id}`,
      messageId: message.id,
      taskId: task.id,
      senderId: message.doctorId,
      senderName: message.name,
      senderRole: 'doctor',
      senderDepartment: message.department,
      content: message.content,
      messageType: 'doctor_public',
      visibility: 'doctor_public',
      createdAt: `${task.startedAt.slice(0, 10)} ${message.time}`,
    })),
)

const seedRawMessages = []

mdtTasks.forEach((task) => {
  const date = String(task.startedAt ?? '').slice(0, 10)
  ;(task.messages ?? []).forEach((message) => {
    const isAi = ['main_agent', 'specialist_agent'].includes(message.type)
    seedRawMessages.push({
      id: `RAW-${message.id}`,
      messageId: message.id,
      taskId: task.id,
      senderId: isAi ? message.agentId ?? 'AI' : message.doctorId ?? '',
      senderName: message.name ?? '未知发言人',
      senderRole: isAi ? 'ai' : 'doctor',
      senderDepartment: message.department ?? (isAi ? 'AI 协作' : ''),
      content: message.content,
      rawContent: '',
      contentOrigin: isAi ? 'ai_public' : 'typed',
      messageType: isAi ? 'ai_public' : 'doctor_public',
      visibility: 'doctor_public',
      occurredAt: `${date} ${message.time}`,
      createdAt: `${date} ${message.time}`,
      agentName: isAi ? message.name : '',
    })
  })
})

seedRawMessages.push(
  {
    id: 'RAW-ASR-20261207-01-1',
    messageId: 'ASR-20261207-01-1',
    taskId: 'MDT-20261207-01',
    senderId: 'D02',
    senderName: '李主任',
    senderRole: 'doctor',
    senderDepartment: '呼吸内科',
    content: '语音转写：结节边界清晰、密度均匀，建议六个月后复查胸部 CT。',
    rawContent: '语音转写：结节边界清晰、密度均匀，建议六个月后复查胸部 CT。',
    contentOrigin: 'asr',
    messageType: 'asr',
    visibility: 'doctor_public',
    occurredAt: '2026-12-07 09:45',
    createdAt: '2026-12-07 09:46',
    agentName: '',
  },
  {
    id: 'RAW-ASR-20261207-01-2',
    messageId: 'ASR-20261207-01-2',
    taskId: 'MDT-20261207-01',
    senderId: 'D01',
    senderName: '王医生',
    senderRole: 'doctor',
    senderDepartment: '心血管内科',
    content: '修正后记录：建议优先完善冠脉 CTA，排除显著狭窄后再决定是否造影。',
    rawContent: '语音转写：建议先做冠脉，排除了狭窄再说要不要造影。',
    contentOrigin: 'corrected',
    messageType: 'asr_corrected',
    visibility: 'doctor_public',
    occurredAt: '2026-12-07 09:58',
    createdAt: '2026-12-07 09:59',
    agentName: '',
  },
  {
    id: 'RAW-ASR-20261207-02-1',
    messageId: 'ASR-20261207-02-1',
    taskId: 'MDT-20261207-02',
    senderId: 'D05',
    senderName: '孙主任',
    senderRole: 'doctor',
    senderDepartment: '肾内科',
    content: '语音转写：先停用可能影响肾脏灌注的药物，三天后复查肌酐和血钾。',
    rawContent: '语音转写：先停用可能影响肾脏灌注的药物，三天后复查肌酐和血钾。',
    contentOrigin: 'asr',
    messageType: 'asr',
    visibility: 'doctor_public',
    occurredAt: '2026-12-07 10:16',
    createdAt: '2026-12-07 10:17',
    agentName: '',
  },
)

const patientOnlyRawSeeds = [
  {
    taskId: 'MDT-20261205-01',
    date: '2026-12-05',
    messages: [
      {
        senderId: 'D01',
        senderName: '王医生',
        senderRole: 'doctor',
        department: '心血管内科',
        time: '14:02',
        content: '患者活动后胸闷明显，先完善冠脉 CTA，同时按计划随访肺结节。',
        origin: 'typed',
      },
      {
        senderId: 'A-CARDIO',
        senderName: '心血管智能体',
        senderRole: 'ai',
        department: '心血管内科',
        time: '14:05',
        content: '公开意见：建议优先完成冠脉 CTA，排除显著狭窄后再评估抗血小板治疗。',
        origin: 'ai_public',
      },
      {
        senderId: 'D03',
        senderName: '赵主任',
        senderRole: 'doctor',
        department: '医学影像科',
        time: '14:08',
        content: '修正后记录：结节建议六个月复查，CTA 与随访可以并行安排。',
        rawContent: '语音转写：结节半年复查，CTA 跟随访可以一起做。',
        origin: 'corrected',
      },
    ],
  },
  {
    taskId: 'MDT-20261128-01',
    date: '2026-11-28',
    messages: [
      {
        senderId: 'D03',
        senderName: '赵主任',
        senderRole: 'doctor',
        department: '医学影像科',
        time: '11:05',
        content: '结节形态稳定，建议按年度随访胸部 CT。',
        origin: 'typed',
      },
      {
        senderId: 'D02',
        senderName: '李主任',
        senderRole: 'doctor',
        department: '呼吸内科',
        time: '11:12',
        content: '语音转写：患者没有吸烟史，结节一年稳定，可以继续年度随访。',
        origin: 'asr',
      },
    ],
  },
]

patientOnlyRawSeeds.forEach((item) => {
  item.messages.forEach((message, index) => {
    seedRawMessages.push({
      id: `RAW-P-${item.taskId}-${index + 1}`,
      messageId: `PM-${item.taskId}-${index + 1}`,
      taskId: item.taskId,
      senderId: message.senderId,
      senderName: message.senderName,
      senderRole: message.senderRole,
      senderDepartment: message.department,
      content: message.content,
      rawContent: message.rawContent ?? (message.origin === 'asr' ? message.content : ''),
      contentOrigin: message.origin,
      messageType: message.origin === 'ai_public' ? 'ai_public' : 'doctor_public',
      visibility: 'doctor_public',
      occurredAt: `${item.date} ${message.time}`,
      createdAt: `${item.date} ${message.time}`,
      agentName: message.senderRole === 'ai' ? message.senderName : '',
    })
  })
})

const seedTasks = [...patientSeeds, ...doctorSeeds]

function normalizeTask(task) {
  const feeAmount = Number(task.feeAmount ?? 0)
  const feeType = task.feeType ?? (feeAmount > 0 ? 'paid' : 'free')
  const confirmed =
    Boolean(task.feeConfirmedAt) ||
    ['accepted', 'joined', 'attended'].includes(task.participation)
  return {
    ...task,
    feeType,
    feeAmount,
    feeConfirmedAmount:
      task.feeConfirmedAmount !== undefined
        ? task.feeConfirmedAmount
        : confirmed
          ? feeAmount
          : null,
    feeConfirmedAt:
      task.feeConfirmedAt ??
      (confirmed ? task.invitedAt ?? task.scheduledAt ?? task.createdAt ?? '' : ''),
    feeRevision: Number(task.feeRevision ?? 0),
    collaborationStatus: task.collaborationStatus ?? 'idle',
    aiStep: Number(task.aiStep ?? 0),
    aiRound: Number(task.aiRound ?? 0),
    archivedAt: task.archivedAt ?? '',
    archivedBy: task.archivedBy ?? '',
    archivedVersion: task.archivedVersion ?? null,
    reportStatus: task.reportStatus ?? 'none',
    reportId: task.reportId ?? '',
    stage: Number(task.stage ?? 1),
    summaries: Array.isArray(task.summaries) ? clone(task.summaries) : [],
    dispatches: Array.isArray(task.dispatches) ? clone(task.dispatches) : [],
    finalOpinions: Array.isArray(task.finalOpinions) ? clone(task.finalOpinions) : [],
    messages: Array.isArray(task.messages) ? clone(task.messages) : [],
    aiAnalysis: task.aiAnalysis ?? null,
  }
}

function normalizeMessage(message, fallbackKind = 'public') {
  const role =
    message.senderRole ??
    (fallbackKind === 'raw' && message.type === 'doctor' ? 'doctor' : 'system')
  return {
    ...message,
    id: message.id ?? `MSG-${message.taskId ?? 'UNKNOWN'}-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
    taskId: message.taskId ?? '',
    senderRole: role,
    senderName: message.senderName ?? message.name ?? '未知发言人',
    senderDepartment: message.senderDepartment ?? message.department ?? '',
    content: message.content ?? '',
    rawContent: message.rawContent ?? '',
    contentOrigin:
      message.contentOrigin ??
      (message.messageType === 'asr'
        ? 'asr'
        : message.messageType === 'ai_public'
          ? 'ai_public'
          : 'typed'),
    messageType: message.messageType ?? 'doctor_public',
    visibility: message.visibility ?? 'doctor_public',
    occurredAt: message.occurredAt ?? message.createdAt ?? '',
    createdAt: message.createdAt ?? '',
    agentName: message.agentName ?? '',
  }
}

function normalizeWorkspaceTask(task) {
  return {
    ...task,
    stage: Number(task.stage ?? 1),
    summaries: Array.isArray(task.summaries) ? clone(task.summaries) : [],
    dispatches: Array.isArray(task.dispatches) ? clone(task.dispatches) : [],
    finalOpinions: Array.isArray(task.finalOpinions) ? clone(task.finalOpinions) : [],
    messages: Array.isArray(task.messages) ? clone(task.messages) : [],
    collaborationStatus: task.collaborationStatus ?? 'idle',
    aiStep: Number(task.aiStep ?? 0),
    aiRound: Number(task.aiRound ?? 0),
    aiAnalysis: task.aiAnalysis ?? null,
    archivedAt: task.archivedAt ?? '',
    archivedBy: task.archivedBy ?? '',
    archivedVersion: task.archivedVersion ?? null,
    feeType: task.feeType ?? 'free',
    feeAmount: Number(task.feeAmount ?? 0),
    feeConfirmedAmount:
      task.feeConfirmedAmount === undefined ? null : task.feeConfirmedAmount,
    feeConfirmedAt: task.feeConfirmedAt ?? '',
    consultationEnded: Boolean(task.consultationEnded),
    endedAt: task.endedAt ?? '',
  }
}

export const useMdtStore = defineStore('mdt', () => {
  const persisted = readJson(MDT_STORE_KEY, null)
  const persistedTasks = Array.isArray(persisted)
    ? persisted
    : Array.isArray(persisted?.tasks)
      ? persisted.tasks
      : null
  const tasks = ref(
    persistedTasks?.length
      ? persistedTasks.map(normalizeTask)
      : seedTasks.map(normalizeTask),
  )
  const publicMessages = ref(
    Array.isArray(persisted?.publicMessages)
      ? persisted.publicMessages.map((item) => normalizeMessage(item, 'public'))
      : seedPublicMessages.map((item) => normalizeMessage(item, 'public')),
  )
  const rawMessages = ref(
    Array.isArray(persisted?.rawMessages)
      ? persisted.rawMessages.map((item) => normalizeMessage(item, 'raw'))
      : seedRawMessages.map((item) => normalizeMessage(item, 'raw')),
  )
  const patientSupplements = ref(
    Array.isArray(persisted?.patientSupplements)
      ? clone(persisted.patientSupplements)
      : [],
  )
  const doctorWorkspace = ref(
    Array.isArray(persisted?.doctorWorkspace)
      ? persisted.doctorWorkspace.map(normalizeWorkspaceTask)
      : [],
  )

  watch(
    [tasks, publicMessages, rawMessages, patientSupplements, doctorWorkspace],
    () => {
      writeJson(MDT_STORE_KEY, {
        version: 1,
        tasks: tasks.value,
        publicMessages: publicMessages.value,
        rawMessages: rawMessages.value,
        patientSupplements: patientSupplements.value,
        doctorWorkspace: doctorWorkspace.value,
      })
    },
    { deep: true },
  )

  function getTask(taskId) {
    return tasks.value.find((item) => item.id === taskId || item.taskId === taskId) ?? null
  }

  function setDoctorWorkspace(workspace) {
    const snapshot = (Array.isArray(workspace) ? workspace : []).map(normalizeWorkspaceTask)
    doctorWorkspace.value = snapshot
    const fields = [
      'stage',
      'summaries',
      'dispatches',
      'finalOpinions',
      'messages',
      'collaborationStatus',
      'aiStep',
      'aiRound',
      'aiAnalysis',
      'archivedAt',
      'archivedBy',
      'archivedVersion',
      'consultationEnded',
      'endedAt',
    ]
    snapshot.forEach((localTask) => {
      const target = getTask(localTask.id)
      if (!target) return
      fields.forEach((field) => {
        if (localTask[field] !== undefined) {
          target[field] = clone(localTask[field])
        }
      })
    })
    return true
  }

  function forPatient(patientId) {
    return tasks.value.filter((item) => item.patientId === patientId)
  }

  function forDoctor(doctorId) {
    return tasks.value.filter(
      (item) => item.chiefDoctorId === doctorId || item.doctorIds?.includes(doctorId),
    )
  }

  function getInvitations(patientId) {
    return forPatient(patientId)
      .filter((item) => item.participation === 'invited' && item.taskStatus === 'scheduled')
      .sort((a, b) => a.scheduledAt.localeCompare(b.scheduledAt))
  }

  function getUpcoming(patientId) {
    return forPatient(patientId)
      .filter(
        (item) =>
          ['scheduled', 'in_progress'].includes(item.taskStatus) &&
          ['accepted', 'joined'].includes(item.participation),
      )
      .sort((a, b) => a.scheduledAt.localeCompare(b.scheduledAt))
  }

  function getHistory(patientId) {
    return forPatient(patientId)
      .filter((item) => ['completed', 'cancelled'].includes(item.taskStatus))
      .sort((a, b) => b.scheduledAt.localeCompare(a.scheduledAt))
  }

  function setParticipation(consultationId, participation) {
    const target = tasks.value.find((item) => item.id === consultationId)
    if (!target) return false
    target.participation = participation
    target.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    return true
  }

  function acceptInvitation(consultationId) {
    const target = getTask(consultationId)
    if (!target || target.participation !== 'invited') return false
    const now = new Date().toISOString().slice(0, 16).replace('T', ' ')
    target.feeConfirmedAmount = Number(target.feeAmount ?? 0)
    target.feeConfirmedAt = now
    target.updatedAt = now
    useAuditStore().pushLog({
      module: 'MDT 会诊',
      action: '患者确认收费方案',
      target: `${target.topic} · ${target.taskId}`,
      operator: '患者',
      role: '患者',
      detail: `确认${target.feeType === 'paid' ? '收费' : '免费'}方案，金额 ¥${Number(target.feeConfirmedAmount).toFixed(2)}。`,
    })
    return setParticipation(target.id, 'accepted')
  }

  function confirmFee(taskId, patientId) {
    const target = getTask(taskId)
    if (!target || target.patientId !== patientId) return false
    if (!['scheduled', 'in_progress'].includes(target.taskStatus)) return false
    const now = new Date().toISOString().slice(0, 16).replace('T', ' ')
    target.feeConfirmedAmount = Number(target.feeAmount ?? 0)
    target.feeConfirmedAt = now
    target.updatedAt = now
    useAuditStore().pushLog({
      module: 'MDT 会诊',
      action: '患者确认收费方案',
      target: `${target.topic} · ${target.taskId}`,
      operator: '患者',
      role: '患者',
      detail: `重新确认收费方案，金额 ¥${Number(target.feeConfirmedAmount).toFixed(2)}。`,
    })
    return true
  }

  function adjustMdtFee(taskId, { feeType, feeAmount }, actor = {}) {
    const target = getTask(taskId)
    if (!target || ['completed', 'cancelled'].includes(target.taskStatus)) return false
    const nextType = feeType === 'paid' ? 'paid' : 'free'
    const nextAmount = nextType === 'paid' ? Number(feeAmount) : 0
    if (nextType === 'paid' && (!Number.isFinite(nextAmount) || nextAmount <= 0)) return false
    if (target.feeConfirmedAt && Number(target.feeAmount) === nextAmount && target.feeType === nextType) {
      return false
    }
    const previous = Number(target.feeAmount ?? 0)
    target.feeType = nextType
    target.feeAmount = nextAmount
    target.feeConfirmedAmount = null
    target.feeConfirmedAt = ''
    target.feeRevision = (target.feeRevision ?? 0) + 1
    target.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    useAuditStore().pushLog({
      module: 'MDT 会诊',
      action: '调整收费方案',
      target: `${target.topic} · ${target.taskId}`,
      operator: actor.operator ?? '主治医生',
      role: actor.role ?? '医生',
      detail: `原金额 ¥${previous.toFixed(2)}，新方案：${nextType === 'paid' ? `收费 ¥${nextAmount.toFixed(2)}` : '免费'}。已清除原确认，需患者重新确认。`,
    })
    return true
  }

  function declineInvitation(consultationId, reason = '') {
    const target = getTask(consultationId)
    if (!target || target.participation !== 'invited') return false
    target.declineReason = reason
    return setParticipation(target.id, 'declined')
  }

  function joinRoom(consultationId) {
    const target = getTask(consultationId)
    if (!target || !['accepted', 'joined'].includes(target.participation)) return false
    if (!target.feeConfirmedAt) return false
    return setParticipation(target.id, 'joined')
  }

  function canViewReport(consultation) {
    return consultation.taskStatus === 'completed' && consultation.reportStatus === 'approved'
  }

  function getPublicMessages(taskId, patientId) {
    const task = getTask(taskId)
    if (!task || task.patientId !== patientId) return []
    return publicMessages.value
      .filter(
        (message) =>
          (message.taskId === task.taskId || message.taskId === task.id) &&
          !['ai_internal', 'ai_public_pending'].includes(message.messageType),
      )
      .slice()
      .sort((a, b) => a.createdAt.localeCompare(b.createdAt))
  }

  function addDoctorPublicMessage(taskId, { doctorId, name, department, content, messageId }) {
    const task = getTask(taskId)
    if (!task) return null
    const message = {
      id: `MSG-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
      messageId: messageId || '',
      taskId: task.taskId,
      senderId: doctorId,
      senderName: name,
      senderRole: 'doctor',
      senderDepartment: department,
      content,
      messageType: 'doctor_public',
      visibility: 'doctor_public',
      createdAt: new Date().toISOString().slice(0, 16).replace('T', ' '),
    }
    publicMessages.value.push(message)
    return message
  }

  function sendPatientMessage(taskId, patientId, content) {
    const task = getTask(taskId)
    if (!task || task.patientId !== patientId || !content.trim()) return null
    if (!['scheduled', 'in_progress'].includes(task.taskStatus)) return null
    const message = {
      id: `MSG-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
      taskId: task.taskId,
      senderId: patientId,
      senderName: '患者',
      senderRole: 'patient',
      content: content.trim(),
      messageType: 'patient_public',
      visibility: 'patient_public',
      createdAt: new Date().toISOString().slice(0, 16).replace('T', ' '),
    }
    publicMessages.value.push(message)
    return message
  }

  function addPatientSupplement(taskId, patientId, payload) {
    const task = getTask(taskId)
    if (!task || task.patientId !== patientId) return null
    const supplement = {
      id: `SUP-${Date.now()}`,
      taskId: task.taskId,
      patientId,
      symptoms: payload.symptoms?.trim() ?? '',
      change: payload.change?.trim() ?? '',
      attachmentName: payload.attachmentName ?? '',
      createdAt: new Date().toISOString().slice(0, 16).replace('T', ' '),
    }
    patientSupplements.value.push(supplement)
    return supplement
  }

  function getPatientSupplements(taskId, patientId) {
    const task = getTask(taskId)
    if (!task || task.patientId !== patientId) return []
    return patientSupplements.value.filter(
      (item) => item.taskId === task.taskId || item.taskId === task.id,
    )
  }

  function exitRoom(taskId, patientId) {
    const task = getTask(taskId)
    if (!task || task.patientId !== patientId) return false
    if (task.participation === 'joined') task.participation = 'accepted'
    return true
  }

  function getDoctorPublicDiscussion(taskId, patientId, pageMessages = []) {
    const task = getTask(taskId)
    if (!task || task.patientId !== patientId) return []
    const sourceId = task.taskId || task.id
    const candidates = [
      ...pageMessages
        .filter((message) => message?.type === 'doctor' && message.content?.trim())
        .map((message) => ({
          messageId: String(message.id ?? '').replace(/^PUB-/, ''),
          content: message.content.trim(),
          source: 'page',
        })),
      ...publicMessages.value
        .filter(
          (message) =>
            (message.taskId === sourceId || message.taskId === task.id) &&
            message.senderRole === 'doctor' &&
            message.messageType === 'doctor_public' &&
            message.content?.trim(),
        )
        .map((message) => ({
          messageId: String(message.messageId || message.id || '').replace(/^PUB-/, ''),
          content: message.content.trim(),
          source: 'store',
        })),
    ]

    const seen = new Set()
    return candidates.filter((message) => {
      if (!message.messageId || seen.has(message.messageId)) return false
      seen.add(message.messageId)
      return true
    })
  }

  function getRawConversationMessages(taskId) {
    const task = getTask(taskId)
    if (!task) return []
    const sourceId = task.taskId || task.id
    const fromRaw = rawMessages.value
      .filter((message) => message.taskId === sourceId || message.taskId === task.id)
      .map((message) => ({
        ...message,
        occurredAt: message.occurredAt || message.createdAt,
      }))
    const seen = new Set(fromRaw.map((message) => message.messageId).filter(Boolean))

    const fromPublic = publicMessages.value
      .filter(
        (message) =>
          (message.taskId === sourceId || message.taskId === task.id) &&
          !['ai_internal', 'ai_public_pending'].includes(message.messageType) &&
          message.content?.trim(),
      )
      .map((message) => ({
        id: `PUBRAW-${message.id}`,
        messageId: message.messageId || message.id,
        taskId: sourceId,
        senderId: message.senderId || '',
        senderName: message.senderName || '系统',
        senderRole: message.senderRole || 'system',
        senderDepartment: message.senderDepartment || '',
        content: message.content,
        rawContent: '',
        contentOrigin: message.senderRole === 'ai' ? 'ai_public' : 'typed',
        messageType: message.messageType || 'doctor_public',
        visibility: message.visibility || 'doctor_public',
        occurredAt: message.createdAt,
        createdAt: message.createdAt,
        agentName: message.senderRole === 'ai' ? message.senderName : '',
      }))
      .filter((message) => {
        if (message.messageId && seen.has(message.messageId)) return false
        if (message.messageId) seen.add(message.messageId)
        return !['ai_internal', 'ai_public_pending'].includes(message.messageType)
      })

    return [...fromRaw, ...fromPublic].sort((a, b) =>
      String(a.occurredAt || a.createdAt).localeCompare(String(b.occurredAt || b.createdAt)),
    )
  }

  function completeTask(taskId, reportDraft = null) {
    const task = getTask(taskId)
    if (!task || task.taskStatus === 'cancelled') return false

    const reportsStore = useReportsStore()
    const sourceId = task.taskId || task.id
    let report = reportsStore.getReportBySource('mdt_consultation', sourceId)
    if (report && report.patientId !== task.patientId) report = null
    if (!report) {
      const fallback = buildMdtReportDraft(task)
      report = reportsStore.generateMdtReportDraft({
        taskId: sourceId,
        patientId: task.patientId,
        doctorId: reportDraft?.doctorId || task.initiatorId || task.chiefDoctorId,
        reviewerId:
          reportDraft?.reviewerId || task.initiatorId || task.chiefDoctorId,
        title: reportDraft?.title || fallback.title,
        content: reportDraft?.content || fallback.content,
        feeType: reportDraft?.feeType ?? task.feeType ?? 'free',
        feeAmount:
          reportDraft?.feeAmount ??
          (task.feeConfirmedAmount ?? task.feeAmount ?? 0),
        feeConfirmedAt: reportDraft?.feeConfirmedAt ?? task.feeConfirmedAt ?? '',
      })
    }

    if (!report) return false

    const now = new Date().toISOString().slice(0, 16).replace('T', ' ')
    if (task.taskStatus !== 'completed') {
      task.taskStatus = 'completed'
      task.status = 'completed'
      task.endedAt = now
    }
    task.reportId = report.reportId
    task.reportStatus = report.status
    return true
  }

  function buildMdtReportDraft(task) {
    const sourceId = task.taskId || task.id
    const discussion = getDoctorPublicDiscussion(task.id, task.patientId)
      .slice(-6)
      .map((message) => message.content)

    const doctors = (task.doctors ?? []).map(
      (doctor) => `${doctor.name} · ${doctor.department}`,
    )

    return {
      title: `${task.topic} · MDT 会诊报告`,
      content: {
        summary:
          task.reason ||
          `本次多学科会诊围绕“${task.topic}”完成讨论，报告内容待医生补充确认。`,
        sections: [
          { key: 'mdtTask', title: '会诊任务', items: [`任务编号：${sourceId}`] },
          { key: 'participants', title: '参与专家', items: doctors },
          ...(discussion.length
            ? [{ key: 'publicDiscussion', title: '医生公开讨论摘要', items: discussion }]
            : []),
        ],
        advice: [],
        conclusion: '综合会诊结论待医生审核确认。',
        followUp: ['具体随访计划待医生审核确认。'],
      },
    }
  }

  function canEnterRoom(taskId, patientId) {
    const task = getTask(taskId)
    return Boolean(
      task &&
        task.patientId === patientId &&
        ['accepted', 'joined'].includes(task.participation) &&
        Boolean(task.feeConfirmedAt) &&
        ['scheduled', 'in_progress'].includes(task.taskStatus),
    )
  }

  function createTask({
    patientId,
    topic,
    reason,
    scheduledAt,
    inviteMessage = '',
    doctorIds = [],
    chiefDoctorId = 'D01',
    feeType = 'free',
    feeAmount = 0,
    summary = '',
  }) {
    const nextFeeType = feeType === 'paid' ? 'paid' : 'free'
    const nextFeeAmount = nextFeeType === 'paid' ? Number(feeAmount) : 0
    if (nextFeeType === 'paid' && (!Number.isFinite(nextFeeAmount) || nextFeeAmount <= 0)) {
      return null
    }
    const now = new Date()
    const pad = (value) => String(value).padStart(2, '0')
    const date = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`
    const sequence = String(tasks.value.length + 1).padStart(2, '0')
    const id = `MDT-${date}-${sequence}`
    const task = {
      id,
      taskId: id,
      patientId,
      topic,
      status: 'scheduled',
      taskStatus: 'scheduled',
      participation: 'invited',
      chiefDoctorId,
      doctorIds: [...new Set([chiefDoctorId, ...doctorIds])],
      scheduledAt,
      invitedAt: `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`,
      reason,
      inviteMessage,
      declineReason: '',
      reportStatus: 'none',
      reportId: '',
      feeType: nextFeeType,
      feeAmount: nextFeeAmount,
      feeConfirmedAmount: null,
      feeConfirmedAt: '',
      feeRevision: 0,
      chiefComplaint: summary,
      collaborationStatus: 'idle',
      aiStep: 0,
      aiRound: 0,
      archivedAt: '',
      archivedBy: '',
      archivedVersion: null,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    }
    tasks.value.unshift(task)
    return task
  }

  function participationOf(taskId) {
    return getTask(taskId)?.participation ?? ''
  }

  function beginCollaboration(taskId) {
    const task = getTask(taskId)
    if (!task || ['completed', 'cancelled'].includes(task.taskStatus)) return false
    if (!['idle'].includes(task.collaborationStatus ?? 'idle')) return false
    if (!task.feeConfirmedAt) return false
    task.collaborationStatus = 'pending'
    task.endedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    task.updatedAt = task.endedAt
    return true
  }

  function setCollaborationStatus(taskId, status) {
    const task = getTask(taskId)
    if (!task) return false
    task.collaborationStatus = status
    task.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    return true
  }

  function startAiCollaboration(taskId) {
    const task = getTask(taskId)
    if (!task || !['pending', 'revising'].includes(task.collaborationStatus)) return false
    task.collaborationStatus = 'analyzing'
    task.aiStep = 1
    task.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    return true
  }

  function setAiStep(taskId, step) {
    const task = getTask(taskId)
    if (!task) return false
    task.aiStep = step
    task.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    return true
  }

  function finishAiCollaboration(taskId) {
    const task = getTask(taskId)
    if (!task || task.collaborationStatus !== 'analyzing') return false
    task.collaborationStatus = 'awaiting_review'
    task.aiStep = 4
    task.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    return true
  }

  function requestAiRediscussion(taskId) {
    const task = getTask(taskId)
    if (!task || task.collaborationStatus !== 'awaiting_review') return false
    task.collaborationStatus = 'revising'
    task.aiRound = (task.aiRound ?? 0) + 1
    task.aiStep = 0
    task.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    return true
  }

  function confirmCollaboration(taskId, reportDraft = null) {
    const task = getTask(taskId)
    if (!task || task.collaborationStatus !== 'awaiting_review') return false
    if (!task.feeConfirmedAt) return false
    if (!completeTask(taskId, reportDraft)) return false
    const reportsStore = useReportsStore()
    const sourceId = task.taskId || task.id
    const report = reportsStore.getReportBySource('mdt_consultation', sourceId)
    if (!report) return false
    reportsStore.completeMdtReview(report.reportId, {
      doctorId: task.initiatorId || task.chiefDoctorId || '',
      actorName: reportDraft?.confirmedBy || task.chiefDoctor?.name || '主治医生',
      comment: reportDraft?.reviewComment || '主治医生确认最终综合意见，MDT 正式报告审核完成。',
      feeType: task.feeType,
      feeAmount: task.feeConfirmedAmount ?? task.feeAmount,
      feeConfirmedAt: task.feeConfirmedAt,
    })
    task.reportStatus = report.status
    task.collaborationStatus = 'confirmed'
    task.aiStep = 5
    task.updatedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    return true
  }

  function archiveCollaboration(taskId, doctorId, version) {
    const task = getTask(taskId)
    if (!task || task.collaborationStatus !== 'confirmed') return false
    task.collaborationStatus = 'archived'
    task.archivedAt = new Date().toISOString().slice(0, 16).replace('T', ' ')
    task.archivedBy = doctorId || ''
    task.archivedVersion = version ?? null
    task.aiStep = 6
    task.updatedAt = task.archivedAt
    return true
  }

  return {
    tasks,
    consultations: tasks,
    publicMessages,
    rawMessages,
    doctorWorkspace,
    patientSupplements,
    getTask,
    setDoctorWorkspace,
    forPatient,
    forDoctor,
    getInvitations,
    getUpcoming,
    getHistory,
    acceptInvitation,
    declineInvitation,
    joinRoom,
    canViewReport,
    createTask,
    participationOf,
    setParticipation,
    getPublicMessages,
    getRawConversationMessages,
    getDoctorPublicDiscussion,
    addDoctorPublicMessage,
    sendPatientMessage,
    addPatientSupplement,
    getPatientSupplements,
    exitRoom,
    confirmFee,
    adjustMdtFee,
    completeTask,
    canEnterRoom,
    beginCollaboration,
    setCollaborationStatus,
    startAiCollaboration,
    setAiStep,
    finishAiCollaboration,
    requestAiRediscussion,
    confirmCollaboration,
    archiveCollaboration,
  }
})
