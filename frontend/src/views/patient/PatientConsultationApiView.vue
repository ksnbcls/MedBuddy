<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close, Cpu, Document, Paperclip, Picture, Top } from '@element-plus/icons-vue'

import PageHeader from '@/components/common/PageHeader.vue'
import {
  cancelAiConsultation,
  completeAiConsultation,
  createAiConsultation,
  downloadAiConsultationAttachment,
  getAiConsultation,
  listAiConsultationMessages,
  listAiConsultations,
  sendAiConsultationMessage,
  uploadAiConsultationAttachment,
} from '@/api/aiConsultations'
import { listPatientReports } from '@/api/patientReports'
import { useAuthStore } from '@/stores/auth'
import {
  agentDisplayName,
  consultationStatusLabel,
  consultationStatusType,
  formatDateTime,
  formatMessageTime,
  messageContentTypeLabel,
  messageSenderLabel,
  patientConsultationErrorText,
  reportStatusLabel,
  reportStatusType,
  riskLevelLabel,
  riskLevelType,
} from '@/utils/patientConsultationPresentation'

const LIST_PAGE_SIZE = 5
const MESSAGE_PAGE_LIMIT = 200
const REPORT_PAGE_SIZE = 100
const MAX_REPORT_PAGES = 20
const MAX_ATTACHMENTS_PER_MESSAGE = 5
const MAX_IMAGE_BYTES = 10 * 1024 * 1024
const MAX_FILE_BYTES = 20 * 1024 * 1024
const IMAGE_ATTACHMENT_EXTENSIONS = new Set(['jpg', 'jpeg', 'png', 'webp', 'gif'])
const FILE_ATTACHMENT_EXTENSIONS = new Set([
  'pdf',
  'doc',
  'docx',
  'xls',
  'xlsx',
  'txt',
  'csv',
])
const ATTACHMENT_ACCEPT = [
  '.jpg',
  '.jpeg',
  '.png',
  '.webp',
  '.gif',
  '.pdf',
  '.doc',
  '.docx',
  '.xls',
  '.xlsx',
  '.txt',
  '.csv',
  'image/jpeg',
  'image/png',
  'image/webp',
  'image/gif',
  'application/pdf',
].join(',')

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
const patientId = computed(() => authStore.user?.patientId ?? null)
const patientAccount = computed(() => authStore.user?.account || '—')

const consultations = ref([])
const listPage = ref(1)
const listTotal = ref(0)
const listLoading = ref(false)
const listLoaded = ref(false)
const listError = ref('')

const selected = ref(null)
const messages = ref([])
const messagesLoading = ref(false)
const detailError = ref('')
const messagesError = ref('')
const sendError = ref('')
const createError = ref('')
const actionError = ref('')

const reportInfo = ref(null)
const reportGenerationFailed = ref(false)
const reportLoading = ref(false)
const reportError = ref('')

const draft = ref('')
const fileInputRef = ref(null)
const pendingAttachments = ref([])
const uploadingAttachments = ref(0)
const attachmentPreviews = ref({})
const failedAttachmentPreviews = ref({})
const attachmentPreviewRequests = new Set()
const pendingPreviewUrls = new Map()
const messagePreviewUrls = new Map()
const sending = ref(false)
const creating = ref(false)
const ending = ref(false)
const cancelling = ref(false)
const confirming = ref(false)
const messagesRef = ref(null)

let listRequestId = 0
let selectionRequestId = 0
let reportRequestId = 0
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

const hasUploadingAttachments = computed(
  () =>
    uploadingAttachments.value > 0 ||
    pendingAttachments.value.some((attachment) => attachment.uploading),
)
const hasReadyAttachments = computed(
  () =>
    pendingAttachments.value.length > 0 &&
    pendingAttachments.value.every(
      (attachment) => attachment.uploadId && !attachment.uploading,
    ),
)
const sendDisabled = computed(
  () =>
    composerDisabled.value ||
    hasUploadingAttachments.value ||
    (!draft.value.trim() && !pendingAttachments.value.length) ||
    (pendingAttachments.value.length > 0 && !hasReadyAttachments.value),
)
const attachmentDisabled = computed(
  () =>
    composerDisabled.value ||
    hasUploadingAttachments.value ||
    pendingAttachments.value.length >= MAX_ATTACHMENTS_PER_MESSAGE,
)
const quickDisabled = computed(
  () =>
    isBusy.value ||
    messagesLoading.value ||
    Boolean(selectedStatus.value && selectedStatus.value !== 'ongoing'),
)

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

