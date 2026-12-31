<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close, Cpu, Document, Microphone, Paperclip, Picture, Top } from '@element-plus/icons-vue'

import PageHeader from '@/components/common/PageHeader.vue'
import {
  cancelAiConsultation,
  completeAiConsultation,
  createAiConsultation,
  downloadAiConsultationAttachment,
  getAiConsultation,
  listAiConsultationMessages,
  sendAiConsultationMessage,
} from '@/api/aiConsultations'
import {
  createAttachmentUploadSession,
  getAttachmentUploadSession,
  revokeAttachmentUploadSession,
} from '@/api/attachmentUploadSessions'
import { useAuthStore } from '@/stores/auth'
import { MAX_ATTACHMENTS_PER_MESSAGE, formatFileSize } from '@/utils/aiAttachmentRules'
import {
  agentDisplayName,
  consultationStatusLabel,
  formatDateTimeMinute,
  formatMessageTime,
  messageContentTypeLabel,
  messageSenderLabel,
  patientConsultationErrorText,
} from '@/utils/patientConsultationPresentation'
import qrcode from '@/vendor/qrcode.js'

const MESSAGE_PAGE_LIMIT = 200

const quickPrompts = [
  { label: '胸闷气短', text: '最近两周反复胸闷、气短，活动后更明显。' },
  { label: '头晕乏力', text: '这几天经常头晕、乏力，精神状态不太好。' },
  { label: '咳嗽发热', text: '咳嗽、低热三天，咽喉有点痛。' },
  { label: '血压升高', text: '在家测血压偏高，最高 150/95 mmHg。' },
]

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

const patientName = computed(() => authStore.user?.name || '患者')

const selected = ref(null)
const messages = ref([])
const messagesLoading = ref(false)
const detailError = ref('')
const messagesError = ref('')
const sendError = ref('')
const createError = ref('')
const actionError = ref('')

const draft = ref('')
const pendingAttachments = ref([])
const attachmentPreviews = ref({})
const failedAttachmentPreviews = ref({})
const attachmentPreviewRequests = new Set()
const messagePreviewUrls = new Map()
const sending = ref(false)
const creating = ref(false)
const ending = ref(false)
const cancelling = ref(false)
const confirming = ref(false)
const messagesRef = ref(null)

const qrDialogVisible = ref(false)
const qrLoading = ref(false)
const qrError = ref('')
const qrSession = ref(null)
const qrProcessedUploadIds = new Set()
let qrCreateRequestId = 0
let qrPollTimer = null
let qrPollInFlight = false

const SpeechRecognitionCtor =
  typeof window !== 'undefined'
    ? window.SpeechRecognition || window.webkitSpeechRecognition
    : null
const voiceSupported = Boolean(SpeechRecognitionCtor)
const listening = ref(false)
let recognition = null
let speechPrefix = ''
let speechFinalText = ''

let selectionRequestId = 0
let syncingQuery = false
let pendingClientId = ''
let pendingClientContent = ''
let pendingAttachmentKey = ''

const isBusy = computed(
  () =>
    creating.value ||
    sending.value ||
    ending.value ||
    cancelling.value ||
    confirming.value,
)

const queryConsultationId = computed(() => parseConsultationId(route.query.consultationId))

const selectedStatus = computed(() => selected.value?.status ?? null)
const isOngoing = computed(() => selectedStatus.value === 'ongoing')
const isCompleted = computed(() => selectedStatus.value === 'completed')
const isCancelled = computed(() => selectedStatus.value === 'cancelled')

const composerDisabled = computed(
  () =>
    isBusy.value ||
    messagesLoading.value ||
    Boolean(selectedStatus.value && selectedStatus.value !== 'ongoing'),
)

const hasReadyAttachments = computed(
  () =>
    pendingAttachments.value.length > 0 &&
    pendingAttachments.value.every((attachment) => attachment.uploadId),
)
const sendDisabled = computed(
  () =>
    composerDisabled.value ||
    listening.value ||
    (!draft.value.trim() && !pendingAttachments.value.length) ||
    (pendingAttachments.value.length > 0 && !hasReadyAttachments.value),
)
const attachmentDisabled = computed(
  () =>
    composerDisabled.value ||
    pendingAttachments.value.length >= MAX_ATTACHMENTS_PER_MESSAGE,
)
const quickDisabled = computed(
  () =>
    isBusy.value ||
    messagesLoading.value ||
    listening.value ||
    Boolean(selectedStatus.value && selectedStatus.value !== 'ongoing'),
)

const voiceDisabled = computed(
  () =>
    composerDisabled.value ||
    sending.value ||
    messagesLoading.value ||
    !voiceSupported,
)
const voiceButtonTitle = computed(() => {
  if (!voiceSupported) return '当前浏览器不支持语音输入'
  if (listening.value) return '结束语音输入'
  return '语音输入'
})

function publicAppBaseUrl() {
  const configured = String(import.meta.env.VITE_PUBLIC_APP_URL || '').trim()
  if (configured) return configured.replace(/\/+$/, '')
  const origin =
    typeof window !== 'undefined' ? window.location.origin : ''
  const basePath = String(import.meta.env.BASE_URL || '/').replace(/\/+$/, '')
  return `${origin}${basePath}`.replace(/\/+$/, '') || origin
}

const qrUploadUrl = computed(() => {
  const token = qrSession.value?.token
  if (!token) return ''
  return `${publicAppBaseUrl()}/mobile-attachment-upload?token=${encodeURIComponent(token)}`
})

const qrSvg = computed(() => {
  if (!qrUploadUrl.value) return ''
  try {
    const qr = qrcode(0, 'M')
    qr.addData(qrUploadUrl.value)
    qr.make()
    return qr.createSvgTag({ cellSize: 4, margin: 2, scalable: true })
  } catch {
    return ''
  }
})

const qrLocalhostWarning = computed(() => {
  if (!qrUploadUrl.value) return false
  try {
    const hostname = new URL(qrUploadUrl.value).hostname
    return ['localhost', '127.0.0.1', '::1'].includes(hostname)
  } catch {
    return false
  }
})

const canEndConsultation = computed(
  () =>
    isOngoing.value &&
    messages.value.length > 0 &&
    !messagesLoading.value &&
    !isBusy.value,
)

const canCancelConsultation = computed(
  () => isOngoing.value && !messagesLoading.value && !isBusy.value,
)

const informationGaps = computed(() => selected.value?.informationGaps ?? [])

const completionReady = computed(
  () => !informationGaps.value.length && Boolean(selected.value?.shouldSuggestEnd),
)

