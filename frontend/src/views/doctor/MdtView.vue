<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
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
import { STAGES, getSummaryTemplate, getWorkflowSeed } from '@/mock/doctor/mdtWorkflow'
import {
  getFinalOpinionSeed,
  getFinalOpinionTemplate,
} from '@/mock/doctor/mdtFinalOpinions'
import MdtSummaryDrawer from '@/components/doctor/MdtSummaryDrawer.vue'
import MdtFinalOpinionDrawer from '@/components/doctor/MdtFinalOpinionDrawer.vue'
import AttachmentPicker from '@/components/chat/AttachmentPicker.vue'
import AttachmentCards from '@/components/chat/AttachmentCards.vue'
import { useMdtStore } from '@/stores/mdt'

const roomList = ref(  mdtTasks.map((task) => {
    const seed = getWorkflowSeed(task.id)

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
    }
  }),
)

const activeTaskId = ref(roomList.value[0].id)
const mdtStore = useMdtStore()
const draft = ref('')
const pendingAttachments = ref([])
const replyTarget = ref(null)
const messagesRef = ref(null)
const videoMicOn = ref(true)
const videoCameraOn = ref(true)
const screenSharing = ref(false)
const videoEnded = ref(false)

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
const messages = computed(() => activeTask.value.messages)
const doctors = computed(() => activeTask.value.doctors)
const isActive = computed(() => activeTask.value.status === '进行中')
const canEnd = computed(() => isActive.value && activeTask.value.initiatorId === currentDoctorId)
const finished = computed(
  () => activeTask.value.status === '已完成' || activeTask.value.status === '已归档',
)
const latestSummary = computed(
  () => activeTask.value.summaries[activeTask.value.summaries.length - 1] ?? null,
)
const canGenerateSummary = computed(
  () =>
    !finished.value &&
    latestSummary.value?.status !== '已确认' &&
    Boolean(getSummaryTemplate(activeTask.value.id, 0)),
)
const summaryVisible = ref(false)

const finalEligible = computed(
  () => activeTask.value.summaries.length > 0 || activeTask.value.stage >= 4,
)
const canGenerateFinalOpinion = computed(
  () =>
    !finished.value &&
    finalEligible.value &&
    Boolean(getFinalOpinionTemplate(activeTask.value.id, 0)),
)
const finalVisible = ref(false)

const latestFinalOpinion = computed(
  () => activeTask.value.finalOpinions[activeTask.value.finalOpinions.length - 1] ?? null,
)
const isArchived = computed(() => activeTask.value.status === '已归档')

function stageState(index) {
  const currentStage = activeTask.value.stage

  if (finished.value) return 'done'
  if (index + 1 < currentStage) return 'done'
  if (index + 1 === currentStage) return 'active'
  return 'pending'
}

const aiPanel = computed(() => {
  const config = getAiPanel(activeTask.value.id)
  if (config) return config

  return {
    coordinator: {
      name: '会诊协调智能体',
      role: '病例整理 · 专科调度 · 流程协调 · 结果汇总',
      status: '待命',
      currentTask: '等待医生讨论后调度专科智能体',
      summary: [
        `患者：${patient.value?.name ?? '未知患者'}（${activeTask.value.patientId}）`,
        `会诊主题：${activeTask.value.topic}`,
        `病情摘要：${activeTask.value.chiefComplaint}`,
      ],
      dispatched: ['完成病例结构化整理'],
      coordination: '本次会诊为新发起任务，专科智能体尚未调度（演示）。',
    },
    specialists: [],
  }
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
  scrollToBottom()
})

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

function endVideoMeeting() {
  if (videoEnded.value) return
  videoEnded.value = true
  screenSharing.value = false
  ElMessage.success('视频会诊已结束（模拟操作）')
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
})