const allowIncompleteCompletion = computed(
  () =>
    Boolean(selected.value) &&
    (!selected.value.shouldSuggestEnd || informationGaps.value.length > 0),
)

const visibleMessages = computed(() =>
  messages.value.filter((message) =>
    ['patient', 'main_agent'].includes(message?.senderType),
  ),
)

const activeTopic = computed(() => {
  if (selected.value?.chiefComplaint) return selected.value.chiefComplaint
  return (
    visibleMessages.value.find((message) => message.senderType === 'patient')?.content ?? ''
  )
})

const aiAgentNames = computed(() => {
  const names = []
  visibleMessages.value.forEach((message) => {
    if (
      message.senderType === 'main_agent' &&
      message.agentName &&
      !names.includes(message.agentName)
    ) {
      names.push(message.agentName)
    }
  })
  return names.map((name) => agentDisplayName(name))
})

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

const reportState = computed(() => {
  if (!selected.value) return null
  if (isCancelled.value) {
    return {
      label: '已取消，不生成报告',
      type: 'info',
      detail: '取消问诊不会触发报告生成。',
    }
  }
  if (isOngoing.value) {
    if (ending.value) {
      return {
        label: '报告生成中…',
        type: 'warning',
        detail: '后端正在结束问诊并生成待审核报告。',
      }
    }
    return {
      label: sending.value ? 'AI 分析中' : '问诊进行中',
      type: sending.value ? 'warning' : 'primary',
      detail: '问诊结束后，后端会自动生成报告并进入医生审核流程。',
    }
  }
  if (ending.value) {
    return {
      label: '报告生成中…',
      type: 'warning',
      detail: '后端正在尝试生成报告。',
    }
  }
  if (reportGenerationFailed.value) {
    return {
      label: '报告生成失败',
      type: 'danger',
      detail: '问诊已完成，但后端报告生成失败。请点击“重试生成报告”。',
    }
  }
  if (reportLoading.value) {
    return {
      label: '报告状态查询中…',
      type: 'info',
      detail: '正在从后端查询该问诊对应的报告状态。',
    }
  }
  if (reportError.value) {
    return {
      label: '报告状态暂不可用',
      type: 'warning',
      detail: reportError.value,
    }
  }
  if (reportInfo.value) {
    let detail = '仅展示报告状态，不展示完整报告正文。'
    if (reportInfo.value.reviewStatus === 'returned') {
      detail = reportInfo.value.reviewerComment
        ? `退回原因：${reportInfo.value.reviewerComment}`
        : '报告已被医生退回，本轮不展示完整正文。'
    } else if (reportInfo.value.reviewStatus === 'approved') {
      detail = '报告已通过医生审核；本轮不展示完整报告正文，也不处理支付。'
    }
    return {
      label: reportStatusLabel(reportInfo.value.reviewStatus),
      type: reportStatusType(reportInfo.value.reviewStatus),
      detail,
    }
  }
  return {
    label: '报告未生成',
    type: 'warning',
    detail: '后端未找到该问诊对应的报告，可尝试重试生成。',
  }
})

const canRetryReport = computed(
  () =>
    isCompleted.value &&
    !isBusy.value &&
    !reportLoading.value &&
    !reportError.value &&
    (!reportInfo.value || reportGenerationFailed.value),
)