const visibleMessages = computed(() =>
  messages.value.filter((message) =>
    ['patient', 'main_agent'].includes(message?.senderType),
  ),
)

const consultStatus = computed(() => {
  if (messagesLoading.value) return '加载中'
  if (creating.value) return '创建中'
  if (!selected.value) return '待开始'
  if (selectedStatus.value === 'ongoing') {
    if (ending.value) return '结束中'
    if (sending.value) return '分析中'
    return visibleMessages.value.length ? '进行中' : '待开始'
  }
  return consultationStatusLabel(selectedStatus.value)
})

const consultStatusType = computed(
  () =>
    ({
      待开始: 'info',
      创建中: 'warning',
      加载中: 'info',
      分析中: 'warning',
      结束中: 'warning',
      进行中: 'primary',
      已完成: 'success',
      已取消: 'info',
    })[consultStatus.value] ?? 'info',
)

function parseConsultationId(value) {
  const raw = Array.isArray(value) ? value[0] : value
  const id = Number(raw)
  return Number.isInteger(id) && id > 0 ? id : null
}

function pickConsultation(source) {
  if (!source) return null
  return {
    id: source.id,
    title: source.title,
    chiefComplaint: source.chiefComplaint ?? null,
    status: source.status,
    lastSequenceNo: Number(source.lastSequenceNo ?? 0),
    shouldSuggestEnd: Boolean(source.shouldSuggestEnd),
    informationGaps: Array.isArray(source.informationGaps)
      ? source.informationGaps.filter((item) => typeof item === 'string')
      : [],
    startedAt: source.startedAt,
    endedAt: source.endedAt ?? null,
    createdAt: source.createdAt,
    updatedAt: source.updatedAt,
  }
}

function scrollToBottom() {
  nextTick(() => {
    const element = messagesRef.value
    if (element) element.scrollTop = element.scrollHeight
  })
}

function appendMessages(items) {
  const existing = new Set(messages.value.map((message) => message.id))
  for (const item of items) {
    if (item && !existing.has(item.id)) {
      messages.value.push(item)
      existing.add(item.id)
    }
  }
  ensureMessagePreviews(items)
  scrollToBottom()
}

function newClientMessageId() {
  const cryptoObject = globalThis.crypto
  if (cryptoObject?.randomUUID) return cryptoObject.randomUUID()
  if (cryptoObject?.getRandomValues) {
    const bytes = new Uint8Array(16)
    cryptoObject.getRandomValues(bytes)
    bytes[6] = (bytes[6] & 0x0f) | 0x40
    bytes[8] = (bytes[8] & 0x3f) | 0x80
    const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (char) => {
    const value = Math.floor(Math.random() * 16)
    const digit = char === 'x' ? value : (value & 0x3) | 0x8
    return digit.toString(16)
  })
}

function revokePreviewUrl(url) {
  if (url && typeof URL.revokeObjectURL === 'function') {
    URL.revokeObjectURL(url)
  }
}

function clearPendingAttachments() {
  pendingAttachments.value = []
}

function attachmentFallbackContent(attachments) {
  const names = attachments.map((attachment) => attachment.fileName).join('、')
  const allImages = attachments.every((attachment) => attachment.kind === 'image')
  return `${allImages ? '已发送图片' : '已发送文件'}：${names}`.slice(0, 2000)
}

function removePendingAttachment(attachment) {
  if (sending.value) return
  pendingAttachments.value = pendingAttachments.value.filter(
    (item) => item.localId !== attachment.localId,
  )
}

function attachmentSessionErrorMessage(error) {
  const status = error?.apiStatus ?? error?.status ?? null
  if (status === 404) return '问诊不存在，请重新进入后再试'
  if (status === 410) return '二维码已过期，请重新生成'
  if (status === 503) return '附件上传服务暂时不可用，请稍后重试'
  return '生成二维码失败，请检查网络后重试'
}

function stopQrPolling() {
  if (qrPollTimer) {
    clearInterval(qrPollTimer)
    qrPollTimer = null
  }
  qrPollInFlight = false
}

function addQrAttachments(items) {
  const incoming = Array.isArray(items) ? items : []
  let added = 0
  let skippedForCapacity = false
  for (const item of incoming) {
    const uploadId = String(item?.uploadId ?? '')
    if (!uploadId || qrProcessedUploadIds.has(uploadId)) continue
    if (pendingAttachments.value.length >= MAX_ATTACHMENTS_PER_MESSAGE) {
      qrProcessedUploadIds.add(uploadId)
      skippedForCapacity = true
      continue
    }
    if (
      pendingAttachments.value.some(
        (attachment) => attachment.uploadId === uploadId,
      )
    ) {
      qrProcessedUploadIds.add(uploadId)
      continue
    }
    qrProcessedUploadIds.add(uploadId)
    pendingAttachments.value.push({
      localId: `qr-${uploadId}`,
      fileName: item.fileName,
      sizeBytes: item.sizeBytes,
      kind: item.kind,
      mimeType: item.mimeType,
      uploadId,
      uploading: false,
      previewUrl: '',
      source: 'qr',
    })
    added += 1
  }
  if (skippedForCapacity) {
    ElMessage.warning(`每条消息最多添加 ${MAX_ATTACHMENTS_PER_MESSAGE} 个附件`)
  }
  return added
}

async function refreshQrSession() {
  if (!qrSession.value?.id || qrPollInFlight) return
  const sessionId = qrSession.value.id
  const token = qrSession.value.token
  qrPollInFlight = true
  try {
    const data = await getAttachmentUploadSession(sessionId)
    if (qrSession.value?.id !== sessionId) return
    qrSession.value = { ...data, token: qrSession.value.token || token }
    addQrAttachments(data.attachments)
  } catch (error) {
    if (qrSession.value?.id !== sessionId) return
    const status = error?.apiStatus ?? error?.status ?? null
    if (status === 404 || status === 410) {
      stopQrPolling()
      qrError.value = '二维码已过期，请重新生成'
      qrSession.value = null
    }
  } finally {
    qrPollInFlight = false
  }
}

