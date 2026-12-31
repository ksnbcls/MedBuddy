<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { listAiConsultations } from '@/api/aiConsultations'
import { useAuthStore } from '@/stores/auth'
import {
  consultationStatusLabel,
  consultationStatusType,
  formatDateTimeMinute,
  patientConsultationErrorText,
} from '@/utils/patientConsultationPresentation'

const PAGE_SIZE = 8

const authStore = useAuthStore()
const router = useRouter()

const records = ref([])
const page = ref(1)
const total = ref(0)
const loading = ref(false)
const loaded = ref(false)
const errorText = ref('')
const isPreview = computed(() => authStore.isPreviewSession)

let requestId = 0

function startTime(item) {
  return formatDateTimeMinute(item.startedAt || item.createdAt)
}

async function loadRecords() {
  if (isPreview.value) {
    records.value = []
    total.value = 0
    errorText.value = ''
    loaded.value = true
    loading.value = false
    return
  }

  const currentRequestId = ++requestId
  loading.value = true
  errorText.value = ''

  try {
    const data = await listAiConsultations({
      page: page.value,
      pageSize: PAGE_SIZE,
    })
    if (currentRequestId !== requestId) return

    records.value = Array.isArray(data?.items) ? data.items : []
    total.value = Number(data?.total ?? 0)
    if (Number.isFinite(Number(data?.page)) && Number(data.page) > 0) {
      page.value = Number(data.page)
    }
    loaded.value = true
  } catch (error) {
    if (currentRequestId !== requestId) return
    records.value = []
    total.value = 0
    loaded.value = true
    errorText.value = patientConsultationErrorText(error, 'list')
  } finally {
    if (currentRequestId === requestId) loading.value = false
  }
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadRecords()
}

function openRecord(item) {
  if (!item?.id) return
  router.push({
    name: 'consultation',
    query: { consultationId: String(item.id) },
  })
}

function openConsultation() {
  router.push({ name: 'consultation' })
}

watch(
  () => [authStore.sessionMode, authStore.user?.patientId],
  () => {
    page.value = 1
    loadRecords()
  },
)

onMounted(loadRecords)
</script>

<template>
  <section class="records-panel mb-panel">
    <header class="records-head">
      <div>
        <h2>问诊记录</h2>
        <p>按问诊开始时间展示，点击可继续查看当次问诊对话。</p>
      </div>
      <div class="records-head__actions">
        <span v-if="!isPreview && loaded" class="records-count">共 {{ total }} 次问诊</span>
        <el-button
          v-if="!isPreview"
          text
          size="small"
          :loading="loading"
          @click="loadRecords"
        >
          刷新
        </el-button>
      </div>
    </header>

    <el-alert
      v-if="isPreview"
      class="records-preview"
      type="info"
      :closable="false"
      show-icon
      title="当前为本地 Mock 预览"
    >
      <template #default>
        <p class="records-preview__note">真实问诊记录需要登录后端患者账号后查看。</p>
        <el-button size="small" type="primary" plain @click="openConsultation">
          前往 AI 问诊
        </el-button>
      </template>
    </el-alert>

    <el-alert
      v-else-if="errorText"
      class="records-error"
      type="error"
      :closable="false"
      show-icon
      :title="errorText"
    >
      <el-button size="small" type="primary" plain @click="loadRecords">
        重试
      </el-button>
    </el-alert>

    <div v-if="isPreview" class="records-empty">
      <p>登录患者账号后，这里会展示 AI 问诊记录与问诊开始时间。</p>
    </div>

    <div v-else v-loading="loading" class="records-list">
      <article v-for="item in records" :key="item.id" class="record-card">
        <div class="record-card__time">
          <span>问诊开始</span>
          <time :datetime="item.startedAt || item.createdAt">{{ startTime(item) }}</time>
        </div>

        <div class="record-card__main">
          <div class="record-card__head">
            <h3>{{ item.title || 'AI 智能问诊' }}</h3>
            <div class="record-card__tags">
              <el-tag
                :type="consultationStatusType(item.status)"
                size="small"
                effect="plain"
                round
              >
                {{ consultationStatusLabel(item.status) }}
              </el-tag>
            </div>
          </div>
          <p v-if="item.chiefComplaint" class="record-card__topic">
            {{ item.chiefComplaint }}
          </p>
        </div>

        <el-button
          class="record-card__action"
          text
          type="primary"
          size="small"
          @click="openRecord(item)"
        >
          查看问诊
        </el-button>
      </article>

      <el-empty
        v-if="!loading && loaded && !errorText && !records.length"
        :image-size="56"
        description="暂无问诊记录"
      >
        <el-button type="primary" plain size="small" @click="openConsultation">
          前往 AI 问诊
        </el-button>
      </el-empty>
    </div>

    <div v-if="!isPreview && loaded && total > PAGE_SIZE" class="records-pagination">
      <el-pagination
        :current-page="page"
        :page-size="PAGE_SIZE"
        :total="total"
        layout="prev, pager, next"
        background
        :disabled="loading"
        @current-change="handlePageChange"
      />
    </div>
  </section>
</template>

<style scoped>
.records-panel {
  padding: 18px 20px 20px;
}

.records-head {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
}

.records-head h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.records-head p {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.records-head__actions {
  display: flex;
  gap: 10px;
  align-items: center;
  flex: none;
}

.records-count {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.records-preview,
.records-error {
  margin-bottom: 12px;
}

.records-preview__note {
  margin: 0 0 8px;
  line-height: 1.6;
}

.records-empty {
  padding: 30px 16px;
  text-align: center;
}

.records-empty p {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.records-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 60px;
}

.record-card {
  display: flex;
  gap: 18px;
  align-items: center;
  padding: 14px 16px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.record-card__time {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 4px;
  min-width: 150px;
  padding-right: 18px;
  border-right: 1px solid var(--mb-border);
}

.record-card__time span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.record-card__time time {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
  font-variant-numeric: tabular-nums;
}

.record-card__main {
  flex: 1;
  min-width: 0;
}

.record-card__head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.record-card__head h3 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.record-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.record-card__topic {
  margin: 5px 0 0;
  overflow: hidden;
  font-size: 12px;
  color: var(--mb-text-secondary);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.record-card__action {
  flex: none;
}

.records-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

@media (max-width: 900px) {
  .record-card {
    flex-wrap: wrap;
  }

  .record-card__time {
    min-width: 140px;
    border-right: none;
  }

  .record-card__action {
    margin-left: auto;
  }
}
</style>