const canRequeryReport = computed(
  () => isCompleted.value && !isBusy.value && !reportLoading.value && Boolean(reportError.value),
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
    consultationNo: source.consultationNo,
    title: source.title,
    chiefComplaint: source.chiefComplaint ?? null,
    status: source.status,
    riskLevel: source.riskLevel ?? null,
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

function normalizeReport(source) {
  if (!source) return null
  return {
    id: source.id,
    reportNo: source.reportNo,
    reportType: source.reportType,
    aiConsultationId: source.aiConsultationId,
    title: source.title,
    reviewStatus: source.reviewStatus,
    contentAvailable: Boolean(source.contentAvailable),
    publishedAt: source.publishedAt ?? null,
    reviewerComment: source.reviewerComment ?? null,
    createdAt: source.createdAt,
    updatedAt: source.updatedAt,
  }
}

function applyReport(source, failed = false) {
  reportInfo.value = normalizeReport(source)
  reportGenerationFailed.value = Boolean(failed)
  reportError.value = ''
}

function clearReport() {
  reportInfo.value = null
  reportGenerationFailed.value = false
  reportError.value = ''
  reportLoading.value = false
}

function updateListItem(consultation) {
  if (!consultation) return
  consultations.value = consultations.value.map((item) =>
    item.id === consultation.id ? { ...item, ...consultation } : item,
  )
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

function formatFileSize(sizeBytes) {
  const size = Number(sizeBytes)
  if (!Number.isFinite(size) || size <= 0) return '0 KB'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

function attachmentExtension(fileName) {
  const match = /\.([^.]+)$/.exec(String(fileName || ''))
  return match ? match[1].toLowerCase() : ''
}

function attachmentKind(fileName) {
  const extension = attachmentExtension(fileName)
  if (IMAGE_ATTACHMENT_EXTENSIONS.has(extension)) return 'image'
  if (FILE_ATTACHMENT_EXTENSIONS.has(extension)) return 'file'
  return ''
}

function attachmentValidationMessage(file) {
  if (!file || !file.size) return '附件不能为空'
  const kind = attachmentKind(file.name)
  if (!kind) return '仅支持 JPG、PNG、WebP、GIF、PDF、Word、Excel、TXT 和 CSV 文件'
  if (String(file.name).length > 255) return '附件文件名不能超过 255 个字符'
  const limit = kind === 'image' ? MAX_IMAGE_BYTES : MAX_FILE_BYTES
  if (file.size > limit) {
    return kind === 'image' ? '单张图片不能超过 10 MB' : '单个文件不能超过 20 MB'
  }
  return ''
}

function revokePreviewUrl(url) {
  if (url && typeof URL.revokeObjectURL === 'function') {
    URL.revokeObjectURL(url)
  }
}

function revokePendingAttachmentPreview(attachment) {
  if (attachment?.previewUrl) {
    revokePreviewUrl(attachment.previewUrl)
    pendingPreviewUrls.delete(attachment.localId)
  }
}

function clearPendingAttachments() {
  for (const attachment of pendingAttachments.value) {
    revokePendingAttachmentPreview(attachment)
  }
  pendingAttachments.value = []
  uploadingAttachments.value = 0
}

function attachmentFallbackContent(attachments) {
  const names = attachments.map((attachment) => attachment.fileName).join('、')
  const allImages = attachments.every((attachment) => attachment.kind === 'image')
  return `${allImages ? '已发送图片' : '已发送文件'}：${names}`.slice(0, 2000)
}

function openAttachmentPicker() {
  if (attachmentDisabled.value) return
  fileInputRef.value?.click()
}

function handleAttachmentInputChange(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  if (!files.length || attachmentDisabled.value) return
  const available = MAX_ATTACHMENTS_PER_MESSAGE - pendingAttachments.value.length
  if (available <= 0) {
    ElMessage.warning(`每条消息最多添加 ${MAX_ATTACHMENTS_PER_MESSAGE} 个附件`)
    return
  }
  if (files.length > available) {
    ElMessage.warning(`每条消息最多添加 ${MAX_ATTACHMENTS_PER_MESSAGE} 个附件，已忽略超出部分`)
  }
  for (const file of files.slice(0, available)) {
    addPendingAttachment(file)
  }
}

async function addPendingAttachment(file) {
  const validation = attachmentValidationMessage(file)
  if (validation) {
    ElMessage.warning(validation)
    return
  }
  if (pendingAttachments.value.length >= MAX_ATTACHMENTS_PER_MESSAGE) {
    ElMessage.warning(`每条消息最多添加 ${MAX_ATTACHMENTS_PER_MESSAGE} 个附件`)
    return
  }

  const localId = newClientMessageId()
  const kind = attachmentKind(file.name)
  const previewUrl =
    kind === 'image' && typeof URL.createObjectURL === 'function'
      ? URL.createObjectURL(file)
      : ''
  if (previewUrl) pendingPreviewUrls.set(localId, previewUrl)
  const item = {
    localId,
    fileName: file.name,
    sizeBytes: file.size,
    kind,
    mimeType: file.type || '',
    uploadId: '',
    uploading: true,
    previewUrl,
  }
  pendingAttachments.value.push(item)
  uploadingAttachments.value += 1

  try {
    const uploaded = await uploadAiConsultationAttachment(file)
    const current = pendingAttachments.value.find(
      (attachment) => attachment.localId === localId,
    )
    if (!current) return
    current.uploadId = uploaded.uploadId
    current.kind = uploaded.kind
    current.fileName = uploaded.fileName
    current.mimeType = uploaded.mimeType
    current.sizeBytes = uploaded.sizeBytes
    current.uploading = false
  } catch {
    const current = pendingAttachments.value.find(
      (attachment) => attachment.localId === localId,
    )
    if (current) {
      revokePendingAttachmentPreview(current)
      pendingAttachments.value = pendingAttachments.value.filter(
        (attachment) => attachment.localId !== localId,
      )
    }
  } finally {
    uploadingAttachments.value = Math.max(0, uploadingAttachments.value - 1)
  }
}

function removePendingAttachment(attachment) {
  if (sending.value || attachment?.uploading) return
  revokePendingAttachmentPreview(attachment)
  pendingAttachments.value = pendingAttachments.value.filter(
    (item) => item.localId !== attachment.localId,
  )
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

function reportLookupPageSize() {
  return REPORT_PAGE_SIZE
}

async function findPatientReport(consultationId) {
  for (let page = 1; page <= MAX_REPORT_PAGES; page += 1) {
    const data = await listPatientReports({
      page,
      pageSize: reportLookupPageSize(),
    })
    const items = Array.isArray(data?.items) ? data.items : []
    const found = items.find(
      (item) => Number(item.aiConsultationId) === Number(consultationId),
    )
    if (found) return found
    const total = Number(data?.total ?? 0)
    if (!items.length || page * reportLookupPageSize() >= total) break
  }
  return null
}

async function lookupReportStatus(consultationId) {
  const requestId = ++reportRequestId
  reportInfo.value = null
  reportGenerationFailed.value = false
  reportError.value = ''
  reportLoading.value = true

  try {
    const found = await findPatientReport(consultationId)
    if (requestId !== reportRequestId) return
    reportInfo.value = normalizeReport(found)
  } catch (error) {
    if (requestId !== reportRequestId) return
    reportError.value = patientConsultationErrorText(error, 'report')
  } finally {
    if (requestId === reportRequestId) reportLoading.value = false
  }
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
  reportRequestId += 1
  selected.value = null
  messages.value = []
  messagesLoading.value = false
  detailError.value = ''
  messagesError.value = ''
  sendError.value = ''
  actionError.value = ''
  clearReport()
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
  reportRequestId += 1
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
  clearReport()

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

    if (
      requestId === selectionRequestId &&
      selected.value?.status === 'completed'
    ) {
      lookupReportStatus(id)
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

async function handleSelectConsultation(consultation) {
  if (!consultation?.id || isBusy.value || messagesLoading.value) return
  await selectConsultation(consultation)
}

async function loadList() {
  const requestId = ++listRequestId
  listLoading.value = true
  listError.value = ''

  try {
    const data = await listAiConsultations({
      page: listPage.value,
      pageSize: LIST_PAGE_SIZE,
    })
    if (requestId !== listRequestId) return

    consultations.value = Array.isArray(data?.items) ? data.items : []
    listTotal.value = Number(data?.total ?? 0)
    if (Number.isFinite(Number(data?.page)) && Number(data.page) > 0) {
      listPage.value = Number(data.page)
    }
    listLoaded.value = true
  } catch (error) {
    if (requestId !== listRequestId) return
    consultations.value = []
    listTotal.value = 0
    listLoaded.value = true
    listError.value = patientConsultationErrorText(error, 'list')
  } finally {
    if (requestId === listRequestId) listLoading.value = false
  }
}

function handleListPageChange(nextPage) {
  if (isBusy.value) return
  listPage.value = nextPage
  loadList()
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
    listPage.value = 1
    await loadList()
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
  if (isBusy.value || messagesLoading.value || hasUploadingAttachments.value) return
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
    selectedStatus.value !== 'ongoing' ||
    hasUploadingAttachments.value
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
    updateListItem(selected.value)

    pendingClientId = ''
    pendingClientContent = ''
    pendingAttachmentKey = ''
    clearPendingAttachments()
    if (draft.value.trim() === content) draft.value = ''

    if (response.consultation?.status === 'completed') {
      applyReport(response.report, response.reportGenerationFailed)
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
    ElMessage.warning(`${endedText}，但报告生成失败，请重试生成报告`)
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
    updateListItem(selected.value)
    applyReport(response.report, response.reportGenerationFailed)
    announceCompletion(response, { early: !ready })
  } catch (error) {
    actionError.value = patientConsultationErrorText(error, 'complete')
  } finally {
    ending.value = false
  }
}

async function retryReportGeneration() {
  if (!canRetryReport.value || !selected.value) return
  const consultationId = selected.value.id
  confirming.value = true
  actionError.value = ''

  try {
    await ElMessageBox.confirm(
      '将再次调用后端的结束问诊接口，由后端按幂等逻辑重试报告生成。是否继续？',
      '重试生成报告',
      {
        confirmButtonText: '重试',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    confirming.value = false
    return
  }

  confirming.value = false
  if (selected.value?.id !== consultationId) return
  ending.value = true

  try {
    const response = await completeAiConsultation(consultationId, {
      allowIncomplete: allowIncompleteCompletion.value,
    })
    if (selected.value?.id !== consultationId) return
    selected.value = pickConsultation(response)
    updateListItem(selected.value)
    applyReport(response.report, response.reportGenerationFailed)
    if (response.reportGenerationFailed) {
      ElMessage.warning('报告生成仍然失败，请稍后再试')
    } else if (response.report) {
      ElMessage.success('报告已生成，等待医生审核')
    } else {
      ElMessage.warning('后端未返回报告')
    }
  } catch (error) {
    actionError.value = patientConsultationErrorText(error, 'report')
  } finally {
    ending.value = false
  }
}

async function requeryReportStatus() {
  if (!selected.value || selectedStatus.value !== 'completed' || reportLoading.value) return
  await lookupReportStatus(selected.value.id)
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
    updateListItem(selected.value)
    clearReport()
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

function resetPageData() {
  listRequestId += 1
  selectionRequestId += 1
  reportRequestId += 1
  consultations.value = []
  listPage.value = 1
  listTotal.value = 0
  listLoading.value = false
  listLoaded.value = false
  listError.value = ''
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
  clearReport()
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

onMounted(loadList)
onBeforeUnmount(resetPageData)
</script>

<template>
  <section class="consult-page mb-page">
    <PageHeader
      title="AI 智能问诊"
      description="患者端真实 AI 问诊：多轮对话、历史记录、报告生成状态"
    >
      <template #actions>
        <el-tag type="success" effect="plain" round>真实 API</el-tag>
      </template>
    </PageHeader>

    <div class="consult-layout">
      <section class="chat-panel mb-panel">
        <header class="chat-head">
          <div class="chat-head__main">
            <h2 class="chat-title">{{ selected?.title || '问诊对话' }}</h2>
            <p v-if="selected" class="chat-subtitle">
              {{ selected.consultationNo }} · 创建于 {{ formatDateTime(selected.createdAt) }}
            </p>
            <p v-else class="chat-subtitle">
              选择历史问诊，或直接输入症状新建问诊
            </p>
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
            <el-button
              v-if="isOngoing"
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
              v-if="isOngoing"
              class="end-consult-btn"
              size="small"
              type="primary"
              :disabled="!canEndConsultation"
              :loading="ending"
              @click="completeConsultation"
            >
              结束问诊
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
              <el-icon :size="26"><Cpu /></el-icon>
            </span>
            <h3 class="welcome__title">AI 多智能体辅助问诊</h3>
            <p class="welcome__desc">
              选择左侧历史问诊继续交流，或直接描述症状创建新的真实问诊。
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
              <el-icon :size="26"><Cpu /></el-icon>
            </span>
            <h3 class="welcome__title">开始描述您的症状</h3>
            <p class="welcome__desc">
              当前问诊已创建，发送消息后会由后端多智能体分析并返回回复。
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

          <div class="composer__row">
            <el-button
              class="composer__attach"
              circle
              plain
              aria-label="添加图片或文件"
              :disabled="attachmentDisabled"
              @click="openAttachmentPicker"
            >
              <el-icon><Paperclip /></el-icon>
            </el-button>
            <input
              ref="fileInputRef"
              class="composer__file-input"
              type="file"
              multiple
              :accept="ATTACHMENT_ACCEPT"
              :disabled="attachmentDisabled"
              @change="handleAttachmentInputChange"
            />
            <div class="composer__field">
              <textarea
                v-model="draft"
                class="composer__input"
                rows="2"
                :disabled="composerDisabled"
                placeholder="请描述症状，或添加图片/文件；当前模型不读取附件正文…"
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
              问诊已结束，不能继续发送消息。请查看右侧报告状态。
            </template>
            <template v-else>
              支持文字、图片（10 MB 内）和文件（20 MB 内，最多 5 个）；当前文本模型不读取图片像素或文件正文，请用文字补充关键信息。
            </template>
          </p>
        </footer>
      </section>

      <aside class="consult-side">
        <section class="mb-panel side-card history-card">
          <header class="side-card__head history-head">
            <h2>我的问诊</h2>
            <div class="history-head__actions">
              <el-button
                text
                size="small"
                :loading="listLoading"
                :disabled="isBusy"
                @click="loadList"
              >
                刷新
              </el-button>
              <el-button
                class="new-consultation-btn"
                size="small"
                type="primary"
                :loading="creating"
                :disabled="isBusy || messagesLoading"
                @click="createNewConsultation()"
              >
                新建问诊
              </el-button>
            </div>
          </header>

          <el-alert
            v-if="listError"
            class="list-error"
            type="error"
            :closable="false"
            show-icon
            :title="listError"
          >
            <el-button size="small" type="primary" plain @click="loadList">
              重试
            </el-button>
          </el-alert>

          <div v-loading="listLoading" class="consultation-list">
            <button
              v-for="item in consultations"
              :key="item.id"
              type="button"
              class="consultation-item"
              :class="{ 'consultation-item--active': selected?.id === item.id }"
              :disabled="isBusy || messagesLoading"
              @click="handleSelectConsultation(item)"
            >
              <span class="consultation-item__title">{{ item.title }}</span>
              <span class="consultation-item__meta">
                <el-tag
                  :type="consultationStatusType(item.status)"
                  size="small"
                  effect="plain"
                  round
                >
                  {{ consultationStatusLabel(item.status) }}
                </el-tag>
                <time>{{ formatDateTime(item.createdAt) }}</time>
              </span>
              <span class="consultation-item__no">{{ item.consultationNo }}</span>
              <span v-if="item.chiefComplaint" class="consultation-item__topic">
                {{ item.chiefComplaint }}
              </span>
            </button>

            <el-empty
              v-if="!listLoading && listLoaded && !listError && !consultations.length"
              :image-size="56"
              description="暂无问诊记录"
            />
          </div>

          <div v-if="listLoaded && listTotal > LIST_PAGE_SIZE" class="history-pagination">
            <el-pagination
              v-model:current-page="listPage"
              :page-size="LIST_PAGE_SIZE"
              :total="listTotal"
              layout="prev, pager, next"
              size="small"
              :disabled="listLoading || isBusy"
              @current-change="handleListPageChange"
            />
          </div>
        </section>

        <section class="mb-panel side-card">
          <header class="side-card__head">
            <h2>当前问诊</h2>
            <el-tag
              v-if="selected"
              :type="consultationStatusType(selectedStatus)"
              size="small"
              effect="plain"
              round
            >
              {{ consultationStatusLabel(selectedStatus) }}
            </el-tag>
          </header>

          <template v-if="selected">
            <div class="side-rows">
              <div class="side-row">
                <span>问诊编号</span>
                <strong>{{ selected.consultationNo }}</strong>
              </div>
              <div class="side-row">
                <span>问诊标题</span>
                <strong>{{ selected.title }}</strong>
              </div>
              <div class="side-row side-row--column">
                <span>当前主诉</span>
                <strong class="side-row__text">{{ activeTopic || '尚未填写' }}</strong>
              </div>
              <div class="side-row">
                <span>风险等级</span>
                <el-tag
                  :type="riskLevelType(selected.riskLevel)"
                  size="small"
                  effect="plain"
                  round
                >
                  {{ riskLevelLabel(selected.riskLevel) }}
                </el-tag>
              </div>
              <div class="side-row">
                <span>消息数量</span>
                <strong>{{ visibleMessages.length }}</strong>
              </div>
              <div v-if="selected.endedAt" class="side-row">
                <span>结束时间</span>
                <strong>{{ formatDateTime(selected.endedAt) }}</strong>
              </div>
            </div>

            <div class="health-block">
              <h3>AI 主智能体</h3>
              <div v-if="aiAgentNames.length" class="tag-row">
                <el-tag
                  v-for="name in aiAgentNames"
                  :key="name"
                  size="small"
                  effect="plain"
                  round
                >
                  {{ name }}
                </el-tag>
              </div>
              <p v-else class="side-note">发送消息后将显示后端返回的 AI 主智能体信息。</p>
            </div>
          </template>
          <p v-else class="side-note">请选择历史问诊或新建问诊。</p>

          <div
            v-if="selected && (isOngoing || (isCompleted && informationGaps.length))"
            class="gap-panel"
          >
            <h3>{{ isCompleted ? '结束时信息缺口' : '结束前待补充' }}</h3>
            <ul v-if="informationGaps.length" class="gap-list">
              <li v-for="item in informationGaps" :key="item">{{ item }}</li>
            </ul>
            <p v-else-if="completionReady" class="side-note">
              后端认为必要信息已完整，可以结束本次问诊。
            </p>
            <p v-else class="side-note">
              AI 尚未确认全部必要信息。可以继续补充；提前结束会生成报告并保留信息缺口。
            </p>
          </div>

          <div class="report-panel">
            <div class="report-panel__head">
              <h3>报告状态</h3>
              <el-tag
                v-if="reportState"
                class="report-status"
                :type="reportState.type"
                size="small"
                effect="plain"
                round
              >
                {{ reportState.label }}
              </el-tag>
            </div>
            <p v-if="reportState?.detail" class="report-panel__detail">
              {{ reportState.detail }}
            </p>
            <p v-else class="report-panel__detail">选择问诊后展示后端报告状态。</p>

            <div v-if="reportInfo" class="side-rows report-rows">
              <div v-if="reportInfo.reportNo" class="side-row">
                <span>报告编号</span>
                <strong>{{ reportInfo.reportNo }}</strong>
              </div>
              <div v-if="reportInfo.publishedAt" class="side-row">
                <span>发布时间</span>
                <strong>{{ formatDateTime(reportInfo.publishedAt) }}</strong>
              </div>
            </div>

            <el-alert
              v-if="reportError"
              class="report-error"
              type="error"
              :closable="false"
              show-icon
              :title="reportError"
            />

            <el-button
              v-if="canRetryReport"
              class="report-retry-btn"
              size="small"
              type="primary"
              plain
              :loading="ending"
              @click="retryReportGeneration"
            >
              重试生成报告
            </el-button>
            <el-button
              v-if="canRequeryReport"
              class="report-query-btn"
              size="small"
              type="primary"
              plain
              :loading="reportLoading"
              @click="requeryReportStatus"
            >
              重新查询报告状态
            </el-button>

            <p class="report-boundary">
              本轮仅展示报告生成和审核状态，不展示完整报告正文，也不处理支付。
            </p>
          </div>

          <el-alert
            v-if="actionError"
            class="action-error"
            type="error"
            :closable="false"
            show-icon
            :title="actionError"
          />
        </section>

        <section class="mb-panel side-card">
          <header class="side-card__head">
            <h2>患者信息</h2>
          </header>
          <div class="patient-head">
            <span class="patient-avatar">{{ patientName.slice(0, 1) }}</span>
            <div>
              <p class="patient-name">{{ patientName }}</p>
              <p class="patient-meta">后端 Token 患者身份</p>
            </div>
          </div>
          <div class="side-rows">
            <div class="side-row">
              <span>患者 ID</span>
              <strong>{{ patientId ?? '—' }}</strong>
            </div>
            <div class="side-row">
              <span>登录账号</span>
              <strong>{{ patientAccount }}</strong>
            </div>
          </div>
        </section>

        <section class="mb-panel side-card">
          <header class="side-card__head">
            <h2>问诊注意事项</h2>
          </header>
          <ul class="notice-list">
            <li>患者身份由真实登录 Token 确定，本页不提交 patientId。</li>
            <li>AI 建议仅作辅助参考，不能替代医生诊断。</li>
            <li>出现胸痛、呼吸困难、意识异常等紧急情况，请立即就医或拨打 120。</li>
            <li>完整报告正文和完整历史消息不会写入 localStorage。</li>
          </ul>
        </section>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.consult-page {
  padding-bottom: 0;
}

.consult-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 310px;
  gap: 16px;
  height: calc(100vh - 196px);
  min-height: 620px;
}

.chat-panel {
  display: flex;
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

.composer__file-input {
  display: none;
}

.composer__attach {
  flex: none;
  width: 36px;
  height: 36px;
  padding: 0;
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
  padding: 2px 44px 2px 0;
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

.consult-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-height: 0;
  overflow-y: auto;
}

.side-card {
  padding: 16px 18px;
}

.side-card__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.side-card__head h2 {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.history-head {
  align-items: flex-start;
}

.history-head__actions {
  display: flex;
  flex: none;
  gap: 2px;
  align-items: center;
}

.consultation-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-height: 48px;
}

.consultation-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-start;
  width: 100%;
  padding: 9px 10px;
  text-align: left;
  cursor: pointer;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.consultation-item:hover:not(:disabled) {
  border-color: var(--mb-accent);
}

.consultation-item:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.consultation-item--active {
  background-color: var(--mb-accent-soft);
  border-color: var(--mb-accent);
}

.consultation-item__title {
  width: 100%;
  overflow: hidden;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.consultation-item__meta {
  display: flex;
  gap: 6px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.consultation-item__meta time {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.consultation-item__no,
.consultation-item__topic {
  width: 100%;
  overflow: hidden;
  font-size: 10px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.consultation-item__topic {
  color: var(--mb-text-secondary);
}

.history-pagination {
  display: flex;
  justify-content: center;
  margin-top: 10px;
}

.list-error,
.report-error,
.action-error {
  margin-bottom: 10px;
}

.patient-head {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-bottom: 10px;
}

.patient-avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  font-size: 16px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 12px;
}

.patient-name {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.patient-meta {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.side-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.side-row {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.side-row--column {
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

.side-row strong {
  max-width: 100%;
  font-weight: 500;
  color: var(--mb-text);
  text-align: right;
  overflow-wrap: anywhere;
}

.side-row__text {
  line-height: 1.6;
  text-align: left;
}

.health-block {
  margin-top: 12px;
}

.health-block h3 {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 500;
  color: var(--mb-text-secondary);
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.side-note {
  margin: 4px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.gap-panel {
  padding-top: 12px;
  margin-top: 14px;
  border-top: 1px solid var(--mb-border);
}

.gap-panel h3 {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-text-secondary);
}

.gap-list {
  padding-left: 16px;
  margin: 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
  list-style: disc;
}

.report-panel {
  padding-top: 12px;
  margin-top: 14px;
  border-top: 1px solid var(--mb-border);
}

.report-panel__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.report-panel__head h3 {
  margin: 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-text-secondary);
}

.report-panel__detail {
  margin: 7px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--mb-text-muted);
}

.report-rows {
  margin-top: 8px;
}

.report-retry-btn,
.report-query-btn {
  width: 100%;
  margin-top: 10px;
}

.report-boundary {
  margin: 10px 0 0;
  font-size: 10px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.notice-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding-left: 16px;
  font-size: 11px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
  list-style: disc;
}

@media (max-width: 1200px) {
  .consult-layout {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
    min-height: 0;
  }

  .chat-panel {
    min-height: 640px;
  }

  .consult-side {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    overflow: visible;
  }
}

@media (max-width: 720px) {
  .consult-side {
    grid-template-columns: minmax(0, 1fr);
  }

  .msg__main {
    max-width: 84%;
  }
}
</style>