async function createQrSession() {
  stopQrPolling()
  qrLoading.value = true
  qrError.value = ''
  qrSession.value = null
  qrProcessedUploadIds.clear()
  const requestId = ++qrCreateRequestId
  try {
    const created = await createAttachmentUploadSession({
      consultationId: selected.value?.id ?? null,
    })
    if (requestId !== qrCreateRequestId) return
    qrSession.value = created
    await refreshQrSession()
    if (requestId !== qrCreateRequestId) return
    if (qrSession.value?.id === created.id) {
      qrPollTimer = setInterval(refreshQrSession, 2000)
    }
  } catch (error) {
    if (requestId !== qrCreateRequestId) return
    qrError.value = attachmentSessionErrorMessage(error)
  } finally {
    if (requestId === qrCreateRequestId) qrLoading.value = false
  }
}

async function regenerateQrSession() {
  const previousId = qrSession.value?.id
  stopQrPolling()
  if (previousId) {
    try {
      await revokeAttachmentUploadSession(previousId)
    } catch {
      // 旧会话可能已经过期或被关闭，直接生成新会话即可。
    }
  }
  await createQrSession()
}

function openQrUpload() {
  if (attachmentDisabled.value) {
    ElMessage.warning(`每条消息最多添加 ${MAX_ATTACHMENTS_PER_MESSAGE} 个附件`)
    return
  }
  qrDialogVisible.value = true
  createQrSession()
}

function closeQrUpload() {
  cleanupQrSession()
  qrDialogVisible.value = false
}

function cleanupQrSession() {
  stopQrPolling()
  const sessionId = qrSession.value?.id
  qrSession.value = null
  qrError.value = ''
  qrLoading.value = false
  qrProcessedUploadIds.clear()
  qrCreateRequestId += 1
  if (sessionId) {
    revokeAttachmentUploadSession(sessionId).catch(() => {})
  }
}

function messageAttachmentPreview(attachment) {
  return attachmentPreviews.value[String(attachment?.id)] || ''
}

function messageAttachmentPreviewFailed(attachment) {
  return Boolean(failedAttachmentPreviews.value[String(attachment?.id)])
}

function revokeMessagePreviews() {
  for (const url of messagePreviewUrls.values()) {
    revokePreviewUrl(url)
  }
  messagePreviewUrls.clear()
  attachmentPreviews.value = {}
  failedAttachmentPreviews.value = {}
  attachmentPreviewRequests.clear()
}

async function loadMessageAttachmentPreview(attachment) {
  if (
    !attachment?.id ||
    attachment.kind !== 'image' ||
    attachmentPreviews.value[String(attachment.id)] ||
    attachmentPreviewRequests.has(String(attachment.id)) ||
    typeof URL.createObjectURL !== 'function'
  ) {
    return
  }
  const key = String(attachment.id)
  attachmentPreviewRequests.add(key)
  try {
    const blob = await downloadAiConsultationAttachment(attachment.id, {
      silent: true,
    })
    const url = URL.createObjectURL(blob)
    messagePreviewUrls.set(key, url)
    attachmentPreviews.value = { ...attachmentPreviews.value, [key]: url }
  } catch {
    failedAttachmentPreviews.value = {
      ...failedAttachmentPreviews.value,
      [key]: true,
    }
  } finally {
    attachmentPreviewRequests.delete(key)
  }
}

function ensureMessagePreviews(list) {
  for (const message of list || []) {
    for (const attachment of message?.attachments || []) {
      if (attachment.kind === 'image') {
        loadMessageAttachmentPreview(attachment)
      }
    }
  }
}

async function downloadMessageAttachment(attachment) {
  if (!attachment?.id) return
  try {
    const blob = await downloadAiConsultationAttachment(attachment.id)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = attachment.fileName || '附件'
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => revokePreviewUrl(url), 1000)
  } catch {
    // The shared request interceptor has already shown the error message.
  }
}

function messageSenderName(message) {
  if (message.senderType === 'patient') return patientName.value
  return agentDisplayName(message.agentName)
}

function messageAvatar(message) {
  return message.senderType === 'patient' ? '患' : 'AI'
}

async function loadAllMessages(consultationId) {
  let afterSequenceNo = 0
  let pages = 0
  const loaded = []

  while (pages < 100) {
    const data = await listAiConsultationMessages(consultationId, {
      afterSequenceNo,
      limit: MESSAGE_PAGE_LIMIT,
    })
    const items = Array.isArray(data?.items) ? data.items : []
    loaded.push(...items)
    if (!data?.hasMore) break
    const next = Number(data.nextAfterSequenceNo)
    if (!Number.isInteger(next) || next <= afterSequenceNo) break
    afterSequenceNo = next
    pages += 1
  }

  return loaded
}

function clearSelectedSession() {
  selectionRequestId += 1
  stopVoiceInput()
  selected.value = null
  messages.value = []
  messagesLoading.value = false
  detailError.value = ''
  messagesError.value = ''
  sendError.value = ''
  actionError.value = ''
  pendingClientId = ''
  pendingClientContent = ''
  pendingAttachmentKey = ''
  revokeMessagePreviews()
  clearPendingAttachments()
}

async function syncConsultationQuery(id) {
  if (queryConsultationId.value === id) return
  syncingQuery = true
  try {
    await router.replace({
      name: 'consultation',
      query: id ? { consultationId: String(id) } : {},
    })
  } catch {
    // 路由切换失败时仍按当前选择加载，不回退 Mock。
  } finally {
    syncingQuery = false
  }
}

async function loadConsultation(id, { prime = null } = {}) {
  const requestId = ++selectionRequestId
  stopVoiceInput()
  detailError.value = ''
  messagesError.value = ''
  sendError.value = ''
  actionError.value = ''
  messagesLoading.value = true
  messages.value = []
  pendingClientId = ''
  pendingClientContent = ''
  pendingAttachmentKey = ''
  revokeMessagePreviews()

  if (prime) selected.value = pickConsultation(prime)
  else selected.value = null

  try {
    const detail = await getAiConsultation(id)
    if (requestId !== selectionRequestId) return
    selected.value = pickConsultation(detail)

    try {
      const history = await loadAllMessages(id)
      if (requestId !== selectionRequestId) return
      messages.value = history
      ensureMessagePreviews(history)
      scrollToBottom()
    } catch (error) {
      if (requestId !== selectionRequestId) return
      messages.value = []
      messagesError.value = patientConsultationErrorText(error, 'messages')
    }

  } catch (error) {
    if (requestId !== selectionRequestId) return
    selected.value = null
    messages.value = []
    detailError.value = patientConsultationErrorText(error, 'detail')
  } finally {
    if (requestId === selectionRequestId) messagesLoading.value = false
  }
}

async function selectConsultation(consultation) {
  if (!consultation?.id) return
  selected.value = pickConsultation(consultation)
  messages.value = []
  sendError.value = ''
  await syncConsultationQuery(consultation.id)
  await loadConsultation(consultation.id, { prime: consultation })
}

