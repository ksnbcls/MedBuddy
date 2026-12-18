<script setup>
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Top } from '@element-plus/icons-vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { getPatientById, patients } from '@/mock/doctor/patients'
import {
  currentDoctor,
  currentDoctorId,
  inviteDoctors,
  mdtTasks,
} from '@/mock/doctor/mdtRooms'
import { getAiFollowUpReply, getAiPanel } from '@/mock/doctor/mdtAi'
import { buildMdtCollaboration, COLLAB_STATUS_LABELS } from '@/mock/doctor/mdtCollaboration'
import { getWorkflowSeed } from '@/mock/doctor/mdtWorkflow'
import { getFinalOpinionSeed } from '@/mock/doctor/mdtFinalOpinions'
import MdtAiWorkspace from '@/components/doctor/MdtAiWorkspace.vue'
import MdtFinalOpinionDrawer from '@/components/doctor/MdtFinalOpinionDrawer.vue'
import AttachmentPicker from '@/components/chat/AttachmentPicker.vue'
import AttachmentCards from '@/components/chat/AttachmentCards.vue'
import { useMdtStore } from '@/stores/mdt'

function initialCollaborationStatus(task) {
  if (task.status === '已归档') return 'archived'
  if (task.status === '已完成') {
    const latest = getFinalOpinionSeed(task.id).at(-1)
    return latest && latest.status !== '已确认' ? 'awaiting_review' : 'confirmed'
  }
  return 'idle'
}

const mdtStore = useMdtStore()

const seedRooms = mdtTasks.map((task) => {
  const seed = getWorkflowSeed(task.id)
  const collaborationStatus = initialCollaborationStatus(task)
  const aiStep =
    collaborationStatus === 'awaiting_review'
      ? 4
      : collaborationStatus === 'confirmed'
        ? 5
        : collaborationStatus === 'archived'
          ? 6
          : 0

  return {
    ...task,
    stage: task.stage ?? 1,
    summaries: seed.summaries.map((item) => ({ ...item, content: { ...item.content } })),
    dispatches: seed.dispatches.map((item) => ({ ...item })),
    finalOpinions: getFinalOpinionSeed(task.id).map((item) => ({
      ...item,
      content: {
        ...item.content,
        specialistOpinions: [...item.content.specialistOpinions],
        doctorDiscussion: [...item.content.doctorDiscussion],
        risks: [...item.content.risks],
        followUp: [...item.content.followUp],
      },
    })),
    messages: task.messages.map((message) => ({ ...message })),
    collaborationStatus,
    aiStep,
    aiRound: 0,
    aiAnalysis:
      collaborationStatus === 'idle'
        ? null
        : buildMdtCollaboration(task.id, task, 1),
    archivedAt: '',
    archivedBy: '',
    archivedVersion: null,
  }
})

function normalizeRoomTask(task) {
  const seed = seedRooms.find((item) => item.id === task.id)
  return {
    ...task,
    stage: Number(task.stage ?? seed?.stage ?? 1),
    summaries: Array.isArray(task.summaries) ? task.summaries : seed?.summaries ?? [],
    dispatches: Array.isArray(task.dispatches) ? task.dispatches : seed?.dispatches ?? [],
    finalOpinions: Array.isArray(task.finalOpinions)
      ? task.finalOpinions
      : seed?.finalOpinions ?? [],
    messages: Array.isArray(task.messages) ? task.messages : seed?.messages ?? [],
    collaborationStatus:
      task.collaborationStatus === 'analyzing'
        ? 'pending'
        : task.collaborationStatus ?? seed?.collaborationStatus ?? 'idle',
    aiStep:
      task.collaborationStatus === 'analyzing'
        ? 0
        : Number(task.aiStep ?? seed?.aiStep ?? 0),
    aiRound: Number(task.aiRound ?? seed?.aiRound ?? 0),
    aiAnalysis: task.aiAnalysis ?? seed?.aiAnalysis ?? null,
    archivedAt: task.archivedAt ?? '',
    archivedBy: task.archivedBy ?? '',
    archivedVersion: task.archivedVersion ?? null,
    feeType: task.feeType ?? seed?.feeType ?? 'free',
    feeAmount: Number(task.feeAmount ?? seed?.feeAmount ?? 0),
    feeConfirmedAmount:
      task.feeConfirmedAmount === undefined ? seed?.feeConfirmedAmount ?? null : task.feeConfirmedAmount,
    feeConfirmedAt: task.feeConfirmedAt ?? seed?.feeConfirmedAt ?? '',
    feeRevision: Number(task.feeRevision ?? seed?.feeRevision ?? 0),
    consultationEnded: Boolean(task.consultationEnded),
  }
}

const storedWorkspace = mdtStore.doctorWorkspace ?? []
const roomList = ref(
  (storedWorkspace.length ? storedWorkspace : seedRooms).map(normalizeRoomTask),
)
const activeTaskId = ref(roomList.value[0]?.id ?? mdtTasks[0].id)
watch(
  roomList,
  (value) => {
    mdtStore.setDoctorWorkspace(value)
  },
  { deep: true, immediate: true },
)
const draft = ref('')
const pendingAttachments = ref([])
const replyTarget = ref(null)
const messagesRef = ref(null)
const videoMicOn = ref(true)
const videoCameraOn = ref(true)
const screenSharing = ref(false)
const videoEnded = ref(false)
const aiTimers = new Map()

const activeTask = computed(
  () => roomList.value.find((task) => task.id === activeTaskId.value) ?? roomList.value[0],
)
const patientParticipation = computed(() => mdtStore.participationOf(activeTaskId.value))
const patientParticipationLabel = computed(
  () =>
    ({
      invited: '患者待确认',
      accepted: '患者已接受',
      declined: '患者已拒绝',
      joined: '患者已进入会诊室',
      attended: '患者已参加',
      absent: '患者未参加',
    })[patientParticipation.value] ?? '',
)
const patientTask = computed(() => mdtStore.getTask(activeTaskId.value))
const patientCommVisible = ref(false)
const patientCommTab = ref('messages')
const patientReply = ref('')
const patientPublicMessages = computed(() =>
  mdtStore.getPublicMessages(activeTaskId.value, activeTask.value.patientId),
)
const patientSupplements = computed(() =>
  mdtStore.getPatientSupplements(activeTaskId.value, activeTask.value.patientId),
)

function openPatientComm() {
  patientCommTab.value = 'messages'
  patientCommVisible.value = true
}

function sendPatientReply() {
  const content = patientReply.value.trim()
  if (!content || !isActive.value) return
  mdtStore.addDoctorPublicMessage(activeTaskId.value, {
    doctorId: currentDoctorId,
    name: currentDoctor.name,
    department: currentDoctor.department,
    content,
  })
  patientReply.value = ''
  ElMessage.success('公开回复已发送给患者')
}
const patient = computed(() => getPatientById(activeTask.value.patientId))
const storeTask = computed(() => mdtStore.getTask(activeTaskId.value))
const messages = computed(() => activeTask.value.messages)
const doctors = computed(() => activeTask.value.doctors)
const collaborationStatus = computed(
  () => activeTask.value.collaborationStatus ?? 'idle',
)
const collaborationStatusLabel = computed(
  () => COLLAB_STATUS_LABELS[collaborationStatus.value] ?? collaborationStatus.value,
)
const isCollaborationStarted = computed(() => collaborationStatus.value !== 'idle')
const isActive = computed(
  () =>
    activeTask.value.status === '进行中' &&
    collaborationStatus.value === 'idle',
)
const canEnd = computed(
  () =>
    isActive.value &&
    activeTask.value.initiatorId === currentDoctorId &&
    collaborationStatus.value === 'idle' &&
    Boolean(storeTask.value?.feeConfirmedAt),
)
const isFinalController = computed(
  () => activeTask.value.initiatorId === currentDoctorId,
)
const finalVisible = ref(false)

const latestFinalOpinion = computed(
  () => activeTask.value.finalOpinions[activeTask.value.finalOpinions.length - 1] ?? null,
)
const isArchived = computed(
  () => collaborationStatus.value === 'archived' || activeTask.value.status === '已归档',
)

