<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  getPublicAttachmentUploadSession,
  uploadPublicAttachmentSessionFile,
} from '@/api/attachmentUploadSessions'
import {
  ATTACHMENT_ACCEPT,
  MAX_ATTACHMENTS_PER_MESSAGE,
  attachmentValidationMessage,
  formatFileSize,
} from '@/utils/aiAttachmentRules'
import { formatDateTimeMinute } from '@/utils/patientConsultationPresentation'

const route = useRoute()
const token = computed(() => String(route.query.token ?? '').trim())

const session = ref(null)
const loading = ref(true)
const uploading = ref(false)
const errorText = ref('')
const uploadError = ref('')
const uploadedCount = ref(0)
const cameraInput = ref(null)
const fileInput = ref(null)

const attachments = computed(() => session.value?.attachments ?? [])
const remaining = computed(() => Number(session.value?.remaining ?? 0))
const disabled = computed(
  () => loading.value || uploading.value || !session.value || remaining.value <= 0,
)

function sessionErrorMessage(error) {
  const status = error?.apiStatus ?? error?.status ?? null
  if (status === 404) return '二维码无效，请在终端重新生成后扫码'
  if (status === 410) return '二维码已过期或在终端被关闭，请重新生成二维码'
  if (status === 503) return '上传服务暂时不可用，请稍后重试'
  return '网络连接失败，请检查网络后重试'
}

function uploadErrorMessage(error) {
  const status = error?.apiStatus ?? error?.status ?? null
  if (status === 404) return '二维码无效，请在终端重新生成'
  if (status === 410) return '二维码已过期或在终端被关闭'
  if (status === 409) return '本次最多上传 5 个附件'
  if (status === 413) return '文件超过大小限制'
  if (status === 415) return '不支持该文件类型'
  if (status === 422) return '文件名或文件内容不符合要求'
  if (status === 503) return '上传服务暂时不可用，请稍后重试'
  return '上传失败，请检查网络后重试'
}

async function loadSession() {
  loading.value = true
  errorText.value = ''
  session.value = null
  if (!token.value) {
    loading.value = false
    errorText.value = '二维码缺少上传凭证，请重新扫码'
    return
  }
  try {
    session.value = await getPublicAttachmentUploadSession(token.value)
  } catch (error) {
    errorText.value = sessionErrorMessage(error)
  } finally {
    loading.value = false
  }
}

function chooseCamera() {
  if (disabled.value) return
  cameraInput.value?.click()
}

function chooseFiles() {
  if (disabled.value) return
  fileInput.value?.click()
}

async function handleFiles(event, kind) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  if (!files.length || !session.value || uploading.value) return

  const available = Math.max(0, remaining.value)
  const valid = []
  const errors = []
  for (const file of files) {
    const message = attachmentValidationMessage(file)
    if (kind === 'camera' && !String(file.type || '').startsWith('image/')) {
      errors.push(`${file.name}：拍照上传仅支持图片`)
      continue
    }
    if (message) {
      errors.push(`${file.name}：${message}`)
      continue
    }
    valid.push(file)
  }
  if (valid.length > available) {
    errors.push(`二维码会话剩余可上传 ${available} 个附件`)
  }
  uploadError.value = errors.join('；')
  const targetFiles = valid.slice(0, available)
  if (!targetFiles.length) return

  uploading.value = true
  const validationErrors = errors.join('；')
  let completed = 0
  try {
    for (const file of targetFiles) {
      try {
        const uploaded = await uploadPublicAttachmentSessionFile(token.value, file)
        session.value.attachments = [...session.value.attachments, uploaded]
        session.value.remaining = Math.max(0, Number(session.value.remaining) - 1)
        completed += 1
      } catch (error) {
        const message = uploadErrorMessage(error)
        uploadError.value = [validationErrors, message].filter(Boolean).join('；')
        if ([404, 410].includes(error?.apiStatus ?? error?.status)) {
          session.value = null
          errorText.value = message
        }
        break
      }
    }
  } finally {
    uploading.value = false
  }
  uploadedCount.value += completed
  if (completed) {
    ElMessage.success(`已上传 ${completed} 个附件，请返回终端继续问诊`)
  }
}

onMounted(loadSession)
</script>