function reloadSelected() {
  if (!selected.value || isBusy.value || messagesLoading.value) return
  loadConsultation(selected.value.id)
}

async function createNewConsultation({
  initialMessage = '',
  sendAfterCreate = false,
  attachments = [],
} = {}) {
  if (isBusy.value || messagesLoading.value) return
  const content = String(initialMessage ?? '').trim()
  creating.value = true
  createError.value = ''

  try {
    const created = await createAiConsultation({
      title: 'AI 智能问诊',
      ...(content ? { chiefComplaint: content.slice(0, 2000) } : {}),
    })
    await selectConsultation(created)
    if (sendAfterCreate && content) {
      draft.value = content
      await submitMessage(content, attachments)
    }
  } catch (error) {
    createError.value = patientConsultationErrorText(error, 'create')
  } finally {
    creating.value = false
  }
}

async function sendCurrentMessage() {
  if (isBusy.value || messagesLoading.value || listening.value) {
    return
  }
  const content = draft.value.trim()
  const attachments = pendingAttachments.value
  if (!content && !attachments.length) return
  if (attachments.length && !hasReadyAttachments.value) return
  const messageContent =
    content || attachmentFallbackContent(attachments)

  if (!selected.value) {
    await createNewConsultation({
      initialMessage: messageContent,
      sendAfterCreate: true,
      attachments,
    })
    return
  }
  if (selectedStatus.value !== 'ongoing') return

  await submitMessage(messageContent, attachments)
}

async function submitMessage(content, attachments = []) {
  if (
    sending.value ||
    !selected.value ||
    selectedStatus.value !== 'ongoing'
  ) {
    return
  }
  const consultationId = selected.value.id
  const baseSequenceNo = Number(selected.value.lastSequenceNo ?? 0)
  const uploadIds = attachments
    .map((attachment) => attachment.uploadId)
    .filter(Boolean)
  if (attachments.length && uploadIds.length !== attachments.length) return
  const attachmentKey = uploadIds.join(',')
  const clientMessageId =
    pendingClientId &&
    pendingClientContent === content &&
    pendingAttachmentKey === attachmentKey
      ? pendingClientId
      : newClientMessageId()

  pendingClientId = clientMessageId
  pendingClientContent = content
  pendingAttachmentKey = attachmentKey
  sending.value = true
  sendError.value = ''
  actionError.value = ''

  try {
    const payload = {
      content,
      baseSequenceNo,
      clientMessageId,
    }
    if (uploadIds.length) payload.attachmentUploadIds = uploadIds
    const response = await sendAiConsultationMessage(consultationId, payload)

    if (selected.value?.id !== consultationId) return

    selected.value = pickConsultation(response.consultation)
    appendMessages([response.patientMessage, response.replyMessage])

    pendingClientId = ''
    pendingClientContent = ''
    pendingAttachmentKey = ''
    clearPendingAttachments()
    if (draft.value.trim() === content) draft.value = ''

    if (response.consultation?.status === 'completed') {
      announceCompletion(response, { automatic: true })
    }

    scrollToBottom()
  } catch (error) {
    sendError.value = patientConsultationErrorText(error, 'send')
  } finally {
    sending.value = false
  }
}

function announceCompletion(response, { automatic = false, early = false } = {}) {
  const endedText = early ? '问诊已提前结束' : '问诊已结束'
  if (response.reportGenerationFailed) {
    ElMessage.warning(`${endedText}，但报告生成失败，请联系医护工作人员`)
  } else if (response.report) {
    ElMessage.success(
      automatic
        ? 'AI 已自动结束本次问诊，报告已生成，等待医生审核'
        : `${endedText}${early ? '，报告已生成并保留信息缺口' : '，报告已生成'}，等待医生审核`,
    )
  } else {
    ElMessage.warning(`${endedText}，但后端未返回报告`)
  }
}

async function completeConsultation() {
  if (!canEndConsultation.value || !selected.value) return
  const consultationId = selected.value.id
  const ready = completionReady.value
  const gaps = informationGaps.value
  const gapText = gaps.length ? `仍需补充：${gaps.join('、')}。` : ''
  const confirmMessage = ready
    ? '结束本问诊后将由后端生成待审核报告，且不能继续发送消息。确定结束问诊吗？'
    : `AI 尚未确认所有必要信息已完整。${gapText}现在结束会提前生成待审核报告，报告中会保留这些信息缺口。确定结束吗？`
  confirming.value = true
  actionError.value = ''

  try {
    await ElMessageBox.confirm(confirmMessage, ready ? '结束问诊' : '提前结束问诊', {
      confirmButtonText: ready ? '结束并生成报告' : '提前结束并生成报告',
      cancelButtonText: '继续问诊',
      type: 'warning',
    })
  } catch {
    confirming.value = false
    return
  }

  confirming.value = false
  if (selected.value?.id !== consultationId) return
  ending.value = true

  try {
    const response = await completeAiConsultation(consultationId, {
      allowIncomplete: !ready,
    })
    if (selected.value?.id !== consultationId) return
    selected.value = pickConsultation(response)
    announceCompletion(response, { early: !ready })
  } catch (error) {
    actionError.value = patientConsultationErrorText(error, 'complete')
  } finally {
    ending.value = false
  }
}

async function cancelConsultation() {
  if (!canCancelConsultation.value || !selected.value) return
  const consultationId = selected.value.id
  confirming.value = true
  actionError.value = ''

  try {
    await ElMessageBox.confirm(
      '取消后不能继续发送消息，也不会生成报告。确定取消本次问诊吗？',
      '取消问诊',
      {
        confirmButtonText: '确认取消',
        cancelButtonText: '继续问诊',
        type: 'warning',
      },
    )
  } catch {
    confirming.value = false
    return
  }

  confirming.value = false
  if (selected.value?.id !== consultationId) return
  cancelling.value = true

  try {
    const response = await cancelAiConsultation(consultationId)
    if (selected.value?.id !== consultationId) return
    selected.value = pickConsultation(response)
    ElMessage.success('问诊已取消，未生成报告')
  } catch (error) {
    actionError.value = patientConsultationErrorText(error, 'cancel')
  } finally {
    cancelling.value = false
  }
}

function handleQuickPrompt(prompt) {
  if (quickDisabled.value) return
  draft.value = prompt.text
  if (!selected.value) {
    createNewConsultation({
      initialMessage: prompt.text,
      sendAfterCreate: true,
    })
    return
  }
  if (selectedStatus.value !== 'ongoing') return
  sendCurrentMessage()
}