const aiPanel = computed(() => {
  const task = activeTask.value
  const status = collaborationStatus.value

  if (status === 'idle') {
    const config = getAiPanel(task.id)
    if (config) return config
    const analysis = buildMdtCollaboration(task.id, task, 1)
    return {
      coordinator: {
        ...analysis.coordinator,
        status: '待命',
        currentTask: '等待医生讨论，会诊结束后启动智能体协作分析',
        summary: [
          `患者：${patient.value?.name ?? '未知患者'}（${task.patientId}）`,
          `会诊主题：${task.topic}`,
          `病情摘要：${task.chiefComplaint}`,
        ],
        dispatched: ['完成病例结构化整理'],
        coordination: '会诊结束后由主治医生启动智能体协作分析（演示）。',
      },
      specialists: analysis.specialists.map((agent) => ({
        ...agent,
        status: '待分析',
      })),
    }
  }

  const analysis = task.aiAnalysis ?? buildMdtCollaboration(task.id, task, task.aiRound || 1)
  const coordinatorStatus = {
    pending: '待启动',
    analyzing: '协作中',
    revising: '重新讨论中',
    awaiting_review: '已完成',
    confirmed: '已完成',
    archived: '已归档',
  }[status] ?? '待命'
  const specialistStatus = {
    pending: '待分析',
    analyzing: task.aiStep >= 2 ? '分析中' : '待调度',
    revising: '待重新分析',
    awaiting_review: '分析完成',
    confirmed: '已完成',
    archived: '已归档',
  }[status] ?? '待分析'

  return {
    coordinator: {
      ...analysis.coordinator,
      status: coordinatorStatus,
      currentTask:
        status === 'pending'
          ? '会诊已结束，等待主治医生启动 AI 协作分析'
          : status === 'analyzing'
            ? '正在病例整理、专科分析、多方讨论和综合总结'
            : status === 'revising'
              ? '根据主治医生要求重新讨论并修正意见'
              : status === 'awaiting_review'
                ? 'AI 分析完成，等待主治医生审核最终意见'
                : status === 'confirmed'
                  ? '医生已确认，等待报告归档'
                  : '会诊已归档，报告和讨论记录只读',
      coordination:
        status === 'awaiting_review'
          ? '请主治医生审核、修改、确认或要求重新讨论。'
          : status === 'confirmed'
            ? '最终意见已确认，报告已生成，进入统一报告流程。'
            : status === 'archived'
              ? '会诊已归档。'
              : analysis.coordinator.coordination,
    },
    specialists: analysis.specialists.map((agent) => ({
      ...agent,
      status: specialistStatus,
    })),
  }
})

const aiFinalStatusText = computed(() => {
  const status = collaborationStatus.value
  if (status === 'awaiting_review') {
    return latestFinalOpinion.value?.status === '审核中'
      ? '医生审核版本已保存，待确认'
      : '最终综合意见已生成，待医生审核'
  }
  if (status === 'confirmed') return '最终意见已确认，报告已生成'
  if (status === 'archived') return '会诊已归档'
  if (status === 'revising') return '医生要求重新讨论'
  if (status === 'analyzing') return '智能体协作分析中'
  if (status === 'pending') return '等待启动智能体协作分析'
  return '会诊进行中'
})

const selectedAgentId = ref('')
const selectedSpecialist = computed(() => {
  const list = aiPanel.value.specialists
  return list.find((item) => item.id === selectedAgentId.value) ?? list[0] ?? null
})

function patientName(patientId) {
  return getPatientById(patientId)?.name ?? '未知患者'
}

function doctorOf(message) {
  return (
    doctors.value.find((doctor) => doctor.id === message.doctorId) ?? {
      name: message.name,
      department: message.department,
      tone: 'slate',
    }
  )
}

function messageTone(message) {
  return message.type === 'doctor' ? doctorOf(message).tone : (message.tone ?? 'slate')
}

function selectTask(taskId) {
  activeTaskId.value = taskId
}

function scrollToBottom() {
  nextTick(() => {
    const element = messagesRef.value
    if (element) element.scrollTop = element.scrollHeight
  })
}

watch(activeTaskId, () => {
  draft.value = ''
  pendingAttachments.value = []
  replyTarget.value = null
  videoEnded.value = activeTask.value.collaborationStatus !== 'idle'
  scrollToBottom()
}, { immediate: true })

function startReply(message) {
  if (!isActive.value) return
  replyTarget.value = {
    name: message.name,
    content: message.content,
    type: message.type ?? 'doctor',
    agentId: message.agentId ?? '',
    department: message.department,
    tone: messageTone(message),
  }
}

function cancelReply() {
  replyTarget.value = null
}