<template>
  <main class="mobile-upload-page">
    <section class="mobile-upload-card">
      <header class="mobile-upload-head">
        <span class="mobile-upload-logo">+</span>
        <div>
          <h1>MedBuddy</h1>
          <p>上传检查单或图片</p>
        </div>
      </header>

      <div v-if="loading" class="mobile-upload-state">
        <span class="mobile-upload-state__spinner"></span>
        正在读取上传会话…
      </div>

      <div v-else-if="errorText" class="mobile-upload-state mobile-upload-state--error">
        <strong>无法上传</strong>
        <p>{{ errorText }}</p>
        <el-button type="primary" plain @click="loadSession">重新检查</el-button>
      </div>

      <template v-else-if="session">
        <div class="mobile-upload-meta">
          <span>请上传与本次问诊相关的检查单、图片或文件</span>
          <strong>二维码有效至 {{ formatDateTimeMinute(session.expiresAt) }}</strong>
        </div>

        <div class="mobile-upload-actions">
          <button type="button" class="mobile-upload-action" :disabled="disabled" @click="chooseCamera">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path
                d="M4 7h3l1.5-2h7L17 7h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Zm8 3a5 5 0 1 0 0 10 5 5 0 0 0 0-10Zm0 2a3 3 0 1 1 0 6 3 3 0 0 1 0-6Z"
              />
            </svg>
            <span>拍照上传</span>
            <small>打开手机相机</small>
          </button>
          <button type="button" class="mobile-upload-action" :disabled="disabled" @click="chooseFiles">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path
                d="M12 3a1 1 0 0 1 1 1v9.2l2.6-2.6 1.4 1.4-4.3 4.3a1 1 0 0 1-1.4 0L7 11.9l1.4-1.4L11 13.2V4a1 1 0 0 1 1-1Zm-7 15v1a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-1h2v1a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4v-1h2Z"
              />
            </svg>
            <span>选择文件</span>
            <small>相册或手机文件</small>
          </button>
        </div>

        <input
          ref="cameraInput"
          class="mobile-upload-file"
          type="file"
          accept="image/*"
          capture="environment"
          :disabled="disabled"
          @change="handleFiles($event, 'camera')"
        />
        <input
          ref="fileInput"
          class="mobile-upload-file"
          type="file"
          multiple
          :accept="ATTACHMENT_ACCEPT"
          :disabled="disabled"
          @change="handleFiles($event, 'file')"
        />

        <p class="mobile-upload-limit">
          还可上传 {{ remaining }} / {{ MAX_ATTACHMENTS_PER_MESSAGE }} 个附件；图片不超过 10 MB，文件不超过 20 MB。
        </p>
        <p v-if="uploadError" class="mobile-upload-error">{{ uploadError }}</p>

        <div class="mobile-upload-list">
          <header>
            <strong>已上传</strong>
            <span>{{ attachments.length }} 个</span>
          </header>
          <ul v-if="attachments.length">
            <li v-for="item in attachments" :key="item.uploadId">
              <span class="mobile-upload-file-icon">{{ item.kind === 'image' ? '图' : '件' }}</span>
              <span class="mobile-upload-file-name">{{ item.fileName }}</span>
              <span class="mobile-upload-file-size">{{ formatFileSize(item.sizeBytes) }}</span>
            </li>
          </ul>
          <p v-else class="mobile-upload-empty">{{ uploading ? '上传中…' : '还没有附件' }}</p>
        </div>

        <p v-if="uploadedCount" class="mobile-upload-success">
          已成功上传 {{ uploadedCount }} 个附件，请返回终端继续问诊。
        </p>
      </template>
    </section>
  </main>
</template>

<style scoped>
.mobile-upload-page {
  display: flex;
  min-height: 100vh;
  align-items: flex-start;
  justify-content: center;
  padding: 24px 16px;
  background:
    radial-gradient(circle at top, var(--mb-accent-soft), transparent 52%),
    var(--mb-bg);
}

.mobile-upload-card {
  width: 100%;
  max-width: 520px;
  padding: 24px;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: 18px;
  box-shadow: var(--mb-shadow-card);
}

.mobile-upload-head {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 24px;
}

.mobile-upload-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  font-size: 26px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  border-radius: 12px;
}

.mobile-upload-head h1 {
  margin: 0;
  font-size: 20px;
  color: var(--mb-text);
}

.mobile-upload-head p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--mb-text-muted);
}

.mobile-upload-state {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: center;
  padding: 36px 8px;
  font-size: 13px;
  color: var(--mb-text-secondary);
  text-align: center;
}

.mobile-upload-state--error strong {
  color: var(--mb-text);
}

.mobile-upload-state p {
  margin: 0;
  line-height: 1.7;
}

.mobile-upload-state__spinner {
  width: 26px;
  height: 26px;
  border: 3px solid var(--mb-border);
  border-top-color: var(--mb-accent);
  border-radius: 50%;
  animation: mobile-upload-spin 0.8s linear infinite;
}

.mobile-upload-meta {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 14px;
  margin-bottom: 16px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.mobile-upload-meta span {
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.mobile-upload-meta strong {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mobile-upload-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.mobile-upload-action {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: center;
  padding: 20px 10px;
  color: var(--mb-text);
  cursor: pointer;
  background-color: var(--mb-accent-soft);
  border: 1px solid var(--mb-accent);
  border-radius: 14px;
}

.mobile-upload-action:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.mobile-upload-action svg {
  width: 30px;
  height: 30px;
  fill: var(--mb-accent);
}

.mobile-upload-action span {
  font-size: 14px;
  font-weight: 600;
}

.mobile-upload-action small {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mobile-upload-file {
  display: none;
}

.mobile-upload-limit {
  margin: 14px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.mobile-upload-error {
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-color-danger);
}

.mobile-upload-list {
  margin-top: 20px;
  border-top: 1px solid var(--mb-border);
}

.mobile-upload-list > header {
  display: flex;
  justify-content: space-between;
  padding: 14px 0 8px;
  font-size: 13px;
  color: var(--mb-text);
}

.mobile-upload-list > header span {
  color: var(--mb-text-muted);
}

.mobile-upload-list ul {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.mobile-upload-list li {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.mobile-upload-file-icon {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  font-size: 11px;
  font-weight: 600;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 8px;
}

.mobile-upload-file-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-size: 13px;
  color: var(--mb-text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mobile-upload-file-size {
  flex: none;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mobile-upload-empty {
  margin: 0;
  padding: 12px 0 16px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mobile-upload-success {
  margin: 16px 0 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--mb-accent);
}

@keyframes mobile-upload-spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