const SPEECH_ERROR_MESSAGES = {
  'not-allowed': '麦克风权限被拒绝，请在浏览器设置中允许后重试',
  'service-not-allowed': '语音输入暂不可用，请使用文字输入',
  'audio-capture': '未检测到麦克风，请检查设备后重试',
  'no-speech': '没有识别到语音，请重新点击语音按钮',
  network: '语音输入暂不可用，请使用文字输入',
}

function speechErrorMessage(code) {
  if (SPEECH_ERROR_MESSAGES[code]) return SPEECH_ERROR_MESSAGES[code]
  if (code === 'aborted') return ''
  return '语音输入失败，请重试或使用文字输入'
}

function restoreCommittedVoiceText() {
  const committed = [speechPrefix, speechFinalText.trim()].filter(Boolean).join(' ')
  draft.value = committed
}

function startVoiceInput() {
  if (voiceDisabled.value || recognition || !SpeechRecognitionCtor) return
  speechPrefix = draft.value.trim()
  speechFinalText = ''
  const instance = new SpeechRecognitionCtor()
  instance.lang = 'zh-CN'
  instance.interimResults = true
  instance.continuous = true
  recognition = instance

  instance.onstart = () => {
    if (recognition !== instance) return
    listening.value = true
  }
  instance.onresult = (event) => {
    if (recognition !== instance) return
    let finalText = ''
    let interimText = ''
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const transcript = event.results[index]?.[0]?.transcript ?? ''
      if (event.results[index]?.isFinal) finalText += transcript
      else interimText += transcript
    }
    if (finalText) speechFinalText += finalText
    const spoken = `${speechFinalText}${interimText}`.trim()
    if (spoken) {
      draft.value = [speechPrefix, spoken].filter(Boolean).join(' ')
    }
  }
  instance.onerror = (event) => {
    if (recognition !== instance) return
    listening.value = false
    recognition = null
    restoreCommittedVoiceText()
    const message = speechErrorMessage(event?.error)
    if (message) ElMessage.warning(message)
    try {
      instance.abort()
    } catch {
      // 浏览器已自行结束时忽略。
    }
  }
  instance.onend = () => {
    if (recognition !== instance) return
    listening.value = false
    recognition = null
  }

  try {
    instance.start()
  } catch {
    recognition = null
    listening.value = false
    restoreCommittedVoiceText()
    ElMessage.warning('无法启动语音输入，请使用文字输入')
  }
}

function stopVoiceInput() {
  const instance = recognition
  if (!instance) {
    listening.value = false
    return
  }
  try {
    instance.stop()
  } catch {
    try {
      instance.abort()
    } catch {
      // 浏览器不支持停止时直接释放本次识别对象。
    }
  }
  recognition = null
  listening.value = false
}

function toggleVoiceInput() {
  if (listening.value) {
    stopVoiceInput()
    return
  }
  startVoiceInput()
}

function resetPageData() {
  selectionRequestId += 1
  cleanupQrSession()
  stopVoiceInput()
  selected.value = null
  messages.value = []
  messagesLoading.value = false
  detailError.value = ''
  messagesError.value = ''
  sendError.value = ''
  createError.value = ''
  actionError.value = ''
  draft.value = ''
  sending.value = false
  creating.value = false
  ending.value = false
  cancelling.value = false
  confirming.value = false
  pendingClientId = ''
  pendingClientContent = ''
  pendingAttachmentKey = ''
  revokeMessagePreviews()
  clearPendingAttachments()
}

watch(
  queryConsultationId,
  (id) => {
    if (syncingQuery) return
    if (!id) {
      clearSelectedSession()
      return
    }
    if (selected.value?.id === id) return
    loadConsultation(id)
  },
  { immediate: true },
)

watch(
  () => authStore.isAuthenticated,
  (authenticated) => {
    if (!authenticated) resetPageData()
  },
)

watch(
  () => authStore.user?.patientId,
  (nextId, previousId) => {
    if (previousId !== undefined && previousId !== nextId) resetPageData()
  },
)

onBeforeUnmount(resetPageData)
</script>

