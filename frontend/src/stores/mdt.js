import { ref } from 'vue'
import { defineStore } from 'pinia'
import { patientMdtConsultations } from '@/mock/patient/mdtCenter'
import { mdtTasks } from '@/mock/doctor/mdtRooms'
import { useReportsStore } from './reports'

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
    createdAt: task.startedAt,
    updatedAt: task.startedAt,
  }
}

const patientSeeds = patientMdtConsultations.map((item) => ({
  ...item,
  taskId: item.taskId ?? item.id,
  taskStatus: item.status,
  reportId: item.reportId ?? '',
  reportStatus: item.reportStatus ?? 'none',
  createdAt: item.invitedAt ?? item.scheduledAt,
  updatedAt: item.invitedAt ?? item.scheduledAt,
}))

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

export const useMdtStore = defineStore('mdt', () => {
  const tasks = ref([...patientSeeds, ...doctorSeeds].map((item) => ({ ...item })))
  const publicMessages = ref(seedPublicMessages.map((item) => ({ ...item })))
  const patientSupplements = ref([])

  function getTask(taskId) {
    return tasks.value.find((item) => item.id === taskId || item.taskId === taskId) ?? null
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
    return setParticipation(target.id, 'accepted')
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
  }) {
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
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    }
    tasks.value.unshift(task)
    return task
  }

  function participationOf(taskId) {
    return getTask(taskId)?.participation ?? ''
  }

  return {
    tasks,
    consultations: tasks,
    publicMessages,
    patientSupplements,
    getTask,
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
    getDoctorPublicDiscussion,
    addDoctorPublicMessage,
    sendPatientMessage,
    addPatientSupplement,
    getPatientSupplements,
    exitRoom,
    completeTask,
    canEnterRoom,
  }
})