function openCreate() {
  form.patientId = ''
  form.topic = ''
  form.purpose = ''
  form.summary = ''
  form.scheduledAt = ''
  form.inviteMessage = ''
  form.doctorIds = []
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

  createError.value = ''
  const now = new Date()
  const time = nowTime()
  const purpose = form.purpose.trim()
  const summary = form.summary.trim()
  const storeTask = mdtStore.createTask({
    patientId: form.patientId,
    topic: form.topic.trim(),
    reason: purpose,
    scheduledAt: form.scheduledAt.trim(),
    inviteMessage: form.inviteMessage.trim(),
    doctorIds: form.doctorIds,
    chiefDoctorId: currentDoctorId,
  })

  roomList.value.unshift({
    id: storeTask.id,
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

  activeTaskId.value = roomList.value[0].id
  createVisible.value = false
  ElMessage.success('会诊已创建（本地演示数据）')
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

async function handleEnd() {
  if (!canEnd.value) return

  try {
    await ElMessageBox.confirm('结束后将无法继续发送消息，历史消息仍可查看。', '结束会诊', {
      type: 'warning',
      confirmButtonText: '确认结束',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }

  const task = activeTask.value
  if (task.status !== '进行中') return

  const saved = mdtStore.completeTask(task.id, buildMdtReportDraft(task))
  if (!saved) {
    ElMessage.error('报告草稿生成失败，会诊尚未结束，请稍后重试')
    return
  }

  const now = new Date()
  task.status = '已完成'
  task.endedAt = `${formatDate(now)} ${nowTime()}`
  ElMessage.success('会诊已结束，报告草稿已提交报告审核')
}

function pushCoordinatorMessage(content) {
  messages.value.push({
    id: `M-AI-${Date.now()}`,
    type: 'main_agent',
    agentId: 'COORD',
    name: aiPanel.value.coordinator.name,
    department: 'AI 协作',
    tone: 'accent',
    time: nowTime(),
    content,
    replyTo: null,
  })
  scrollToBottom()
}

function openSummary() {
  summaryVisible.value = true
}

function openFinalOpinion() {
  finalVisible.value = true
}

function generateFinalOpinion() {
  const task = activeTask.value
  if (!canGenerateFinalOpinion.value) return

  const template = getFinalOpinionTemplate(task.id, task.finalOpinions.length)
  if (!template) return

  const now = new Date()
  task.finalOpinions.push({
    id: `FO-${task.id}-${task.finalOpinions.length + 1}`,
    taskId: task.id,
    version: task.finalOpinions.length + 1,
    createdAt: `${formatDate(now)} ${nowTime()}`,
    status: '待医生审核',
    source: '会诊协调智能体 · 会诊过程汇总',
    reviewContent: null,
    reviewedBy: '',
    reviewedAt: '',
    confirmedBy: '',
    confirmedAt: '',
    content: {
      ...template,
      specialistOpinions: [...template.specialistOpinions],
      doctorDiscussion: [...template.doctorDiscussion],
      risks: [...template.risks],
      followUp: [...template.followUp],
    },
  })

  ElMessage.success('最终综合意见已生成（本地演示）')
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
  const opinion = activeTask.value.finalOpinions.find((item) => item.id === id)
  if (!opinion || opinion.status !== '审核中' || isArchived.value) return

  try {
    await ElMessageBox.confirm(
      '确认后将锁定最终综合意见，并作为会诊归档内容。',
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

  const now = new Date()
  opinion.status = '已确认'
  opinion.confirmedBy = currentDoctor.name
  opinion.confirmedAt = `${formatDate(now)} ${nowTime()}`
  ElMessage.success('最终综合意见已确认')
}

async function handleArchive() {
  const task = activeTask.value
  if (task.status !== '已完成') return

  if (!latestFinalOpinion.value || latestFinalOpinion.value.status !== '已确认') {
    ElMessage.warning('需先确认最终综合意见后才能归档')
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

  const now = new Date()
  task.status = '已归档'
  task.archivedAt = `${formatDate(now)} ${nowTime()}`
  task.archivedBy = currentDoctor.name
  task.archivedVersion = latestFinalOpinion.value.version
  ElMessage.success('会诊已归档')
}

function generateSummary() {
  const task = activeTask.value
  if (!canGenerateSummary.value) return

  const template = getSummaryTemplate(task.id, task.summaries.length)
  if (!template) return

  const now = new Date()
  task.summaries.push({
    id: `S-${task.id}-${task.summaries.length + 1}`,
    version: task.summaries.length + 1,
    createdAt: `${formatDate(now)} ${nowTime()}`,
    status: '待医生确认',
    confirmedAt: '',
    content: { ...template },
  })

  if (task.stage < 4) task.stage = 4
  ElMessage.success('阶段性总结已生成（本地演示）')
}

function confirmSummary() {
  const summary = latestSummary.value
  if (!summary || summary.status !== '待医生确认' || finished.value) return

  summary.status = '已确认'
  summary.confirmedAt = `${formatDate(new Date())} ${nowTime()}`
  activeTask.value.stage = 5
  ElMessage.success('阶段性总结已确认')
}

function simulateIntake() {
  const task = activeTask.value
  if (finished.value || task.stage !== 1) return

  const specialists = aiPanel.value.specialists.map((item) => item.name)
  task.dispatches.push({
    id: `DSP-${Date.now()}`,
    specialists: specialists.length ? specialists : ['待分配专科智能体'],
    reason: '新会诊病例整理完成，按会诊主题调度专科智能体（演示）',
    status: '进行中',
    createdAt: `${formatDate(new Date())} ${nowTime()}`,
  })
  task.stage = 2
  pushCoordinatorMessage('已完成病例整理，正在调度专科智能体（演示）。')
}

function simulateAggregate() {
  if (finished.value || activeTask.value.stage !== 2) return

  activeTask.value.stage = 3
  pushCoordinatorMessage('已完成专科意见汇总，综合意见已同步到讨论区，进入多方讨论阶段。')
}

function markDisagreement() {
  if (finished.value) return
  pushCoordinatorMessage(
    '检测到意见分歧：各专科在检查优先级上存在不同判断，建议进一步讨论后再形成结论。',
  )
}

function triggerSummary() {
  if (finished.value) return
  if (activeTask.value.stage < 4) activeTask.value.stage = 4
  summaryVisible.value = true
}

function dispatchSpecialists() {
  const summary = latestSummary.value
  if (finished.value || !summary) return

  const specialists = aiPanel.value.specialists.map((item) => item.name).slice(0, 2)
  activeTask.value.dispatches.push({
    id: `DSP-${Date.now()}`,
    specialists: specialists.length ? specialists : ['待分配专科智能体'],
    reason: summary.content.openQuestions[0] ?? '阶段总结中的待解决问题',
    status: '进行中',
    createdAt: `${formatDate(new Date())} ${nowTime()}`,
  })
  pushCoordinatorMessage('已根据待解决问题发起专科补充分析，调度结果稍后返回讨论。')
}

function completeDispatch(dispatch) {
  if (dispatch.status === '已完成') return

  dispatch.status = '已完成'
  activeTask.value.stage = 3
  pushCoordinatorMessage(
    `专科补充分析已完成（${dispatch.specialists.join('、')}），返回医生讨论。`,
  )
}
</script>

<template>
  <section class="mdt-room">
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
          <span v-if="latestFinalOpinion" class="mdt-chat__opinion">
            最终意见：{{ latestFinalOpinion.status }}
          </span>
          <span v-if="activeTask.archivedAt" class="mdt-chat__ended">
            归档于 {{ activeTask.archivedAt }} · {{ activeTask.archivedBy }}
          </span>
          <el-button class="mdt-summary-trigger" size="small" @click="openSummary">
            阶段性总结
          </el-button>
          <el-button class="mdt-final-trigger" size="small" @click="openFinalOpinion">
            最终综合意见
          </el-button>
          <el-button class="patient-comm-btn" size="small" @click="openPatientComm">
            患者沟通
          </el-button>
          <el-button
            v-if="canEnd"
            class="mdt-end"
            type="danger"
            plain
            size="small"
            @click="handleEnd"
          >
            结束会诊
          </el-button>
          <el-button
            v-if="activeTask.status === '已完成'"
            class="mdt-archive"
            type="warning"
            plain
            size="small"
            @click="handleArchive"
          >
            归档会诊
          </el-button>
        </div>
      </header>

      <div class="mdt-stages">
        <div
          v-for="(stage, index) in STAGES"
          :key="stage.key"
          class="mdt-stage"
          :class="`mdt-stage--${stageState(index)}`"
        >
          <span class="mdt-stage__dot">{{ index + 1 }}</span>
          <span class="mdt-stage__label" :title="stage.label">{{ stage.label }}</span>
        </div>
      </div>

      <ul ref="messagesRef" class="mdt-messages">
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

    <section class="mdt-video mb-panel">
      <header class="mdt-video__head">
        <div>
          <h2 class="mdt-video__title">视频会诊</h2>
          <p class="mdt-video__meta">模拟视频界面 · 后续可接入 WebRTC</p>
        </div>
        <span class="mdt-video__status" :class="{ 'mdt-video__status--off': videoEnded }">
          <i></i>
          {{ videoEnded ? '会议已结束' : '已连接（模拟）' }}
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
          <strong>视频会议已结束</strong>
          <small>本阶段为模拟界面，不包含真实音视频连接</small>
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
          :disabled="videoEnded"
          @click="endVideoMeeting"
        >
          结束会议
        </el-button>
      </div>
    </section>

    <footer class="mdt-composer mdt-composer--wide mb-panel">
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

        <div v-if="!finished" class="ai-workflow">
          <p class="ai-subtitle">流程协调（演示）</p>
          <div class="ai-actions">
            <el-button
              v-if="activeTask.stage === 1"
              class="ai-action ai-action--intake"
              size="small"
              @click="simulateIntake"
            >
              模拟病例整理与调度
            </el-button>
            <el-button
              v-if="activeTask.stage === 2 && aiPanel.specialists.length"
              class="ai-action"
              size="small"
              @click="simulateAggregate"
            >
              汇总专科分析
            </el-button>
            <el-button
              v-if="activeTask.stage >= 2 && activeTask.stage <= 3"
              class="ai-action"
              size="small"
              @click="markDisagreement"
            >
              标记意见分歧
            </el-button>
            <el-button
              v-if="activeTask.stage <= 3"
              class="ai-action ai-action--summary"
              type="primary"
              plain
              size="small"
              @click="triggerSummary"
            >
              触发阶段性总结
            </el-button>
            <el-button
              v-if="
                latestSummary &&
                latestSummary.status === '待医生确认' &&
                latestSummary.content.openQuestions.length
              "
              class="ai-action ai-action--dispatch"
              type="danger"
              plain
              size="small"
              @click="dispatchSpecialists"
            >
              发起专科补充分析
            </el-button>
            <el-button
              class="ai-action ai-action--final"
              size="small"
              :disabled="!canGenerateFinalOpinion"
              @click="openFinalOpinion"
            >
              生成最终综合意见
            </el-button>
          </div>
          <p v-if="!canGenerateFinalOpinion" class="ai-hint">
            需先完成阶段性总结（或推进至总结阶段）后才能生成最终综合意见。
          </p>
        </div>

        <div v-if="activeTask.dispatches.length" class="ai-dispatch">
          <p class="ai-subtitle">调度任务</p>
          <ul class="dispatch-list">
            <li v-for="item in activeTask.dispatches" :key="item.id" class="dispatch-item">
              <div class="dispatch-item__head">
                <span class="dispatch-item__agents">{{ item.specialists.join('、') }}</span>
                <StatusTag :status="item.status" />
              </div>
              <p class="dispatch-item__reason">原因：{{ item.reason }}</p>
              <div class="dispatch-item__foot">
                <span class="dispatch-item__time">{{ item.createdAt }}</span>
                <el-button
                  v-if="!finished && item.status === '进行中'"
                  link
                  size="small"
                  type="primary"
                  @click="completeDispatch(item)"
                >
                  完成调度并返回讨论
                </el-button>
              </div>
            </li>
          </ul>
        </div>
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
      :can-generate="canGenerateFinalOpinion"
      @generate="generateFinalOpinion"
      @save="saveFinalReview"
      @confirm="confirmFinalOpinion"
    />

    <MdtSummaryDrawer
      v-model="summaryVisible"
      :task="activeTask"
      :can-generate="canGenerateSummary"
      @generate="generateSummary"
      @confirm="confirmSummary"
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
}
</style>