<template>
  <section class="consult-page mb-page">
    <PageHeader
      title="AI 智能问诊"
      description="请点击下方语音按钮描述症状，AI 助手会逐步询问相关情况"
    />

    <div class="consult-layout">
      <section class="chat-panel mb-panel">
        <header class="chat-head">
          <div class="chat-head__main">
            <h2 class="chat-title">{{ selected?.title || 'AI 智能问诊' }}</h2>
            <p v-if="selected" class="chat-subtitle">
              问诊开始于 {{ formatDateTimeMinute(selected.startedAt || selected.createdAt) }}
            </p>
            <p v-else class="chat-subtitle">请输入症状开始问诊</p>
          </div>

          <div class="chat-head__actions">
            <el-button
              v-if="selected"
              text
              size="small"
              :loading="messagesLoading"
              :disabled="isBusy || messagesLoading"
              @click="reloadSelected"
            >
              刷新
            </el-button>
            <el-tag :type="consultStatusType" effect="plain" round>
              {{ consultStatus }}
            </el-tag>
          </div>
        </header>

        <div ref="messagesRef" class="chat-body">
          <el-alert
            v-if="detailError"
            class="selection-error"
            type="error"
            :closable="false"
            show-icon
            :title="detailError"
          >
            <el-button
              v-if="queryConsultationId"
              size="small"
              type="primary"
              plain
              @click="loadConsultation(queryConsultationId)"
            >
              重新加载
            </el-button>
          </el-alert>

          <el-alert
            v-if="messagesError"
            class="message-error"
            type="error"
            :closable="false"
            show-icon
            :title="messagesError"
          >
            <el-button
              v-if="selected"
              size="small"
              type="primary"
              plain
              @click="reloadSelected"
            >
              重试加载消息
            </el-button>
          </el-alert>

          <el-alert
            v-if="sendError"
            class="send-error"
            type="error"
            :closable="false"
            show-icon
            :title="sendError"
          />

          <div v-if="messagesLoading" class="chat-loading">
            <el-icon :size="20"><Cpu /></el-icon>
            <span>正在加载问诊记录与历史消息…</span>
          </div>

          <div v-else-if="!selected" class="welcome">
            <span class="welcome__icon">
              <el-icon :size="26"><Microphone /></el-icon>
            </span>
            <h3 class="welcome__title">请输入您的症状</h3>
            <p class="welcome__desc">
              点击下方语音按钮，说出您的不适；也可以直接输入文字。
            </p>
            <div class="welcome__chips">
              <button
                v-for="item in quickPrompts"
                :key="item.label"
                type="button"
                class="quick-chip"
                :disabled="quickDisabled"
                @click="handleQuickPrompt(item)"
              >
                {{ item.label }}
              </button>
            </div>
            <p class="welcome__note">
              发送第一条消息时会先创建问诊；AI 仅提供辅助参考，不能代替医生诊断。
            </p>
          </div>

          <div
            v-else-if="!visibleMessages.length && selectedStatus === 'ongoing'"
            class="welcome"
          >
            <span class="welcome__icon">
              <el-icon :size="26"><Microphone /></el-icon>
            </span>
            <h3 class="welcome__title">请描述您的症状</h3>
            <p class="welcome__desc">
              点击下方语音按钮开始描述，发送后 AI 助手会继续询问。
            </p>
            <div class="welcome__chips">
              <button
                v-for="item in quickPrompts"
                :key="item.label"
                type="button"
                class="quick-chip"
                :disabled="quickDisabled"
                @click="handleQuickPrompt(item)"
              >
                {{ item.label }}
              </button>
            </div>
            <p class="welcome__note">AI 仅提供辅助参考，不能代替医生诊断。</p>
          </div>

          <el-empty
            v-else-if="!visibleMessages.length"
            description="本次问诊没有可显示的消息"
          />

          <ul v-else class="message-list">
            <li
              v-for="message in visibleMessages"
              :key="message.id"
              class="msg"
              :class="`msg--${message.senderType}`"
            >
              <span
                class="msg__avatar"
                :class="
                  message.senderType === 'patient'
                    ? 'msg__avatar--patient'
                    : 'msg__avatar--accent'
                "
              >
                {{ messageAvatar(message) }}
              </span>

              <div class="msg__main">
                <div class="msg__head">
                  <span class="msg__name">{{ messageSenderName(message) }}</span>
                  <span
                    v-if="message.senderType !== 'patient'"
                    class="msg__badge msg__badge--main"
                  >
                    {{ messageSenderLabel(message.senderType) }}
                  </span>
                  <span v-if="message.senderType !== 'patient'" class="msg__role">
                    AI 辅助
                  </span>
                  <el-tag
                    v-if="message.contentType && message.contentType !== 'text'"
                    size="small"
                    type="info"
                    effect="plain"
                  >
                    {{ messageContentTypeLabel(message.contentType) }}
                  </el-tag>
                  <span class="msg__time">{{ formatMessageTime(message.createdAt) }}</span>
                </div>
                <p v-if="message.content" class="msg__content">{{ message.content }}</p>
                <p v-else-if="!message.attachments?.length" class="msg__content">
                  （无文本内容）
                </p>
                <div v-if="message.attachments?.length" class="msg__attachments">
                  <template
                    v-for="attachment in message.attachments"
                    :key="attachment.id"
                  >
                    <div
                      v-if="attachment.kind === 'image'"
                      class="msg__attachment msg__attachment--image"
                    >
                      <el-image
                        v-if="messageAttachmentPreview(attachment)"
                        class="msg__image"
                        :src="messageAttachmentPreview(attachment)"
                        :preview-src-list="[messageAttachmentPreview(attachment)]"
                        fit="cover"
                        preview-teleported
                        :alt="attachment.fileName"
                      />
                      <div v-else class="msg__attachment-placeholder">
                        <el-icon><Picture /></el-icon>
                        <span>
                          {{
                            messageAttachmentPreviewFailed(attachment)
                              ? '图片加载失败'
                              : '图片加载中…'
                          }}
                        </span>
                      </div>
                    </div>
                    <button
                      v-else
                      type="button"
                      class="msg__attachment msg__attachment--file"
                      @click="downloadMessageAttachment(attachment)"
                    >
                      <el-icon><Document /></el-icon>
                      <span class="msg__attachment-name">{{ attachment.fileName }}</span>
                      <small>{{ formatFileSize(attachment.sizeBytes) }}</small>
                    </button>
                  </template>
                </div>
              </div>
            </li>
          </ul>

          <div v-if="sending" class="chat-pending">
            <span class="typing-dots"><i></i><i></i><i></i></span>
            <span class="typing-text">AI 正在分析并等待后端回复…</span>
          </div>
        </div>

        <footer class="composer">
          <div class="composer__chips">
            <span class="composer__chips-label">常见症状</span>
            <button
              v-for="item in quickPrompts"
              :key="item.label"
              type="button"
              class="quick-chip quick-chip--sm"
              :disabled="quickDisabled"
              @click="handleQuickPrompt(item)"
            >
              {{ item.label }}
            </button>
          </div>

          <div v-if="pendingAttachments.length" class="composer__attachments">
            <div
              v-for="attachment in pendingAttachments"
              :key="attachment.localId"
              class="composer__attachment"
              :class="`composer__attachment--${attachment.kind}`"
            >
              <img
                v-if="attachment.kind === 'image' && attachment.previewUrl"
                :src="attachment.previewUrl"
                class="composer__attachment-image"
                :alt="attachment.fileName"
              />
              <span v-else class="composer__attachment-icon">
                <el-icon><Picture v-if="attachment.kind === 'image'" /><Document v-else /></el-icon>
              </span>
              <span class="composer__attachment-text">
                <strong>{{ attachment.fileName }}</strong>
                <small>
                  {{ formatFileSize(attachment.sizeBytes) }}
                  · {{ attachment.uploading ? '上传中…' : '已上传' }}
                </small>
              </span>
              <button
                type="button"
                class="composer__attachment-remove"
                aria-label="移除附件"
                :disabled="sending || attachment.uploading"
                @click="removePendingAttachment(attachment)"
              >
                <el-icon><Close /></el-icon>
              </button>
            </div>
          </div>

          <div class="composer__tools">
            <el-button
              class="composer__attach"
              text
              aria-label="手机扫码上传附件"
              :disabled="attachmentDisabled"
              @click="openQrUpload"
            >
              <el-icon><Paperclip /></el-icon>
              手机扫码上传
            </el-button>
          </div>

          <div class="composer__row">
            <div class="composer__field">
              <button
                type="button"
                class="composer__voice-button"
                :class="{ 'is-listening': listening }"
                :disabled="voiceDisabled"
                :aria-pressed="listening"
                :aria-label="voiceButtonTitle"
                :title="voiceButtonTitle"
                @click="toggleVoiceInput"
              >
                <el-icon :size="18"><Microphone /></el-icon>
              </button>
              <textarea
                v-model="draft"
                class="composer__input"
                rows="2"
                :disabled="composerDisabled || listening"
                placeholder="语音识别结果会显示在这里，也可以直接输入症状…"
                @keydown.enter.exact.prevent="sendCurrentMessage"
              ></textarea>
              <el-button
                class="composer__send"
                circle
                type="primary"
                aria-label="发送消息"
                :loading="sending"
                :disabled="sendDisabled"
                @click="sendCurrentMessage"
              >
                <el-icon v-if="!sending"><Top /></el-icon>
              </el-button>
            </div>
          </div>

          <el-alert
            v-if="createError"
            class="composer__error"
            type="error"
            :closable="false"
            show-icon
            :title="createError"
          />

          <p class="composer__note">
            <template v-if="isCancelled">
              问诊已取消，不能继续发送，也不会生成报告。
            </template>
            <template v-else-if="isCompleted">
              问诊已结束，不能继续发送消息。
            </template>
            <template v-else>
              可点击输入框左侧语音按钮描述症状，也可以输入文字。检查单或图片请点击上方“手机扫码上传”（图片 10 MB 内、文件 20 MB 内，最多 5 个）；当前模型不读取附件正文，请用文字补充关键信息。
            </template>
          </p>

          <el-alert
            v-if="actionError"
            class="action-error"
            type="error"
            :closable="false"
            show-icon
            :title="actionError"
          />

          <div v-if="isOngoing" class="composer__actions">
            <el-button
              class="cancel-consult-btn"
              size="small"
              type="danger"
              plain
              :disabled="!canCancelConsultation"
              :loading="cancelling"
              @click="cancelConsultation"
            >
              取消问诊
            </el-button>
            <el-button
              class="end-consult-btn"
              size="small"
              type="primary"
              :disabled="!canEndConsultation"
              :loading="ending"
              @click="completeConsultation"
            >
              结束问诊
            </el-button>
          </div>
        </footer>
      </section>

    </div>

    <el-dialog
      v-model="qrDialogVisible"
      title="手机扫码上传附件"
      width="430px"
      :close-on-click-modal="false"
      @close="cleanupQrSession"
    >
      <div class="qr-upload-dialog">
        <div v-if="qrLoading" class="qr-upload-dialog__loading">
          <span class="qr-upload-dialog__spinner"></span>
          正在生成二维码…
        </div>

        <el-alert
          v-else-if="qrError"
          type="warning"
          :closable="false"
          show-icon
          :title="qrError"
        >
          <el-button
            size="small"
            type="primary"
            plain
            @click="regenerateQrSession"
          >
            重新生成二维码
          </el-button>
        </el-alert>

        <template v-else-if="qrSession">
          <div class="qr-upload-dialog__code" v-html="qrSvg"></div>
          <p class="qr-upload-dialog__title">请用手机扫码上传</p>
          <p class="qr-upload-dialog__desc">
            支持拍照、相册和文件选择，二维码有效至
            {{ formatDateTimeMinute(qrSession.expiresAt) }}
          </p>
          <el-alert
            v-if="qrLocalhostWarning"
            class="qr-upload-dialog__warning"
            type="warning"
            :closable="false"
            show-icon
            title="当前终端通过 localhost 访问，手机无法扫码"
            description="请使用局域网地址重新打开终端，或配置 VITE_PUBLIC_APP_URL。"
          />
          <p class="qr-upload-dialog__count">
            已接收 {{ qrSession.attachments?.length ?? 0 }} /
            {{ qrSession.maxFiles ?? MAX_ATTACHMENTS_PER_MESSAGE }} 个附件
          </p>
          <ul v-if="qrSession.attachments?.length" class="qr-upload-dialog__list">
            <li
              v-for="item in qrSession.attachments"
              :key="item.uploadId"
            >
              <span>{{ item.fileName }}</span>
              <small>{{ formatFileSize(item.sizeBytes) }}</small>
            </li>
          </ul>
          <p class="qr-upload-dialog__hint">
            上传完成后请点击“完成”，终端会自动把附件加入当前消息。
          </p>
        </template>
      </div>

      <template #footer>
        <el-button @click="closeQrUpload">完成</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.consult-page {
  padding-bottom: 0;
}