function nowTime() {
  const now = new Date()
  return `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
}

function pushAiReply(target, question) {
  const content = getAiFollowUpReply(activeTask.value.id, target.agentId)
  if (!content) return

  messages.value.push({
    id: `M-AI-${Date.now()}`,
    type: target.type,
    agentId: target.agentId,
    name: target.name,
    department: target.department,
    tone: target.tone,
    time: nowTime(),
    content,
    replyTo: { name: currentDoctor.name, content: question },
  })
}

function sendMessage() {
  const content = draft.value.trim()
  const attachments = [...pendingAttachments.value]
  if ((!content && !attachments.length) || !isActive.value) return

  const target = replyTarget.value

  messages.value.push({
    id: `M-${Date.now()}`,
    type: 'doctor',
    doctorId: currentDoctorId,
    name: '王医生',
    department: '心血管内科',
    time: nowTime(),
    content,
    attachments,
    replyTo: target ? { name: target.name, content: target.content } : null,
  })

  draft.value = ''
  pendingAttachments.value = []
  replyTarget.value = null

  mdtStore.addDoctorPublicMessage(activeTaskId.value, {
    doctorId: currentDoctorId,
    name: '王医生',
    department: '心血管内科',
    content,
    messageId: messages.value[messages.value.length - 1].id,
  })

  if (target && target.type !== 'doctor') {
    pushAiReply(target, content || '请查看我上传的附件')
  }

  scrollToBottom()
}

function toggleVideoMic() {
  videoMicOn.value = !videoMicOn.value
}

function toggleVideoCamera() {
  videoCameraOn.value = !videoCameraOn.value
}

function toggleScreenShare() {
  screenSharing.value = !screenSharing.value
}



const createVisible = ref(false)
const createError = ref('')
const form = reactive({
  patientId: '',
  topic: '',
  purpose: '',
  summary: '',
  scheduledAt: '',
  inviteMessage: '',
  doctorIds: [],
  feeType: 'free',
  feeAmount: 0,
})

const feeAdjustVisible = ref(false)
const feeAdjustError = ref('')
const feeAdjustForm = reactive({
  feeType: 'free',
  feeAmount: 0,
})

function openCreate() {
  form.patientId = ''
  form.topic = ''
  form.purpose = ''
  form.summary = ''
  form.scheduledAt = ''
  form.inviteMessage = ''
  form.doctorIds = []
  form.feeType = 'free'
  form.feeAmount = 0
  createError.value = ''
  createVisible.value = true
}

function formatDate(date) {
  const pad = (value) => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function submitCreate() {
  if (!form.patientId) {
    createError.value = '请选择患者'
    return
  }
  if (!form.topic.trim()) {
    createError.value = '请填写会诊主题'
    return
  }
  if (!form.purpose.trim()) {
    createError.value = '请填写会诊目的'
    return
  }
  if (!form.summary.trim()) {
    createError.value = '请填写病情摘要'
    return
  }
  if (form.doctorIds.length === 0) {
    createError.value = '请至少邀请一位医生'
    return
  }
  if (!form.scheduledAt.trim()) {
    createError.value = '请填写会诊时间'
    return
  }
  if (form.feeType === 'paid' && (!Number.isFinite(Number(form.feeAmount)) || Number(form.feeAmount) <= 0)) {
    createError.value = '请填写大于 0 的会诊收费金额'
    return
  }

  createError.value = ''
  const now = new Date()
  const time = nowTime()
  const purpose = form.purpose.trim()
  const summary = form.summary.trim()
  const createdTask = mdtStore.createTask({
    patientId: form.patientId,
    topic: form.topic.trim(),
    reason: purpose,
    scheduledAt: form.scheduledAt.trim(),
    inviteMessage: form.inviteMessage.trim(),
    doctorIds: form.doctorIds,
    chiefDoctorId: currentDoctorId,
    feeType: form.feeType,
    feeAmount: form.feeType === 'paid' ? Number(form.feeAmount) : 0,
    summary,
  })
  if (!createdTask) {
    createError.value = '会诊创建失败，请检查收费金额'
    return
  }

  roomList.value.unshift({
    id: createdTask.id,
    patientId: form.patientId,
    topic: form.topic.trim(),
    purpose,
    status: '进行中',
    stage: 1,
    initiatorId: currentDoctorId,
    endedAt: '',
    summaries: [],
    dispatches: [],
    finalOpinions: [],
    feeType: createdTask.feeType,
    feeAmount: createdTask.feeAmount,
    feeConfirmedAmount: null,
    feeConfirmedAt: '',
    feeRevision: 0,
    collaborationStatus: 'idle',
    aiStep: 0,
    aiRound: 0,
    aiAnalysis: null,
    archivedAt: '',
    archivedBy: '',
    archivedVersion: null,
    startedAt: `${formatDate(now)} ${time}`,
    chiefComplaint: summary,
    patientInviteMessage: form.inviteMessage.trim(),
    doctors: [
      currentDoctor,
      ...inviteDoctors.filter((doctor) => form.doctorIds.includes(doctor.id)),
    ],
    messages: [
      {
        id: `M-${Date.now()}`,
        type: 'doctor',
        doctorId: currentDoctorId,
        name: currentDoctor.name,
        department: currentDoctor.department,
        time,
        content: `发起会诊：${purpose}\n病情摘要：${summary}`,
        replyTo: null,
      },
    ],
  })

  mdtStore.addDoctorPublicMessage(createdTask.id, {
    doctorId: currentDoctorId,
    name: currentDoctor.name,
    department: currentDoctor.department,
    content: `发起会诊：${purpose}\n病情摘要：${summary}`,
  })
  activeTaskId.value = roomList.value[0].id
  createVisible.value = false
  ElMessage.success('会诊已创建，收费方案需患者确认后生效（本地演示数据）')
}

function openFeeAdjust() {
  const task = storeTask.value
  if (!task || !isFinalController.value || ['completed', 'cancelled'].includes(task.taskStatus)) {
    ElMessage.warning('当前会诊状态不允许调整收费方案')
    return
  }
  feeAdjustForm.feeType = task.feeType ?? 'free'
  feeAdjustForm.feeAmount = Number(task.feeAmount ?? 0)
  feeAdjustError.value = ''
  feeAdjustVisible.value = true
}

async function submitFeeAdjust() {
  if (feeAdjustForm.feeType === 'paid' && (!Number.isFinite(Number(feeAdjustForm.feeAmount)) || Number(feeAdjustForm.feeAmount) <= 0)) {
    feeAdjustError.value = '请填写大于 0 的会诊收费金额'
    return
  }
  const task = storeTask.value
  if (!task) return
  if (task.feeConfirmedAt) {
    try {
      await ElMessageBox.confirm(
        '患者已确认当前收费方案。调整后将取消原确认，患者必须重新确认新金额后才能继续参与会诊。',
        '调整收费方案',
        {
          confirmButtonText: '取消原方案并重新发起确认',
          cancelButtonText: '取消',
          type: 'warning',
        },
      )
    } catch {
      return
    }
  }
  const ok = mdtStore.adjustMdtFee(
    task.id,
    {
      feeType: feeAdjustForm.feeType,
      feeAmount: feeAdjustForm.feeType === 'paid' ? Number(feeAdjustForm.feeAmount) : 0,
    },
    { operator: currentDoctor.name, role: '医生' },
  )
  if (!ok) {
    feeAdjustError.value = '收费方案未变化或当前状态不允许调整'
    return
  }
  activeTask.value.feeType = task.feeType
  activeTask.value.feeAmount = task.feeAmount
  activeTask.value.feeConfirmedAmount = null
  activeTask.value.feeConfirmedAt = ''
  feeAdjustVisible.value = false
  ElMessage.success('已取消原收费确认，请等待患者重新确认新方案')
}

function buildMdtReportDraft(task) {
  const confirmed = [...(task.finalOpinions ?? [])]
    .reverse()
    .find((item) => item.status === '已确认')
  const finalContent = confirmed?.reviewContent || confirmed?.content || null
  const discussion = mdtStore
    .getDoctorPublicDiscussion(task.id, task.patientId, task.messages)
    .slice(-6)
    .map((message) => message.content)

  const sections = [
    { key: 'mdtTask', title: '会诊任务', items: [`任务编号：${task.id}`] },
    {
      key: 'participants',
      title: '参与专家',
      items: task.doctors.map((doctor) => `${doctor.name} · ${doctor.department}`),
    },
  ]
  if (discussion.length) {
    sections.push({ key: 'publicDiscussion', title: '医生公开讨论摘要', items: discussion })
  }
  if (finalContent?.specialistOpinions?.length) {
    sections.push({
      key: 'specialistOpinions',
      title: '专科意见（会诊确认）',
      items: [...finalContent.specialistOpinions],
    })
  }
  if (finalContent?.risks?.length) {
    sections.push({ key: 'risks', title: '风险提示', items: [...finalContent.risks] })
  }

  return {
    doctorId: task.initiatorId || currentDoctorId,
    reviewerId: task.initiatorId || currentDoctorId,
    title: `${task.topic} · MDT 会诊报告`,
    content: {
      summary: finalContent?.caseSummary || task.chiefComplaint,
      sections,
      advice: finalContent?.specialistOpinions ?? [],
      conclusion: finalContent?.conclusion || '综合会诊结论待医生审核确认。',
      followUp: finalContent?.followUp ?? ['具体随访计划待医生审核确认。'],
    },
  }
}

function currentDateTime() {
  const now = new Date()
  return `${formatDate(now)} ${nowTime()}`
}

function clearAiTimer(taskId) {
  const timer = aiTimers.get(taskId)
  if (timer) {
    clearTimeout(timer)
    aiTimers.delete(taskId)
  }
}

function clearAllAiTimers() {
  for (const timer of aiTimers.values()) clearTimeout(timer)
  aiTimers.clear()
}

function ensureFinalOpinion(task, analysis, round) {
  const version = task.finalOpinions.length + 1
  const content = analysis.finalReport
  task.finalOpinions.push({
    id: `FO-${task.id}-${version}`,
    taskId: task.id,
    version,
    createdAt: currentDateTime(),
    status: '待医生审核',
    source: `会诊协调智能体 · 模拟协作第 ${round} 轮`,
    reviewContent: null,
    reviewedBy: '',
    reviewedAt: '',
    confirmedBy: '',
    confirmedAt: '',
    content: {
      ...content,
      specialistOpinions: [...(content?.specialistOpinions ?? [])],
      doctorDiscussion: [...(content?.doctorDiscussion ?? [])],
      risks: [...(content?.risks ?? [])],
      followUp: [...(content?.followUp ?? [])],
    },
  })
}

function finishAiAnalysis(task) {
  clearAiTimer(task.id)
  task.aiStep = 4
  task.stage = 4
  task.collaborationStatus = 'awaiting_review'
  if (task.aiAnalysis) ensureFinalOpinion(task, task.aiAnalysis, task.aiAnalysis.round || 1)
  mdtStore.finishAiCollaboration(task.id)
  if (task.id === activeTaskId.value) {
    ElMessage.success('AI 模拟协作分析完成，等待医生审核最终意见')
  }
}

function runAiAnalysis(task) {
  clearAiTimer(task.id)
  task.aiStep = 1
  mdtStore.startAiCollaboration(task.id)

  const tick = () => {
    if (task.collaborationStatus !== 'analyzing') {
      aiTimers.delete(task.id)
      return
    }
    if (task.aiStep >= 4) {
      finishAiAnalysis(task)
      return
    }
    task.aiStep += 1
    mdtStore.setAiStep(task.id, task.aiStep)
    aiTimers.set(task.id, setTimeout(tick, 700))
  }

  aiTimers.set(task.id, setTimeout(tick, 700))
}

function startAiAnalysis() {
  const task = activeTask.value
  if (!isFinalController.value) return
  if (!['pending', 'revising'].includes(task.collaborationStatus)) return
  if (!task.aiAnalysis) {
    task.aiAnalysis = buildMdtCollaboration(task.id, task, task.aiRound || 1)
  }
  task.collaborationStatus = 'analyzing'
  runAiAnalysis(task)
}

function requestRediscussion() {
  const task = activeTask.value
  if (!isFinalController.value || task.collaborationStatus !== 'awaiting_review') return
  const nextRound = (task.aiRound || 1) + 1
  clearAiTimer(task.id)
  task.aiRound = nextRound
  task.aiAnalysis = buildMdtCollaboration(task.id, task, nextRound)
  task.collaborationStatus = 'revising'
  task.aiStep = 0
  mdtStore.requestAiRediscussion(task.id)
  ElMessage.info('已要求重新讨论，请点击开始重新讨论')
}

function openFinalReview() {
  if (!latestFinalOpinion.value) {
    ElMessage.warning('最终意见尚未生成')
    return
  }
  finalVisible.value = true
}

async function handleWorkspaceConfirm() {
  const opinion = latestFinalOpinion.value
  if (!opinion) return
  if (opinion.status !== '审核中') {
    ElMessage.warning('请先打开最终意见并保存医生审核版本，再确认')
    return
  }
  await confirmFinalOpinion(opinion.id)
}

async function handleEnd() {
  if (!canEnd.value) return

  try {
    await ElMessageBox.confirm(
      '结束后将无法继续发送会诊消息，系统将进入 AI 协作分析阶段；AI 分析完成后由主治医生审核确认。',
      '结束会诊',
      {
        type: 'warning',
        confirmButtonText: '确认结束',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  const task = activeTask.value
  if (!isActive.value || task.collaborationStatus !== 'idle') return

  const ended = mdtStore.beginCollaboration(task.id)
  if (!ended) {
    ElMessage.error('结束会诊失败，请稍后重试')
    return
  }

  task.collaborationStatus = 'pending'
  task.aiRound = 0
  task.aiStep = 0
  task.aiAnalysis = buildMdtCollaboration(task.id, task, 1)
  task.consultationEnded = true
  task.endedAt = currentDateTime()
  videoEnded.value = true
  ElMessage.success('会诊已结束，等待启动 AI 协作分析')
}



function saveFinalReview({ id, content }) {
  const opinion = activeTask.value.finalOpinions.find((item) => item.id === id)
  if (!opinion || opinion.status === '已确认' || isArchived.value) return

  opinion.reviewContent = content
  opinion.reviewedBy = currentDoctor.name
  opinion.reviewedAt = `${formatDate(new Date())} ${nowTime()}`
  opinion.status = '审核中'
  ElMessage.success('医生审核版本已保存（本地演示）')
}

async function confirmFinalOpinion(id) {
  const task = activeTask.value
  const opinion = task.finalOpinions.find((item) => item.id === id)
  if (!opinion || opinion.status !== '审核中' || isArchived.value) return
  if (!isFinalController.value) {
    ElMessage.warning('只有主治医生可以确认最终意见')
    return
  }

  try {
    await ElMessageBox.confirm(
      '确认后将锁定最终综合意见，并生成统一会诊报告记录，进入报告审核流程。',
      '确认最终意见',
      {
        type: 'warning',
        confirmButtonText: '确认最终意见',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  const previous = {
    status: opinion.status,
    reviewedBy: opinion.reviewedBy,
    reviewedAt: opinion.reviewedAt,
    confirmedBy: opinion.confirmedBy,
    confirmedAt: opinion.confirmedAt,
  }
  const now = new Date()
  opinion.status = '已确认'
  opinion.confirmedBy = currentDoctor.name
  opinion.confirmedAt = `${formatDate(now)} ${nowTime()}`

  const reportDraft = buildMdtReportDraft(task)
  const saved = mdtStore.confirmCollaboration(task.id, reportDraft)
  if (!saved) {
    opinion.status = previous.status
    opinion.reviewedBy = previous.reviewedBy
    opinion.reviewedAt = previous.reviewedAt
    opinion.confirmedBy = previous.confirmedBy
    opinion.confirmedAt = previous.confirmedAt
    ElMessage.error('报告生成失败，最终意见尚未确认，请稍后重试')
    return
  }

  const storeTask = mdtStore.getTask(task.id)
  task.status = '已完成'
  task.stage = 5
  task.collaborationStatus = 'confirmed'
  task.aiStep = 5
  task.reportId = storeTask?.reportId ?? task.reportId
  task.reportStatus = storeTask?.reportStatus ?? task.reportStatus
  ElMessage.success('最终意见已确认，会诊报告已生成（待统一报告审核）')
}

async function handleArchive() {
  const task = activeTask.value
  if (task.status !== '已完成' || task.collaborationStatus !== 'confirmed') return
  if (!isFinalController.value) {
    ElMessage.warning('只有主治医生可以归档会诊')
    return
  }

  if (!latestFinalOpinion.value || latestFinalOpinion.value.status !== '已确认') {
    ElMessage.warning('需先确认最终综合意见后才能归档')
    return
  }

  if (!task.reportId) {
    ElMessage.warning('会诊报告尚未生成，不能归档')
    return
  }

  try {
    await ElMessageBox.confirm(
      '归档后该会诊将进入只读状态，且不可撤销，确认归档？',
      '会诊归档',
      {
        type: 'warning',
        confirmButtonText: '确认归档',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  const version = latestFinalOpinion.value.version
  const saved = mdtStore.archiveCollaboration(task.id, currentDoctorId, version)
  if (!saved) {
    ElMessage.error('归档失败，请稍后重试')
    return
  }

  const now = new Date()
  task.status = '已归档'
  task.collaborationStatus = 'archived'
  task.aiStep = 6
  task.archivedAt = `${formatDate(now)} ${nowTime()}`
  task.archivedBy = currentDoctor.name
  task.archivedVersion = version
  ElMessage.success('会诊已归档')
}

onBeforeUnmount(clearAllAiTimers)
</script>

<template>
  <section class="mdt-room" :class="{ 'mdt-room--ai-workspace': isCollaborationStarted }">
    <section class="mdt-chat mb-panel">
      <div class="mdt-taskbar">
        <el-select
          :model-value="activeTaskId"
          class="mdt-taskbar__select"
          size="small"
          @change="selectTask"
        >
          <el-option
            v-for="task in roomList"
            :key="task.id"
            :label="`${patientName(task.patientId)} · ${task.topic}`"
            :value="task.id"
          />
        </el-select>
        <span class="mdt-taskbar__count">共 {{ roomList.length }} 个会诊任务</span>
        <el-button class="mdt-taskbar__create" size="small" type="primary" @click="openCreate">
          发起会诊
        </el-button>
      </div>

      <header class="mdt-chat__head">
        <div class="mdt-chat__title">
          <h2>{{ activeTask.topic }}</h2>
          <p class="mdt-chat__meta">
            {{ patient?.name }} · {{ patient?.id }} · {{ activeTask.id }}
          </p>
        </div>
        <div class="mdt-chat__status">
          <StatusTag :status="activeTask.status" />
          <el-tag
            v-if="isCollaborationStarted"
            size="small"
            effect="plain"
            round
            :type="isArchived ? 'info' : isFinalController ? 'primary' : 'info'"
          >
            {{ collaborationStatusLabel }}
          </el-tag>
          <span class="mdt-chat__members">{{ doctors.length }} 位医生参与</span>
          <span v-if="patientParticipationLabel" class="mdt-chat__members">
            {{ patientParticipationLabel }}
          </span>
          <span
            v-if="patientParticipation === 'declined' && patientTask?.declineReason"
            class="mdt-chat__members"
          >
            拒绝原因：{{ patientTask.declineReason }}
          </span>
          <span v-if="activeTask.endedAt" class="mdt-chat__ended">
            结束于 {{ activeTask.endedAt }}
          </span>
          <span v-if="activeTask.archivedAt" class="mdt-chat__ended">
            归档于 {{ activeTask.archivedAt }} · {{ activeTask.archivedBy }}
          </span>
          <el-button class="patient-comm-btn" size="small" @click="openPatientComm">
            患者沟通
          </el-button>
        </div>
      </header>

      <MdtAiWorkspace
        v-if="isCollaborationStarted"
        :task="activeTask"
        :analysis="activeTask.aiAnalysis"
        :messages="messages"
        :patient-messages="patientPublicMessages"
        :final-opinion="latestFinalOpinion"
        :collaboration-status="collaborationStatus"
        :ai-step="activeTask.aiStep || 0"
        :can-control="isFinalController"
        @start="startAiAnalysis"
        @review="openFinalReview"
        @confirm="handleWorkspaceConfirm"
        @rediscuss="requestRediscussion"
        @archive="handleArchive"
      />

      <ul v-else ref="messagesRef" class="mdt-messages">
        <li
          v-for="message in messages"
          :key="message.id"
          class="mdt-msg"
          :class="[
            `mdt-msg--${message.type ?? 'doctor'}`,
            { 'mdt-msg--self': message.type === 'doctor' && message.doctorId === currentDoctorId },
          ]"
        >
          <span class="mdt-msg__avatar" :class="`mdt-msg__avatar--${messageTone(message)}`">
            {{ message.name.slice(0, 1) }}
          </span>

          <div class="mdt-msg__main">
            <div class="mdt-msg__head">
              <span class="mdt-msg__name">
                {{ message.name }}
                <span
                  v-if="message.type === 'main_agent'"
                  class="mdt-msg__badge mdt-msg__badge--main"
                >
                  AI · 主智能体
                </span>
                <span
                  v-else-if="message.type === 'specialist_agent'"
                  class="mdt-msg__badge mdt-msg__badge--specialist"
                >
                  AI · 专科智能体
                </span>
                <span
                  v-if="message.type === 'doctor' && message.doctorId === currentDoctorId"
                  class="mdt-msg__me"
                >
                  我
                </span>
              </span>
              <span class="mdt-msg__dept">{{ message.department }}</span>
              <span class="mdt-msg__time">{{ message.time }}</span>
              <el-button
                v-if="isActive"
                class="mdt-msg__reply"
                link
                size="small"
                @click="startReply(message)"
              >
                回复
              </el-button>
            </div>

            <blockquote v-if="message.replyTo" class="mdt-msg__quote">
              回复 @{{ message.replyTo.name }}：{{ message.replyTo.content }}
            </blockquote>

            <p v-if="message.content" class="mdt-msg__content">{{ message.content }}</p>
            <AttachmentCards
              v-if="message.attachments?.length"
              :attachments="message.attachments"
            />
          </div>
        </li>
      </ul>
    </section>

    <section v-if="!isCollaborationStarted" class="mdt-video mb-panel">
      <header class="mdt-video__head">
        <div>
          <h2 class="mdt-video__title">视频会诊</h2>
          <p class="mdt-video__meta">模拟视频界面 · 后续可接入 WebRTC</p>
        </div>
        <span class="mdt-video__status" :class="{ 'mdt-video__status--off': videoEnded }">
          <i></i>
          {{ videoEnded ? '会诊已结束' : '已连接（模拟）' }}
        </span>
      </header>

      <div class="mdt-video__stage">
        <div v-if="!videoEnded" class="mdt-video__main">
          <span class="mdt-video__avatar">{{ currentDoctor.name.slice(0, 1) }}</span>
          <strong>{{ currentDoctor.name }}</strong>
          <small>{{ videoCameraOn ? '主画面 · 模拟视频流' : '摄像头已关闭' }}</small>
          <span v-if="screenSharing" class="mdt-video__sharing">屏幕共享中</span>
        </div>
        <div v-else class="mdt-video__off">
          <el-icon><SwitchButton /></el-icon>
          <strong>会诊已结束</strong>
          <small>AI 协作分析阶段不需要音视频连接</small>
        </div>
      </div>

      <div class="mdt-video__thumbs">
        <div v-for="doctor in doctors" :key="doctor.id" class="mdt-video-thumb">
          <span class="mdt-video-thumb__avatar">{{ doctor.name.slice(0, 1) }}</span>
          <span class="mdt-video-thumb__name">{{ doctor.name }}</span>
        </div>
      </div>

      <div class="mdt-video__controls">
        <el-tooltip :content="videoMicOn ? '关闭麦克风' : '打开麦克风'" placement="top">
          <el-button
            class="mdt-video__btn"
            circle
            :type="videoMicOn ? 'default' : 'danger'"
            :aria-label="videoMicOn ? '关闭麦克风' : '打开麦克风'"
            :disabled="videoEnded"
            @click="toggleVideoMic"
          >
            <el-icon><Microphone v-if="videoMicOn" /><Mute v-else /></el-icon>
          </el-button>
        </el-tooltip>
        <el-tooltip :content="videoCameraOn ? '关闭摄像头' : '打开摄像头'" placement="top">
          <el-button
            class="mdt-video__btn"
            circle
            :type="videoCameraOn ? 'default' : 'danger'"
            :aria-label="videoCameraOn ? '关闭摄像头' : '打开摄像头'"
            :disabled="videoEnded"
            @click="toggleVideoCamera"
          >
            <el-icon><VideoCamera v-if="videoCameraOn" /><VideoCameraFilled v-else /></el-icon>
          </el-button>
        </el-tooltip>
        <el-tooltip :content="screenSharing ? '停止屏幕共享' : '共享屏幕'" placement="top">
          <el-button
            class="mdt-video__btn"
            circle
            :type="screenSharing ? 'primary' : 'default'"
            aria-label="共享屏幕"
            :disabled="videoEnded"
            @click="toggleScreenShare"
          >
            <el-icon><Monitor /></el-icon>
          </el-button>
        </el-tooltip>
        <el-button
          class="mdt-video__end"
          type="danger"
          plain
          size="small"
          :disabled="!canEnd"
          @click="handleEnd"
        >
          {{ videoEnded ? '会诊已结束' : '结束会诊' }}
        </el-button>
      </div>
    </section>

    <footer v-if="!isCollaborationStarted" class="mdt-composer mdt-composer--wide mb-panel">
      <div v-if="replyTarget" class="mdt-composer__reply">
        <span class="mdt-composer__reply-text">
          回复 @{{ replyTarget.name }}：{{ replyTarget.content }}
        </span>
        <button
          type="button"
          class="mdt-composer__cancel"
          aria-label="取消回复"
          @click="cancelReply"
        >
          ×
        </button>
      </div>

      <p v-if="!isActive" class="mdt-composer__locked">
        {{
          activeTask.status === '已归档'
            ? '会诊已归档，仅可查看完整历史记录。'
            : activeTask.status === '已完成'
              ? '会诊已结束，仅可查看历史消息。'
              : '会诊尚未开始，暂不能发送消息。'
        }}
      </p>

      <div class="mdt-composer__row">
        <div class="mdt-composer__field">
          <AttachmentPicker v-model="pendingAttachments" :disabled="!isActive" />
          <textarea
            v-model="draft"
            class="mdt-composer__input"
            rows="2"
            :disabled="!isActive"
            :placeholder="
              isActive ? '输入讨论内容，Enter 发送，Shift + Enter 换行' : '会诊已结束，无法继续发送消息'
            "
            @keydown.enter.exact.prevent="sendMessage"
          ></textarea>
          <el-button
            class="mdt-composer__send"
            circle
            type="primary"
            aria-label="发送消息"
            :disabled="!isActive || (!draft.trim() && !pendingAttachments.length)"
            @click="sendMessage"
          >
            <el-icon><Top /></el-icon>
          </el-button>
        </div>
      </div>
    </footer>

    <aside class="mdt-info">
      <section class="mb-panel mdt-info__card">
        <h2 class="mdt-info__title">患者信息</h2>
        <div v-if="patient" class="patient-rows">
          <div class="patient-row">
            <span>姓名</span>
            <strong>{{ patient.name }}</strong>
          </div>
          <div class="patient-row">
            <span>患者编号</span>
            <strong>{{ patient.id }}</strong>
          </div>
          <div class="patient-row">
            <span>性别 / 年龄</span>
            <strong>{{ patient.gender }} · {{ patient.age }} 岁</strong>
          </div>
          <div class="patient-row">
            <span>联系电话</span>
            <strong>{{ patient.phone }}</strong>
          </div>
          <div class="patient-row">
            <span>患者状态</span>
            <StatusTag :status="patient.status" />
          </div>
        </div>
        <p v-else class="mdt-info__empty">未找到关联患者。</p>
      </section>

      <section class="mb-panel mdt-info__card">
        <h2 class="mdt-info__title">主诉摘要</h2>
        <p v-if="activeTask.purpose" class="mdt-info__text">
          <span class="mdt-info__label">会诊目的：</span>{{ activeTask.purpose }}
        </p>
        <p class="mdt-info__text">{{ activeTask.chiefComplaint }}</p>
        <div v-if="patient" class="symptom-tags">
          <el-tag
            v-for="item in patient.currentSymptoms"
            :key="item"
            size="small"
            effect="plain"
            round
          >
            {{ item }}
          </el-tag>
        </div>
      </section>

      <section v-if="storeTask" class="mb-panel mdt-info__card">
        <header class="ai-card__head">
          <h2 class="mdt-info__title">会诊收费方案</h2>
          <el-tag
            :type="storeTask.feeType === 'paid' ? 'warning' : 'success'"
            size="small"
            effect="plain"
            round
          >
            {{ storeTask.feeType === 'paid' ? `收费 ¥${Number(storeTask.feeAmount || 0).toFixed(2)}` : '免费' }}
          </el-tag>
        </header>
        <p class="mdt-info__text">
          <span class="mdt-info__label">患者确认：</span>
          {{ storeTask.feeConfirmedAt ? '已确认收费方案' : '尚未确认，患者需明确确认后才能开始会诊' }}
        </p>
        <p v-if="storeTask.feeConfirmedAt" class="mdt-info__text">
          <span class="mdt-info__label">确认时间：</span>{{ storeTask.feeConfirmedAt }}
        </p>
        <p v-if="storeTask.feeConfirmedAt" class="mdt-info__text">
          <span class="mdt-info__label">确认金额：</span>¥{{ Number(storeTask.feeConfirmedAmount || 0).toFixed(2) }}
        </p>
        <p v-if="storeTask.feeRevision" class="mdt-info__text mdt-info__text--muted">
          收费方案已调整 {{ storeTask.feeRevision }} 次，当前等待患者重新确认。
        </p>
        <el-button
          v-if="isFinalController && !['completed', 'cancelled'].includes(storeTask.taskStatus)"
          size="small"
          type="primary"
          plain
          @click="openFeeAdjust"
        >
          调整收费方案
        </el-button>
      </section>

      <section class="mb-panel mdt-info__card">
        <header class="ai-card__head">
          <h2 class="mdt-info__title">AI 协作 · 主智能体</h2>
          <StatusTag :status="aiPanel.coordinator.status" />
        </header>

        <div class="ai-master">
          <span class="ai-avatar">协</span>
          <div class="ai-master__main">
            <p class="ai-master__name">{{ aiPanel.coordinator.name }}</p>
            <p class="ai-master__role">{{ aiPanel.coordinator.role }}</p>
          </div>
        </div>

        <p class="ai-subtitle">当前任务</p>
        <p class="ai-text">{{ aiPanel.coordinator.currentTask }}</p>

        <p class="ai-subtitle">结构化病例摘要</p>
        <ul class="ai-dot-list">
          <li v-for="item in aiPanel.coordinator.summary" :key="item">{{ item }}</li>
        </ul>

        <p class="ai-subtitle">已完成的调度任务</p>
        <ul class="ai-task-list">
          <li v-for="item in aiPanel.coordinator.dispatched" :key="item">
            <el-icon><CircleCheck /></el-icon>
            <span>{{ item }}</span>
          </li>
        </ul>

        <p class="ai-subtitle">当前协调状态</p>
        <p class="ai-text">{{ aiPanel.coordinator.coordination }}</p>

        <p class="ai-subtitle">最终意见状态</p>
        <p class="ai-text">{{ aiFinalStatusText }}</p>
      </section>

      <section class="mb-panel mdt-info__card">
        <header class="ai-card__head">
          <h2 class="mdt-info__title">专科智能体</h2>
          <span class="ai-count">{{ aiPanel.specialists.length }} 个</span>
        </header>

        <ul v-if="aiPanel.specialists.length" class="agent-list">
          <li v-for="agent in aiPanel.specialists" :key="agent.id">
            <button
              type="button"
              class="agent-item"
              :class="{ 'agent-item--active': agent.id === selectedSpecialist?.id }"
              @click="selectedAgentId = agent.id"
            >
              <span class="agent-item__main">
                <span class="agent-item__name">{{ agent.name }}</span>
                <span class="agent-item__spec">{{ agent.specialty }}</span>
              </span>
              <StatusTag :status="agent.status" />
            </button>
          </li>
        </ul>
        <p v-else class="ai-text">该会诊尚未调度专科智能体。</p>

        <div v-if="selectedSpecialist" class="agent-detail">
          <p class="ai-subtitle">专业分析意见</p>
          <p class="ai-text">{{ selectedSpecialist.opinion }}</p>

          <p class="ai-subtitle">分析依据</p>
          <ul class="ai-dot-list">
            <li v-for="item in selectedSpecialist.evidence" :key="item">{{ item }}</li>
          </ul>

          <p class="ai-subtitle">需要进一步关注的问题</p>
          <ul class="ai-question-list">
            <li v-for="item in selectedSpecialist.questions" :key="item">{{ item }}</li>
          </ul>
        </div>
      </section>

      <section class="mb-panel mdt-info__card">
        <h2 class="mdt-info__title">参与医生</h2>
        <ul class="doctor-list">
          <li v-for="doctor in doctors" :key="doctor.id" class="doctor-item">
            <span class="doctor-item__avatar" :class="`mdt-msg__avatar--${doctor.tone}`">
              {{ doctor.name.slice(0, 1) }}
            </span>
            <div class="doctor-item__main">
              <p class="doctor-item__name">
                {{ doctor.name }}
                <span v-if="doctor.id === currentDoctorId" class="mdt-msg__me">我</span>
              </p>
              <p class="doctor-item__meta">{{ doctor.department }} · {{ doctor.title }}</p>
            </div>
          </li>
        </ul>
      </section>
    </aside>

    <MdtFinalOpinionDrawer
      v-model="finalVisible"
      :task="activeTask"
      :can-generate="false"
      @save="saveFinalReview"
      @confirm="confirmFinalOpinion"
    />

    <el-drawer
      v-model="patientCommVisible"
      class="patient-comm-drawer"
      size="620px"
      :append-to-body="false"
    >
      <template #header>
        <div class="comm-head">
          <div>
            <h2>患者沟通</h2>
            <p>{{ activeTask.topic }} · {{ patient?.name }}</p>
          </div>
          <el-tag
            v-if="patientParticipationLabel"
            size="small"
            effect="plain"
            round
          >
            {{ patientParticipationLabel }}
          </el-tag>
        </div>
      </template>

      <div class="comm-tabs">
        <button
          type="button"
          class="comm-tab"
          :class="{ 'comm-tab--active': patientCommTab === 'messages' }"
          @click="patientCommTab = 'messages'"
        >
          患者交流
        </button>
        <button
          type="button"
          class="comm-tab"
          :class="{ 'comm-tab--active': patientCommTab === 'supplements' }"
          @click="patientCommTab = 'supplements'"
        >
          补充资料
          <span v-if="patientSupplements.length">{{ patientSupplements.length }}</span>
        </button>
      </div>

      <div v-if="patientCommTab === 'messages'" class="comm-panel">
        <ul v-if="patientPublicMessages.length" class="comm-list">
          <li
            v-for="message in patientPublicMessages"
            :key="message.id"
            class="comm-item"
            :class="`comm-item--${message.senderRole}`"
          >
            <header class="comm-item__head">
              <strong>{{ message.senderName }}</strong>
              <span>{{ message.senderRole === 'doctor' ? '医生' : '患者' }}</span>
              <small>{{ message.createdAt }}</small>
            </header>
            <p class="comm-item__text">{{ message.content }}</p>
          </li>
        </ul>
        <p v-else class="comm-empty">暂无患者交流消息。</p>

        <div class="comm-reply">
          <textarea
            v-model="patientReply"
            rows="2"
            :disabled="!isActive"
            placeholder="向患者发送公开回复（AI 内部讨论不会发送给患者）"
            @keydown.enter.exact.prevent="sendPatientReply"
          ></textarea>
          <el-button type="primary" :disabled="!isActive || !patientReply.trim()" @click="sendPatientReply">
            回复患者
          </el-button>
        </div>
      </div>

      <div v-else class="comm-panel">
        <div v-if="patientSupplements.length" class="supplement-list">
          <article v-for="item in patientSupplements" :key="item.id" class="supplement-item">
            <header>
              <strong>患者补充资料</strong>
              <small>{{ item.createdAt }}</small>
            </header>
            <p v-if="item.symptoms"><span>症状描述：</span>{{ item.symptoms }}</p>
            <p v-if="item.change"><span>病情变化：</span>{{ item.change }}</p>
            <p v-if="item.attachmentName"><span>附件：</span>{{ item.attachmentName }}</p>
          </article>
        </div>
        <p v-else class="comm-empty">该患者暂未提交补充资料。</p>
      </div>
    </el-drawer>

    <el-dialog v-model="createVisible" title="发起会诊" width="560px" :append-to-body="false">
      <div class="create-form">
        <label class="create-field">
          <span class="create-field__label">患者</span>
          <el-select v-model="form.patientId" filterable placeholder="请选择患者">
            <el-option
              v-for="item in patients"
              :key="item.id"
              :label="`${item.name}（${item.id}）`"
              :value="item.id"
            />
          </el-select>
        </label>

        <label class="create-field">
          <span class="create-field__label">会诊主题</span>
          <el-input v-model="form.topic" placeholder="请输入会诊主题" maxlength="40" />
        </label>

        <label class="create-field">
          <span class="create-field__label">会诊目的</span>
          <el-input
            v-model="form.purpose"
            placeholder="例如：明确胸痛病因与后续随访方案"
            maxlength="60"
          />
        </label>

        <label class="create-field">
          <span class="create-field__label">病情摘要</span>
          <el-input
            v-model="form.summary"
            type="textarea"
            :rows="3"
            placeholder="请简要描述主诉、现病史与检查结果"
            maxlength="160"
          />
        </label>

        <label class="create-field">
          <span class="create-field__label">会诊时间</span>
          <el-input v-model="form.scheduledAt" placeholder="例如：2026-12-20 15:00" maxlength="30" />
        </label>

        <label class="create-field">
          <span class="create-field__label">收费方式</span>
          <el-select v-model="form.feeType">
            <el-option label="免费会诊（不生成支付订单）" value="free" />
            <el-option label="收费会诊（患者需确认金额）" value="paid" />
          </el-select>
        </label>

        <label v-if="form.feeType === 'paid'" class="create-field">
          <span class="create-field__label">会诊收费金额（元）</span>
          <el-input-number
            v-model="form.feeAmount"
            :min="1"
            :max="100000"
            :precision="2"
            :step="10"
            controls-position="right"
          />
        </label>

        <label class="create-field">
          <span class="create-field__label">给患者的邀请留言</span>
          <el-input
            v-model="form.inviteMessage"
            type="textarea"
            :rows="2"
            placeholder="选填：邀请患者参加会诊的说明"
            maxlength="120"
          />
        </label>

        <label class="create-field">
          <span class="create-field__label">邀请医生</span>
          <el-select v-model="form.doctorIds" multiple placeholder="至少邀请一位医生">
            <el-option
              v-for="doctor in inviteDoctors"
              :key="doctor.id"
              :label="`${doctor.name} · ${doctor.department}`"
              :value="doctor.id"
            />
          </el-select>
        </label>

        <p v-if="createError" class="create-error">{{ createError }}</p>
      </div>

      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCreate">确认发起</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="feeAdjustVisible"
      title="调整会诊收费方案"
      width="500px"
      :append-to-body="false"
    >
      <div class="create-form">
        <el-alert
          v-if="storeTask?.feeConfirmedAt"
          type="warning"
          :closable="false"
          show-icon
          title="患者已确认当前收费方案"
          description="调整后将取消原确认，患者需要重新确认新金额；已生成的支付订单金额不会改变。"
        />
        <label class="create-field">
          <span class="create-field__label">收费方式</span>
          <el-select v-model="feeAdjustForm.feeType">
            <el-option label="免费会诊" value="free" />
            <el-option label="收费会诊" value="paid" />
          </el-select>
        </label>
        <label v-if="feeAdjustForm.feeType === 'paid'" class="create-field">
          <span class="create-field__label">会诊收费金额（元）</span>
          <el-input-number
            v-model="feeAdjustForm.feeAmount"
            :min="1"
            :max="100000"
            :precision="2"
            :step="10"
            controls-position="right"
          />
        </label>
        <p v-if="feeAdjustError" class="create-error">{{ feeAdjustError }}</p>
      </div>
      <template #footer>
        <el-button @click="feeAdjustVisible = false">取消</el-button>
        <el-button type="primary" @click="submitFeeAdjust">确认调整并重新确认</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.mdt-room {
  display: grid;
  grid-template-areas:
    'chat video info'
    'composer composer info';
  grid-template-columns: minmax(360px, 0.76fr) minmax(0, 1.24fr) 288px;
  grid-template-rows: minmax(0, 1fr) auto;
  gap: 16px;
  height: calc(100vh - 112px);
  min-height: 620px;
}

/* 会诊结束后不再保留视频区，AI 协作工作区占据主区域 */
.mdt-room--ai-workspace {
  grid-template-areas: 'chat info';
  grid-template-columns: minmax(0, 1fr) 288px;
  grid-template-rows: minmax(0, 1fr);
}

.mdt-chat,
.mdt-video {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.mdt-chat {
  grid-area: chat;
}

.mdt-video {
  grid-area: video;
}

.mdt-taskbar {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  padding: 10px 16px 0;
}

.mdt-taskbar__select {
  width: min(320px, 58%);
}

.mdt-taskbar__count {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-taskbar__create {
  margin-left: auto;
}

.mdt-tasks__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px 10px;
}

.mdt-tasks__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.mdt-tasks__meta {
  display: flex;
  gap: 6px;
  align-items: center;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mdt-tasks__list {
  flex: 1;
  min-height: 0;
  padding: 0 10px 12px;
  overflow-y: auto;
}

.mdt-task {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  padding: 12px;
  text-align: left;
  border: 1px solid transparent;
  border-radius: var(--mb-radius-control);
  transition:
    background-color 0.16s ease,
    border-color 0.16s ease;
}

.mdt-task:hover {
  background-color: var(--mb-surface-muted);
}

.mdt-task--active {
  background-color: var(--mb-accent-soft);
  border-color: var(--mb-accent);
}

.mdt-task__top {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.mdt-task__patient {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.mdt-task__topic {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--mb-text-secondary);
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.mdt-task__time {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-chat__head {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--mb-border);
}

.mdt-chat__title h2 {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 600;
  color: var(--mb-text);
}

.mdt-chat__meta {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mdt-chat__status {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 6px;
  align-items: flex-end;
}

.mdt-summary-trigger {
  font-size: 12px;
}

.mdt-final-trigger {
  font-size: 12px;
}

.mdt-stages {
  display: flex;
  gap: 6px;
  padding: 10px 20px 8px;
  border-bottom: 1px solid var(--mb-border);
}

.mdt-stage {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  align-items: center;
  min-width: 0;
  opacity: 0.55;
}

.mdt-stage--done,
.mdt-stage--active {
  opacity: 1;
}

.mdt-stage__dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  font-size: 10px;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 50%;
}

.mdt-stage--done .mdt-stage__dot {
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  border-color: var(--mb-accent);
}

.mdt-stage--active .mdt-stage__dot {
  font-weight: 600;
  color: var(--mb-accent);
  background-color: transparent;
  border: 2px solid var(--mb-accent);
}

.mdt-stage__label {
  max-width: 100%;
  overflow: hidden;
  font-size: 10px;
  line-height: 1.3;
  color: var(--mb-text-muted);
  text-align: center;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mdt-stage--active .mdt-stage__label {
  font-weight: 500;
  color: var(--mb-accent);
}

.mdt-chat__members {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mdt-messages {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 16px;
  min-height: 0;
  padding: 18px 20px;
  overflow-y: auto;
}

.mdt-msg {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.mdt-msg__avatar,
.doctor-item__avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  border-radius: 50%;
}

.mdt-msg__avatar--teal {
  background-color: var(--mb-tone-teal);
}

.mdt-msg__avatar--amber {
  background-color: var(--mb-tone-amber);
}

.mdt-msg__avatar--violet {
  background-color: var(--mb-tone-violet);
}

.mdt-msg__avatar--slate {
  background-color: var(--mb-tone-slate);
}

.mdt-msg__main {
  flex: 1;
  min-width: 0;
}

.mdt-msg__head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: baseline;
  margin-bottom: 4px;
}

.mdt-msg__name {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.mdt-msg__me {
  padding: 0 5px;
  margin-left: 4px;
  font-size: 10px;
  font-weight: 500;
  color: var(--mb-accent);
  border: 1px solid var(--mb-accent);
  border-radius: 6px;
}

.mdt-msg__dept {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-msg__time {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-msg__reply {
  margin-left: auto;
}

.mdt-msg__quote {
  padding: 6px 10px;
  margin: 0 0 6px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
  border-left: 2px solid var(--mb-border-strong);
  border-radius: 4px;
}

.mdt-msg__content {
  display: inline-block;
  max-width: 100%;
  padding: 9px 12px;
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text);
  overflow-wrap: break-word;
  background-color: var(--mb-surface-muted);
  border-radius: 4px 10px 10px;
}

.mdt-msg--self .mdt-msg__content {
  background-color: var(--mb-accent-soft);
}

.mdt-msg--main_agent .mdt-msg__content {
  background-color: var(--mb-accent-soft);
  border-left: 3px solid var(--mb-accent);
}

.mdt-msg--specialist_agent .mdt-msg__content {
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border-strong);
}

.mdt-msg__badge {
  padding: 1px 6px;
  margin-left: 6px;
  font-size: 10px;
  font-weight: 500;
  border-radius: 6px;
  vertical-align: 1px;
}

.mdt-msg__badge--main {
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
}

.mdt-msg__badge--specialist {
  color: var(--mb-accent);
  border: 1px solid var(--mb-accent);
}

.mdt-msg__avatar--accent {
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
}

.mdt-composer {
  flex: none;
  padding: 12px 20px 16px;
  border-top: 1px solid var(--mb-border);
}

.mdt-composer--wide {
  grid-area: composer;
  padding: 10px 16px 12px;
  border: 1px solid var(--mb-border);
}

.mdt-video__head {
  display: flex;
  flex: none;
  gap: 10px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 14px 16px 10px;
  border-bottom: 1px solid var(--mb-border);
}

.mdt-video__title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.mdt-video__meta {
  margin: 3px 0 0;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.mdt-video__status {
  display: inline-flex;
  flex: none;
  gap: 5px;
  align-items: center;
  font-size: 11px;
  color: var(--mb-accent);
}

.mdt-video__status i {
  width: 6px;
  height: 6px;
  background-color: var(--mb-accent);
  border-radius: 50%;
}

.mdt-video__status--off {
  color: var(--mb-text-muted);
}

.mdt-video__status--off i {
  background-color: var(--mb-text-muted);
}

.mdt-video__stage {
  display: flex;
  flex: 1;
  min-height: 200px;
  padding: 14px;
}

.mdt-video__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 5px;
  align-items: center;
  justify-content: center;
  background:
    radial-gradient(circle at 50% 42%, var(--mb-accent-soft), transparent 62%),
    var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 12px;
}

.mdt-video__avatar,
.mdt-video-thumb__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 50%;
}

.mdt-video__avatar {
  width: 58px;
  height: 58px;
  font-size: 22px;
}

.mdt-video__main strong {
  font-size: 13px;
  color: var(--mb-text);
}

.mdt-video__main small,
.mdt-video__off small {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.mdt-video__sharing {
  margin-top: 4px;
  padding: 2px 8px;
  font-size: 10px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.mdt-video__off {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 6px;
  align-items: center;
  justify-content: center;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
  border: 1px dashed var(--mb-border);
  border-radius: 12px;
}

.mdt-video__off .el-icon {
  font-size: 26px;
}

.mdt-video__off strong {
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.mdt-video__thumbs {
  display: flex;
  flex: none;
  gap: 8px;
  padding: 0 14px 10px;
  overflow-x: auto;
}

.mdt-video-thumb {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 4px;
  align-items: center;
  width: 62px;
  padding: 7px 6px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 8px;
}

.mdt-video-thumb__avatar {
  width: 26px;
  height: 26px;
  font-size: 11px;
}

.mdt-video-thumb__name {
  max-width: 100%;
  overflow: hidden;
  font-size: 10px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mdt-video__controls {
  display: flex;
  flex: none;
  gap: 8px;
  align-items: center;
  justify-content: center;
  padding: 10px 14px;
  border-top: 1px solid var(--mb-border);
}

.mdt-video__btn {
  width: 32px;
  height: 32px;
}

.mdt-video__end {
  margin-left: auto;
}

.mdt-composer__reply {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  padding: 6px 10px;
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border-left: 2px solid var(--mb-accent);
  border-radius: 4px;
}

.mdt-composer__reply-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mdt-composer__cancel {
  flex: none;
  width: 20px;
  height: 20px;
  font-size: 16px;
  line-height: 1;
  color: var(--mb-text-muted);
  border-radius: 50%;
}

.mdt-composer__cancel:hover {
  color: var(--mb-text);
  background-color: var(--mb-surface-raised);
}

.mdt-composer__row {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}

.mdt-composer__field {
  position: relative;
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  padding: 8px 12px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.mdt-composer__field:focus-within {
  border-color: var(--mb-accent);
}

.mdt-composer__field :deep(.attach-picker) {
  display: contents;
}

.mdt-composer__field :deep(.attach-preview) {
  order: 0;
  margin: 0 0 6px;
}

.mdt-composer__field :deep(.attach-actions) {
  order: 2;
  margin: 4px 0 0;
}

.mdt-composer__field .mdt-composer__input {
  order: 1;
  width: 100%;
  min-height: 46px;
  padding: 2px 44px 2px 0;
  background-color: transparent;
  border: none;
  border-radius: 0;
}

.mdt-composer__input {
  flex: 1;
  width: 100%;
  min-width: 0;
  padding: 9px 52px 9px 12px;
  font: inherit;
  font-size: 13px;
  line-height: 1.6;
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
  outline: none;
  resize: none;
}

.mdt-composer__input::placeholder {
  color: var(--mb-text-muted);
}

.mdt-composer__input:focus {
  border-color: var(--mb-accent);
}

.mdt-composer__send {
  position: absolute;
  right: 10px;
  bottom: 10px;
  width: 30px;
  height: 30px;
  padding: 0;
}

.mdt-composer__send.is-disabled {
  color: var(--mb-text-muted);
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
}

.ai-card__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.ai-card__head .mdt-info__title {
  margin: 0;
}

.ai-count {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.ai-master {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  margin-bottom: 4px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.ai-avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  border-radius: 9px;
}

.ai-master__main {
  min-width: 0;
}

.ai-master__name {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.ai-master__role {
  margin: 2px 0 0;
  font-size: 11px;
  line-height: 1.5;
  color: var(--mb-text-muted);
}

.ai-subtitle {
  margin: 12px 0 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-text-secondary);
}

.ai-text {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.ai-dot-list,
.ai-question-list {
  margin: 0;
  padding-left: 16px;
  font-size: 12px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.ai-dot-list {
  list-style: disc;
}

.ai-question-list {
  padding-left: 18px;
  list-style: decimal;
}

.ai-task-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ai-task-list li {
  display: flex;
  gap: 6px;
  align-items: flex-start;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-secondary);
}

.ai-task-list .el-icon {
  flex: none;
  margin-top: 3px;
  color: var(--mb-accent);
}

.ai-workflow .ai-subtitle {
  margin-top: 12px;
}

.ai-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.ai-actions .el-button {
  margin-left: 0;
  font-size: 12px;
}

.ai-hint {
  margin: 6px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.dispatch-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.dispatch-item {
  padding: 10px 12px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.dispatch-item__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.dispatch-item__agents {
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-text);
}

.dispatch-item__reason {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-secondary);
}

.dispatch-item__foot {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-top: 6px;
}

.dispatch-item__time {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.agent-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.agent-item {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 8px 10px;
  text-align: left;
  background-color: transparent;
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
  transition:
    background-color 0.16s ease,
    border-color 0.16s ease;
}

.agent-item:hover {
  background-color: var(--mb-surface-muted);
}

.agent-item--active {
  background-color: var(--mb-accent-soft);
  border-color: var(--mb-accent);
}

.agent-item__main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.agent-item__name {
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-text);
}

.agent-item__spec {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.agent-detail {
  padding-top: 12px;
  margin-top: 12px;
  border-top: 1px solid var(--mb-border);
}

.agent-detail .ai-subtitle:first-child {
  margin-top: 0;
}

.mdt-info {
  display: flex;
  grid-area: info;
  flex-direction: column;
  gap: 16px;
  min-height: 0;
  overflow-y: auto;
}

.mdt-info__card {
  padding: 16px 18px;
}

.mdt-info__title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.patient-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.patient-row {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.patient-row strong {
  font-weight: 500;
  color: var(--mb-text);
}

.mdt-info__text {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.mdt-info__text--muted {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.symptom-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.doctor-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.doctor-item {
  display: flex;
  gap: 10px;
  align-items: center;
}

.doctor-item__avatar {
  width: 30px;
  height: 30px;
  font-size: 12px;
}

.doctor-item__main {
  min-width: 0;
}

.doctor-item__name {
  margin: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

.doctor-item__meta {
  margin: 2px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-tasks__create {
  padding: 0 10px 12px;
}

.mdt-create-btn {
  width: 100%;
}

.mdt-chat__ended {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-chat__opinion {
  font-size: 11px;
  color: var(--mb-text-secondary);
}

.mdt-archive {
  font-size: 12px;
}

.mdt-composer__locked {
  margin: 0 0 8px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mdt-composer__input:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.mdt-info__label {
  font-weight: 500;
  color: var(--mb-text);
}

.create-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.create-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.create-field__label {
  font-weight: 500;
  color: var(--mb-text);
}

.create-field :deep(.el-select) {
  width: 100%;
}

.create-error {
  margin: 0;
  font-size: 12px;
  color: var(--el-color-danger);
}

.comm-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.comm-head h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.comm-head p {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.comm-tabs {
  display: flex;
  gap: 6px;
  padding: 4px;
  margin-bottom: 14px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.comm-tab {
  flex: 1;
  padding: 6px 10px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-radius: 6px;
}

.comm-tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-surface);
}

.comm-tab span {
  margin-left: 4px;
  font-size: 10px;
}

.comm-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.comm-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.comm-item {
  padding: 10px 12px;
  background-color: var(--mb-surface-muted);
  border-left: 3px solid var(--mb-border-strong);
  border-radius: 6px;
}

.comm-item--patient {
  border-left-color: var(--mb-accent);
}

.comm-item__head {
  display: flex;
  gap: 6px;
  align-items: baseline;
  margin-bottom: 4px;
}

.comm-item__head strong {
  font-size: 12px;
  color: var(--mb-text);
}

.comm-item__head span {
  font-size: 10px;
  color: var(--mb-accent);
}

.comm-item__head small {
  margin-left: auto;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.comm-item__text {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.comm-empty {
  padding: 24px 0;
  font-size: 12px;
  color: var(--mb-text-muted);
  text-align: center;
}

.comm-reply {
  display: flex;
  gap: 8px;
  align-items: flex-end;
  padding-top: 12px;
  margin-top: 4px;
  border-top: 1px solid var(--mb-border);
}

.comm-reply textarea {
  flex: 1;
  min-width: 0;
  padding: 8px 10px;
  font: inherit;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
  outline: none;
  resize: none;
}

.comm-reply textarea:disabled {
  opacity: 0.6;
}

.supplement-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.supplement-item {
  padding: 12px 14px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.supplement-item header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 6px;
}

.supplement-item header strong {
  font-size: 12px;
  color: var(--mb-text);
}

.supplement-item header small {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.supplement-item p {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.supplement-item p span {
  color: var(--mb-text-muted);
}

@media (max-width: 1280px) {
  .mdt-room {
    grid-template-areas:
      'chat video'
      'composer composer'
      'info info';
    grid-template-columns: minmax(320px, 0.82fr) minmax(360px, 1.18fr);
    height: auto;
    min-height: 0;
  }

  .mdt-chat {
    min-height: 520px;
  }

  .mdt-video {
    min-height: 420px;
  }

  .mdt-info {
    flex-direction: row;
    flex-wrap: wrap;
    overflow: visible;
  }

  .mdt-info__card {
    flex: 1 1 240px;
  }

  .mdt-room--ai-workspace {
    grid-template-areas:
      'chat'
      'info';
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 1080px) {
  .mdt-room {
    grid-template-areas:
      'chat'
      'video'
      'composer'
      'info';
    grid-template-columns: minmax(0, 1fr);
  }

  .mdt-room--ai-workspace {
    grid-template-areas:
      'chat'
      'info';
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
