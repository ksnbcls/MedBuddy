<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Document, Picture } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  approveDoctorReport,
  downloadDoctorReportAttachment,
  getDoctorReportDetail,
  returnDoctorReport,
} from '@/api/doctorReports'
import {
  VISIBLE_MESSAGE_SENDERS,
  consultationStatusLabel,
  doctorReportErrorText,
  formatDateTime,
  isDialogCancel,
  messageContentTypeLabel,
  messageSenderLabel,
  reportStatusLabel,
  reportStatusType,
  reportTypeLabel,
  riskLevelLabel,
  riskLevelType,
  taskOutcomeLabel,
  taskStatusLabel,
  taskStatusType,
} from '@/utils/doctorReportPresentation'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  reportId: { type: [Number, String], default: null },
})

const emit = defineEmits(['update:modelValue', 'reviewed'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const report = ref(null)
const loading = ref(false)
const loadError = ref('')
const actionError = ref('')
const reviewComment = ref('')
const submitting = ref(false)
const pendingAction = ref('')
const attachmentPreviews = ref({})
const failedAttachmentPreviews = ref({})
const attachmentPreviewRequests = new Set()
const messagePreviewUrls = new Map()
let detailRequestId = 0

const canReview = computed(() =>
  ['pending_review', 'reviewing'].includes(report.value?.reviewStatus),
)

// 以后端返回顺序为准；仅做公开消息类型防护，不排序、不补造消息。
const visibleMessages = computed(() => {
  const messages = Array.isArray(report.value?.messages) ? report.value.messages : []
  return messages.filter((message) => VISIBLE_MESSAGE_SENDERS.has(message?.senderType))
})

function revokePreviewUrl(url) {
  if (url && typeof URL.revokeObjectURL === 'function') {
    URL.revokeObjectURL(url)
  }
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

function clearDetail() {
  detailRequestId += 1
  report.value = null
  loading.value = false
  loadError.value = ''
  actionError.value = ''
  reviewComment.value = ''
  submitting.value = false
  pendingAction.value = ''
  revokeMessagePreviews()
}

function formatFileSize(sizeBytes) {
  const size = Number(sizeBytes)
  if (!Number.isFinite(size) || size <= 0) return '0 KB'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

function handleDrawerClose() {
  clearDetail()
  emit('update:modelValue', false)
}

async function loadDetail() {
  if (props.reportId === null || props.reportId === undefined || props.reportId === '') {
    clearDetail()
    return
  }
  const requestId = ++detailRequestId
  loading.value = true
  loadError.value = ''
  actionError.value = ''

  try {
    const data = await getDoctorReportDetail(props.reportId)
    if (requestId !== detailRequestId) return
    revokeMessagePreviews()
    report.value = data
    ensureMessagePreviews(data.messages)
  } catch (error) {
    if (requestId !== detailRequestId) return
    report.value = null
    loadError.value = doctorReportErrorText(error, 'detail')
  } finally {
    if (requestId === detailRequestId) loading.value = false
  }
}

watch(
  () => [props.modelValue, props.reportId],
  ([isVisible, reportId]) => {
    if (!isVisible) {
      clearDetail()
      return
    }
    if (reportId !== null && reportId !== undefined && reportId !== '') {
      loadDetail()
    }
  },
  { immediate: true },
)

onBeforeUnmount(clearDetail)

function messageAttachmentPreview(attachment) {
  return attachmentPreviews.value[String(attachment?.id)] || ''
}

function messageAttachmentPreviewFailed(attachment) {
  return Boolean(failedAttachmentPreviews.value[String(attachment?.id)])
}

async function loadMessageAttachmentPreview(attachment) {
  if (
    !attachment?.id ||
    attachment.kind !== 'image' ||
    attachmentPreviews.value[String(attachment.id)] ||
    attachmentPreviewRequests.has(String(attachment.id)) ||
    typeof URL.createObjectURL !== 'function' ||
    !report.value?.id
  ) {
    return
  }
  const key = String(attachment.id)
  attachmentPreviewRequests.add(key)
  try {
    const blob = await downloadDoctorReportAttachment(
      report.value.id,
      attachment.id,
      { silent: true },
    )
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
  if (!attachment?.id || !report.value?.id) return
  try {
    const blob = await downloadDoctorReportAttachment(
      report.value.id,
      attachment.id,
    )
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

async function handleApprove() {
  if (submitting.value || !report.value || !canReview.value) return
  const reportId = report.value.id
  submitting.value = true
  pendingAction.value = 'approve'
  actionError.value = ''

  try {
    await ElMessageBox.confirm(
      '审核通过后报告将自动发布，且不能再次审核。是否确认通过？',
      '确认审核通过',
      {
        confirmButtonText: '确认通过',
        cancelButtonText: '取消',
        type: 'success',
      },
    )
  } catch {
    submitting.value = false
    pendingAction.value = ''
    return
  }

  if (!props.modelValue) {
    submitting.value = false
    pendingAction.value = ''
    return
  }

  try {
    const updated = await approveDoctorReport(reportId, {
      comment: reviewComment.value,
    })
    if (props.modelValue) report.value = updated
    ElMessage.success('审核通过，报告已自动发布')
    emit('reviewed', updated)
    reviewComment.value = ''
  } catch (error) {
    actionError.value = doctorReportErrorText(error, 'approve')
  } finally {
    submitting.value = false
    pendingAction.value = ''
  }
}

async function handleReturn() {
  if (submitting.value || !report.value || !canReview.value) return
  const reportId = report.value.id
  submitting.value = true
  pendingAction.value = 'return'
  actionError.value = ''

  try {
    const result = await ElMessageBox.prompt(
      '退回后患者需要补充或重新提交，请填写明确的退回原因。',
      '退回修改',
      {
        confirmButtonText: '确认退回',
        cancelButtonText: '取消',
        inputType: 'textarea',
        inputPlaceholder: '请填写退回原因',
        inputValidator: (value) => {
          const text = typeof value === 'string' ? value.trim() : ''
          if (!text) return '退回原因不能为空'
          if (text.length > 2000) return '退回原因不能超过 2000 字'
          return true
        },
      },
    )

    if (!props.modelValue) return

    const reason = typeof result?.value === 'string' ? result.value.trim() : ''
    if (!reason) {
      actionError.value = '退回原因不能为空'
      return
    }

    const updated = await returnDoctorReport(reportId, { reason })
    if (props.modelValue) report.value = updated
    ElMessage.success('报告已退回修改')
    emit('reviewed', updated)
    reviewComment.value = ''
  } catch (error) {
    if (!isDialogCancel(error)) {
      actionError.value = doctorReportErrorText(error, 'return')
    }
  } finally {
    submitting.value = false
    pendingAction.value = ''
  }
}

</script>

<template>
  <el-drawer
    v-model="visible"
    class="report-review-drawer"
    size="800px"
    :append-to-body="false"
    @close="handleDrawerClose"
  >
    <template #header>
      <div v-if="report" class="drawer-head">
        <div class="drawer-head__main">
          <h2>{{ report.title }}</h2>
          <span>
            {{ report.reportNo }} · {{ reportTypeLabel(report.reportType) }} ·
            问诊 #{{ report.aiConsultationId }}
          </span>
        </div>
        <el-tag :type="reportStatusType(report.reviewStatus)" effect="plain" round>
          {{ reportStatusLabel(report.reviewStatus) }}
        </el-tag>
      </div>
      <div v-else class="drawer-head__main">
        <h2>报告详情</h2>
      </div>
    </template>

    <div v-loading="loading" class="drawer-body">
      <el-alert
        v-if="loadError"
        type="error"
        :closable="false"
        show-icon
        :title="loadError"
      >
        <el-button size="small" type="primary" plain @click="loadDetail">
          重新加载
        </el-button>
      </el-alert>

      <template v-if="report">
        <el-alert
          v-if="report.reviewStatus === 'approved' && report.publishedAt"
          type="success"
          :closable="false"
          show-icon
          title="审核通过，报告已自动发布"
          :description="`自动发布时间：${formatDateTime(report.publishedAt)}`"
        />

        <section>
          <h3>报告基本信息</h3>
          <div class="info-grid">
            <div class="info-item">
              <span>报告编号</span>
              <strong>{{ report.reportNo }}</strong>
            </div>
            <div class="info-item">
              <span>报告类型</span>
              <strong>{{ reportTypeLabel(report.reportType) }}</strong>
            </div>
            <div class="info-item">
              <span>审核状态</span>
              <el-tag
                :type="reportStatusType(report.reviewStatus)"
                size="small"
                effect="plain"
                round
              >
                {{ reportStatusLabel(report.reviewStatus) }}
              </el-tag>
            </div>
            <div class="info-item">
              <span>创建时间</span>
              <strong>{{ formatDateTime(report.createdAt) }}</strong>
            </div>
            <div class="info-item">
              <span>更新时间</span>
              <strong>{{ formatDateTime(report.updatedAt) }}</strong>
            </div>
            <div class="info-item">
              <span>审核医生 ID</span>
              <strong>{{ report.reviewerDoctorId ?? '—' }}</strong>
            </div>
            <div class="info-item">
              <span>审核完成时间</span>
              <strong>{{ formatDateTime(report.reviewTask?.completedAt) }}</strong>
            </div>
            <div class="info-item">
              <span>自动发布时间</span>
              <strong>{{ formatDateTime(report.publishedAt) }}</strong>
            </div>
          </div>
        </section>

        <section v-if="report.reviewTask">
          <h3>当前审核任务</h3>
          <div class="info-grid">
            <div class="info-item">
              <span>任务编号</span>
              <strong>#{{ report.reviewTask.id }}</strong>
            </div>
            <div class="info-item">
              <span>任务医生 ID</span>
              <strong>{{ report.reviewTask.doctorId }}</strong>
            </div>
            <div class="info-item">
              <span>任务状态</span>
              <el-tag
                :type="taskStatusType(report.reviewTask.status)"
                size="small"
                effect="plain"
                round
              >
                {{ taskStatusLabel(report.reviewTask.status) }}
              </el-tag>
            </div>
            <div class="info-item">
              <span>审核结果</span>
              <strong>{{ taskOutcomeLabel(report.reviewTask.outcome) }}</strong>
            </div>
            <div class="info-item">
              <span>任务创建时间</span>
              <strong>{{ formatDateTime(report.reviewTask.createdAt) }}</strong>
            </div>
            <div class="info-item">
              <span>任务接受时间</span>
              <strong>{{ formatDateTime(report.reviewTask.acceptedAt) }}</strong>
            </div>
            <div class="info-item">
              <span>任务完成时间</span>
              <strong>{{ formatDateTime(report.reviewTask.completedAt) }}</strong>
            </div>
            <div class="info-item">
              <span>任务关闭时间</span>
              <strong>{{ formatDateTime(report.reviewTask.closedAt) }}</strong>
            </div>
            <div v-if="report.reviewTask.reason" class="info-item info-item--wide">
              <span>任务原因</span>
              <strong>{{ report.reviewTask.reason }}</strong>
            </div>
          </div>
        </section>

        <section>
          <h3>患者基础资料</h3>
          <div class="info-grid">
            <div class="info-item">
              <span>患者姓名</span>
              <strong>{{ report.patient?.realName || report.patientName }}</strong>
            </div>
            <div class="info-item">
              <span>患者编号</span>
              <strong>{{ report.patient?.patientNo || report.patientId }}</strong>
            </div>
            <div class="info-item">
              <span>性别</span>
              <strong>{{ report.patient?.gender || '—' }}</strong>
            </div>
            <div class="info-item">
              <span>出生日期</span>
              <strong>{{ report.patient?.birthDate || '—' }}</strong>
            </div>
          </div>
        </section>

        <section>
          <h3>问诊信息</h3>
          <div class="info-grid">
            <div class="info-item">
              <span>问诊编号</span>
              <strong>{{ report.consultation?.consultationNo || '—' }}</strong>
            </div>
            <div class="info-item">
              <span>问诊标题</span>
              <strong>{{ report.consultation?.title || '—' }}</strong>
            </div>
            <div class="info-item">
              <span>问诊状态</span>
              <strong>{{ consultationStatusLabel(report.consultation?.status) }}</strong>
            </div>
            <div class="info-item">
              <span>风险等级</span>
              <el-tag
                :type="riskLevelType(report.consultation?.riskLevel)"
                size="small"
                effect="plain"
                round
              >
                {{ riskLevelLabel(report.consultation?.riskLevel) }}
              </el-tag>
            </div>
            <div class="info-item">
              <span>问诊开始时间</span>
              <strong>{{ formatDateTime(report.consultation?.startedAt) }}</strong>
            </div>
            <div class="info-item">
              <span>问诊结束时间</span>
              <strong>{{ formatDateTime(report.consultation?.endedAt) }}</strong>
            </div>
            <div class="info-item info-item--wide">
              <span>问诊主诉</span>
              <strong>{{ report.consultation?.chiefComplaint || '未提供' }}</strong>
            </div>
          </div>
        </section>

        <section v-if="report.reviewerComment">
          <h3>{{ report.reviewStatus === 'returned' ? '退回原因' : '审核意见' }}</h3>
          <p class="review-text">{{ report.reviewerComment }}</p>
        </section>

        <section v-if="report.content">
          <h3>AI 报告正文</h3>
          <div class="content-block">
            <h4>总结</h4>
            <p>{{ report.content.summary }}</p>
          </div>
          <div
            v-for="section in report.content.sections"
            :key="section.key"
            class="content-block"
          >
            <h4>{{ section.title }}</h4>
            <ul>
              <li v-for="item in section.items" :key="item">{{ item }}</li>
            </ul>
          </div>
          <div v-if="report.content.advice?.length" class="content-block">
            <h4>建议</h4>
            <ul>
              <li v-for="item in report.content.advice" :key="item">{{ item }}</li>
            </ul>
          </div>
          <div class="content-block">
            <h4>结论</h4>
            <p>{{ report.content.conclusion }}</p>
          </div>
          <div v-if="report.content.followUp?.length" class="content-block">
            <h4>随访计划</h4>
            <ul>
              <li v-for="item in report.content.followUp" :key="item">{{ item }}</li>
            </ul>
          </div>
          <div v-if="report.content.informationGaps?.length" class="content-block">
            <h4>信息缺口</h4>
            <ul>
              <li v-for="item in report.content.informationGaps" :key="item">
                {{ item }}
              </li>
            </ul>
          </div>
          <div class="info-grid content-meta">
            <div class="info-item">
              <span>报告风险等级</span>
              <strong>{{ riskLevelLabel(report.content.riskLevel) }}</strong>
            </div>
            <div class="info-item">
              <span>建议就诊科室</span>
              <strong>{{ report.content.recommendedDepartment || '—' }}</strong>
            </div>
          </div>
          <p class="disclaimer">{{ report.content.disclaimer }}</p>
        </section>

        <section>
          <h3>问诊消息（{{ visibleMessages.length }} 条）</h3>
          <div v-if="visibleMessages.length" class="message-list">
            <article
              v-for="message in visibleMessages"
              :key="message.id"
              class="message-item"
              :class="`message-item--${message.senderType}`"
            >
              <header>
                <strong>{{ messageSenderLabel(message.senderType) }}</strong>
                <span v-if="message.agentName" class="message-agent">
                  {{ message.agentName }}
                </span>
                <el-tag
                  v-if="message.contentType !== 'text'"
                  size="small"
                  type="info"
                  effect="plain"
                >
                  {{ messageContentTypeLabel(message.contentType) }}
                </el-tag>
                <time>
                  {{ formatDateTime(message.createdAt) }} · 序号 {{ message.sequenceNo }}
                </time>
              </header>
              <p v-if="message.content">{{ message.content }}</p>
              <p v-else-if="!message.attachments?.length">（无文本内容）</p>
              <div v-if="message.attachments?.length" class="message-attachments">
                <template
                  v-for="attachment in message.attachments"
                  :key="attachment.id"
                >
                  <div
                    v-if="attachment.kind === 'image'"
                    class="message-attachment message-attachment--image"
                  >
                    <el-image
                      v-if="messageAttachmentPreview(attachment)"
                      class="message-attachment-image"
                      :src="messageAttachmentPreview(attachment)"
                      :preview-src-list="[messageAttachmentPreview(attachment)]"
                      fit="cover"
                      preview-teleported
                      :alt="attachment.fileName"
                    />
                    <div v-else class="message-attachment-placeholder">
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
                    class="message-attachment message-attachment--file"
                    @click="downloadMessageAttachment(attachment)"
                  >
                    <el-icon><Document /></el-icon>
                    <span>{{ attachment.fileName }}</span>
                    <small>{{ formatFileSize(attachment.sizeBytes) }}</small>
                  </button>
                </template>
              </div>
            </article>
          </div>
          <p v-else class="message-empty">后端未返回可展示的问诊消息。</p>
        </section>

        <section v-if="canReview" class="review-action">
          <h3>审核操作</h3>
          <el-input
            v-model="reviewComment"
            type="textarea"
            :rows="3"
            maxlength="2000"
            show-word-limit
            placeholder="审核意见（通过时可选；退回原因请在退回确认框中填写）"
          />
          <el-alert
            v-if="actionError"
            class="action-error"
            type="error"
            :closable="false"
            show-icon
            :title="actionError"
          />
          <div class="drawer-actions">
            <el-button
              type="danger"
              plain
              :disabled="submitting"
              :loading="pendingAction === 'return'"
              @click="handleReturn"
            >
              退回修改
            </el-button>
            <el-button
              type="success"
              :disabled="submitting"
              :loading="pendingAction === 'approve'"
              @click="handleApprove"
            >
              审核通过
            </el-button>
          </div>
        </section>

        <div v-else class="drawer-actions drawer-actions--readonly">
          <span class="readonly-note">
            {{
              report.reviewStatus === 'approved'
                ? '审核已完成，报告已自动发布，不可重复审核。'
                : '报告已退回，不可重复审核。'
            }}
          </span>
        </div>
      </template>
    </div>
  </el-drawer>
</template>

<style scoped>
.drawer-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.drawer-head__main {
  min-width: 0;
}

.drawer-head__main h2 {
  margin: 0;
  overflow: hidden;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.drawer-head__main span {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-height: 120px;
}

h3 {
  margin: 0 0 10px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 24px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-start;
}

.info-item--wide {
  grid-column: 1 / -1;
}

.info-item span {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.info-item strong {
  font-size: 13px;
  font-weight: 500;
  line-height: 1.6;
  color: var(--mb-text);
  white-space: pre-wrap;
}

.review-text {
  padding: 10px 12px;
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  white-space: pre-wrap;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.content-block {
  padding: 10px 12px;
  margin-top: 8px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.content-block h4 {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-accent);
}

.content-block p,
.content-block ul {
  margin: 0;
  padding-left: 16px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.content-block p {
  padding-left: 0;
  white-space: pre-wrap;
}

.content-meta {
  margin-top: 14px;
}

.disclaimer {
  margin: 12px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--mb-text-muted);
}

.message-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.message-item {
  padding: 10px 12px;
  background-color: var(--mb-surface-muted);
  border-left: 3px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.message-item--patient {
  border-left-color: var(--mb-accent);
}

.message-item--main_agent {
  border-left-color: #8b7bd8;
}

.message-item--specialist_agent {
  border-left-color: #c58a2b;
}

.message-item header {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.message-item header strong {
  font-size: 12px;
  color: var(--mb-text);
}

.message-agent {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.message-item time {
  margin-left: auto;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.message-item p {
  margin: 7px 0 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  white-space: pre-wrap;
}

.message-attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.message-attachment {
  display: flex;
  align-items: center;
  max-width: 280px;
  padding: 7px 9px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 8px;
}

.message-attachment--image {
  padding: 0;
  overflow: hidden;
}

.message-attachment-image {
  display: block;
  width: 112px;
  height: 88px;
  cursor: zoom-in;
}

.message-attachment-placeholder {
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

.message-attachment--file {
  gap: 7px;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.message-attachment--file:hover {
  border-color: var(--mb-accent);
}

.message-attachment--file span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.message-attachment--file small {
  flex: none;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.message-empty {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.review-action {
  padding-top: 4px;
}

.action-error {
  margin-top: 10px;
}

.drawer-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
  padding-top: 14px;
  margin-top: 14px;
  border-top: 1px solid var(--mb-border);
}

.drawer-actions--readonly {
  margin-top: 0;
}

.readonly-note {
  font-size: 12px;
  color: var(--mb-text-muted);
}

@media (max-width: 640px) {
  .info-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