.consult-layout {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 1400px;
  height: calc(100vh - 196px);
  min-height: 720px;
  margin: 0 auto;
}

.chat-panel {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.chat-head {
  display: flex;
  flex: none;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--mb-border);
}

.chat-head__main {
  min-width: 0;
}

.chat-title {
  margin: 0;
  overflow: hidden;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-subtitle {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.chat-head__actions {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: flex-end;
}

.chat-body {
  flex: 1;
  min-height: 0;
  padding: 18px 20px;
  overflow-y: auto;
}

.chat-loading {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
  justify-content: center;
  min-height: 100%;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.chat-pending {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 12px;
}

.welcome {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 100%;
  padding: 24px 18px;
  text-align: center;
}

.welcome__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  margin-bottom: 14px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 16px;
}

.welcome__title {
  margin: 0 0 8px;
  font-size: 18px;
  font-weight: 600;
  color: var(--mb-text);
}

.welcome__desc {
  max-width: 460px;
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.welcome__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
  margin-top: 18px;
}

.welcome__note {
  margin: 16px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.quick-chip {
  padding: 5px 12px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: 999px;
  transition:
    border-color 0.16s ease,
    color 0.16s ease;
}

.quick-chip:hover:not(:disabled) {
  color: var(--mb-accent);
  border-color: var(--mb-accent);
}

.quick-chip:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.quick-chip--sm {
  padding: 3px 10px;
  font-size: 11px;
}

.message-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.msg {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.msg--patient {
  flex-direction: row-reverse;
}

.msg__avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  border-radius: 50%;
}

.msg__avatar--patient {
  background-color: var(--mb-accent);
}

.msg__avatar--accent {
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
}

.msg__main {
  max-width: 78%;
  min-width: 0;
}

.msg--patient .msg__main {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.msg__head {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: baseline;
  margin-bottom: 4px;
}

.msg--patient .msg__head {
  justify-content: flex-end;
}

.msg__name {
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-text);
}

.msg__badge {
  padding: 1px 6px;
  font-size: 10px;
  border-radius: 6px;
}

.msg__badge--main {
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
}

.msg__role {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.msg__time {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.msg__content {
  display: inline-block;
  max-width: 100%;
  padding: 9px 12px;
  margin: 0;
  font-size: 13px;
  line-height: 1.75;
  color: var(--mb-text-secondary);
  overflow-wrap: break-word;
  white-space: pre-wrap;
  background-color: var(--mb-surface-muted);
  border-radius: 4px 10px 10px;
}

.msg--patient .msg__content {
  color: var(--mb-text);
  background-color: var(--mb-accent-soft);
}

.msg--main_agent .msg__content {
  background-color: var(--mb-accent-soft);
  border-left: 3px solid var(--mb-accent);
}

.msg__attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.msg__attachment {
  display: flex;
  align-items: center;
  max-width: 280px;
  padding: 8px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 8px;
}

.msg__attachment--image {
  padding: 0;
  overflow: hidden;
}

.msg__image {
  display: block;
  width: 112px;
  height: 88px;
  cursor: zoom-in;
}

.msg__attachment-placeholder {
  display: flex;
  gap: 6px;
  align-items: center;
  justify-content: center;
  width: 112px;
  height: 88px;
  font-size: 11px;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
}

.msg__attachment--file {
  gap: 7px;
  max-width: 100%;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.msg__attachment--file:hover {
  border-color: var(--mb-accent);
}

.msg__attachment-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.msg__attachment--file small {
  flex: none;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.typing-dots {
  display: inline-flex;
  gap: 3px;
  align-items: center;
  padding: 6px 10px;
  background-color: var(--mb-surface-muted);
  border-radius: 999px;
}

.typing-dots i {
  width: 5px;
  height: 5px;
  background-color: var(--mb-text-muted);
  border-radius: 50%;
}

.typing-text {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.composer {
  flex: none;
  padding: 12px 20px 14px;
  border-top: 1px solid var(--mb-border);
}

.composer__attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.composer__attachment {
  display: flex;
  align-items: center;
  gap: 7px;
  max-width: 250px;
  padding: 5px 7px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 8px;
}

.composer__attachment-image,
.composer__attachment-icon {
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 5px;
}

.composer__attachment-image {
  object-fit: cover;
}

.composer__attachment-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface);
}

.composer__attachment-text {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.composer__attachment-text strong {
  overflow: hidden;
  font-size: 11px;
  font-weight: 600;
  color: var(--mb-text-secondary);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.composer__attachment-text small {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.composer__attachment-remove {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  padding: 0;
  color: var(--mb-text-muted);
  cursor: pointer;
  background: transparent;
  border: none;
}

.composer__attachment-remove:disabled {
  cursor: not-allowed;
  opacity: 0.4;
}

.composer__tools {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  margin-bottom: 6px;
}

.composer__attach {
  flex: none;
  height: 30px;
  padding: 0 6px;
  font-size: 12px;
  color: var(--mb-text-secondary);
}

.composer__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin-bottom: 8px;
}

.composer__chips-label {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.composer__voice-button {
  position: absolute;
  top: 50%;
  left: 8px;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  padding: 0;
  color: var(--mb-accent);
  cursor: pointer;
  background-color: var(--mb-accent-soft);
  border: 1px solid var(--mb-accent);
  border-radius: 50%;
  transform: translateY(-50%);
  transition:
    color 0.16s ease,
    background-color 0.16s ease,
    box-shadow 0.16s ease;
}

.composer__voice-button:hover:not(:disabled),
.composer__voice-button.is-listening {
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
}

.composer__voice-button.is-listening {
  animation: voice-pulse 1.2s ease-in-out infinite;
}

.composer__voice-button:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.composer__actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  margin-top: 10px;
}

.action-error {
  margin-top: 10px;
}

@keyframes voice-pulse {
  0%,
  100% {
    box-shadow: 0 0 0 0 var(--mb-accent-soft);
  }

  50% {
    box-shadow: 0 0 0 8px transparent;
  }
}

.composer__row {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}

.composer__field {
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

.composer__field:focus-within {
  border-color: var(--mb-accent);
}

.composer__field .composer__input {
  width: 100%;
  min-height: 46px;
  padding: 2px 44px 2px 44px;
  background-color: transparent;
  border: none;
  border-radius: 0;
}

.composer__input {
  flex: 1;
  min-width: 0;
  padding: 9px 12px;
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

.composer__input::placeholder {
  color: var(--mb-text-muted);
}

.composer__input:focus {
  border-color: var(--mb-accent);
}

.composer__input:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.composer__send {
  position: absolute;
  right: 10px;
  bottom: 10px;
  width: 30px;
  height: 30px;
  padding: 0;
}

.composer__send.is-disabled {
  color: var(--mb-text-muted);
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
}

.composer__error {
  margin-top: 8px;
}

.composer__note {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.qr-upload-dialog {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.qr-upload-dialog__loading {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: center;
  padding: 38px 0;
  font-size: 13px;
  color: var(--mb-text-muted);
}

.qr-upload-dialog__spinner {
  width: 28px;
  height: 28px;
  border: 3px solid var(--mb-border);
  border-top-color: var(--mb-accent);
  border-radius: 50%;
  animation: qr-spin 0.8s linear infinite;
}

.qr-upload-dialog__code {
  width: 220px;
  height: 220px;
  padding: 10px;
  margin: 4px auto 14px;
  background-color: #fff;
  border: 1px solid var(--mb-border);
  border-radius: 12px;
}

.qr-upload-dialog__code :deep(svg) {
  display: block;
  width: 100%;
  height: 100%;
}

.qr-upload-dialog__title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--mb-text);
}

.qr-upload-dialog__desc {
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.qr-upload-dialog__warning {
  width: 100%;
  margin-top: 12px;
  text-align: left;
}

.qr-upload-dialog__count {
  margin: 14px 0 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-accent);
}

.qr-upload-dialog__list {
  width: 100%;
  max-height: 150px;
  padding: 0;
  margin: 10px 0 0;
  overflow-y: auto;
  text-align: left;
  list-style: none;
}

.qr-upload-dialog__list li {
  display: flex;
  gap: 12px;
  justify-content: space-between;
  padding: 8px 10px;
  margin-bottom: 6px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border-radius: 8px;
}

.qr-upload-dialog__list li span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qr-upload-dialog__list li small {
  flex: none;
  color: var(--mb-text-muted);
}

.qr-upload-dialog__hint {
  margin: 12px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

@keyframes qr-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 1200px) {
  .consult-layout {
    height: auto;
    min-height: 0;
  }

  .chat-panel {
    min-height: 640px;
  }
}

@media (max-width: 720px) {
  .msg__main {
    max-width: 84%;
  }
}
</style>
