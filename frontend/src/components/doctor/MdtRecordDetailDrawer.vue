<script setup>
import { computed, ref, watch } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { getPatientById } from '@/mock/doctor/patients'
import { useMdtStore } from '@/stores/mdt'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  record: {
    type: Object,
    default: null,
  },
  initialView: {
    type: String,
    default: 'summary',
  },
})

const emit = defineEmits(['update:modelValue'])
const mdtStore = useMdtStore()
const viewMode = ref('summary')
const speakerFilter = ref('all')
const keyword = ref('')

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const patient = computed(() =>
  props.record ? getPatientById(props.record.patientId) : null,
)

const rawMessages = computed(() =>
  props.record ? mdtStore.getRawConversationMessages(props.record.taskId || props.record.id) : [],
)

const speakerOptions = computed(() => {
  const names = new Set(rawMessages.value.map((message) => message.senderName).filter(Boolean))
  return [...names]
})

const filteredMessages = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return rawMessages.value.filter((message) => {
    const matchesSpeaker =
      speakerFilter.value === 'all' || message.senderName === speakerFilter.value
    const text = `${message.senderName ?? ''} ${message.senderDepartment ?? ''} ${
      message.content ?? ''
    } ${message.rawContent ?? ''}`.toLowerCase()
    return matchesSpeaker && (!kw || text.includes(kw))
  })
})

const timeline = computed(() => props.record?.timeline ?? [])

watch(
  () => [props.modelValue, props.initialView, props.record?.id],
  () => {
    if (!props.modelValue) return
    viewMode.value = props.initialView === 'raw' ? 'raw' : 'summary'
    speakerFilter.value = 'all'
    keyword.value = ''
  },
  { immediate: true },
)

function roleLabel(role) {
  if (role === 'doctor') return '医生'
  if (role === 'ai') return '智能体'
  if (role === 'patient') return '患者'
  return '系统'
}

function originLabel(origin) {
  if (origin === 'asr') return 'ASR 原始转写'
  if (origin === 'corrected') return '人工修正'
  if (origin === 'ai_public') return '智能体公开交流'
  if (origin === 'typed') return '文字消息'
  return origin || '原始记录'
}

function originType(origin) {
  if (origin === 'asr') return 'warning'
  if (origin === 'corrected') return 'primary'
  if (origin === 'ai_public') return 'success'
  return 'info'
}

function messageTime(message) {
  return message.occurredAt || message.createdAt || ''
}
</script>

<template>
  <el-drawer v-model="visible" class="record-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="record" class="drawer-head">
        <div class="drawer-head__main">
          <h2 class="drawer-head__name">{{ record.topic }}</h2>
          <span class="drawer-head__meta">{{ record.id }} · {{ record.startedAt }}</span>
        </div>
        <StatusTag :status="record.status" />
      </div>
    </template>

    <div v-if="record" class="drawer-body">
      <div class="view-tabs">
        <button
          type="button"
          class="view-tab"
          :class="{ 'view-tab--active': viewMode === 'summary' }"
          @click="viewMode = 'summary'"
        >
          会诊纪要
        </button>
        <button
          type="button"
          class="view-tab"
          :class="{ 'view-tab--active': viewMode === 'raw' }"
          @click="viewMode = 'raw'"
        >
          完整原始对话
          <span class="view-tab__count">{{ rawMessages.length }}</span>
        </button>
      </div>

      <template v-if="viewMode === 'summary'">
      <section class="record-section">
        <h3 class="record-section__title">患者基本信息</h3>
        <el-descriptions v-if="patient" :column="2" border>
          <el-descriptions-item label="姓名">{{ patient.name }}</el-descriptions-item>
          <el-descriptions-item label="患者编号">{{ patient.id }}</el-descriptions-item>
          <el-descriptions-item label="性别">{{ patient.gender }}</el-descriptions-item>
          <el-descriptions-item label="年龄">{{ patient.age }} 岁</el-descriptions-item>
          <el-descriptions-item label="患者状态">
            <StatusTag :status="patient.status" />
          </el-descriptions-item>
          <el-descriptions-item label="联系电话">{{ patient.phone }}</el-descriptions-item>
        </el-descriptions>
        <p v-else class="record-text">未找到关联的患者信息。</p>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">会诊主题及主诉</h3>
        <p class="record-text"><span class="record-text__label">会诊主题：</span>{{ record.topic }}</p>
        <p class="record-text"><span class="record-text__label">主诉：</span>{{ record.chiefComplaint }}</p>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">AI 整理病例摘要</h3>
        <p class="record-text">{{ record.caseSummary }}</p>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">参与智能体</h3>
        <div class="agent-tags">
          <el-tag
            v-for="agent in record.agents"
            :key="agent"
            size="small"
            effect="plain"
            round
          >
            {{ agent }}
          </el-tag>
        </div>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">会诊过程时间线</h3>
        <el-timeline class="record-timeline">
          <el-timeline-item
            v-for="(step, index) in timeline"
            :key="`${step.time}-${index}`"
            :timestamp="step.time"
            placement="top"
          >
            <p class="timeline__title">{{ step.title }}</p>
            <p class="timeline__detail">{{ step.detail }}</p>
          </el-timeline-item>
        </el-timeline>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">智能体分析意见</h3>
        <div class="opinion-list">
          <article v-for="item in record.opinions" :key="item.agent" class="opinion-item">
            <header class="opinion-item__head">
              <span class="opinion-item__agent">{{ item.agent }}</span>
              <el-tag size="small" effect="plain" round>置信度 {{ item.confidence }}</el-tag>
            </header>
            <p class="opinion-item__text">{{ item.opinion }}</p>
          </article>
        </div>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">意见冲突及处理结果</h3>
        <div class="conflict" :class="{ 'conflict--active': record.conflict.hasConflict }">
          <el-tag
            size="small"
            effect="plain"
            :type="record.conflict.hasConflict ? 'danger' : 'success'"
            round
          >
            {{ record.conflict.hasConflict ? '存在意见分歧' : '意见一致' }}
          </el-tag>
          <p class="conflict__text"><span class="record-text__label">冲突说明：</span>{{ record.conflict.summary }}</p>
          <p class="conflict__text"><span class="record-text__label">处理结果：</span>{{ record.conflict.resolution }}</p>
        </div>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">最终综合建议</h3>
        <p class="record-text">{{ record.recommendation }}</p>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">医生确认结果</h3>
        <p class="record-text">
          <el-tag
            size="small"
            effect="plain"
            :type="record.doctorConfirm.status === '已确认' ? 'success' : 'warning'"
            round
          >
            {{ record.doctorConfirm.status }}
          </el-tag>
        </p>
        <template v-if="record.doctorConfirm.confirmedAt">
          <p class="record-text">{{ record.doctorConfirm.opinion }}</p>
          <p class="record-text record-text--muted">确认时间：{{ record.doctorConfirm.confirmedAt }}</p>
        </template>
        <p v-else class="record-text record-text--muted">会诊仍在进行中，等待医生确认。</p>
      </section>

      </template>

      <template v-else>
        <div class="raw-toolbar">
          <el-select v-model="speakerFilter" placeholder="全部发言人" clearable>
            <el-option label="全部发言人" value="all" />
            <el-option
              v-for="name in speakerOptions"
              :key="name"
              :label="name"
              :value="name"
            />
          </el-select>
          <el-input v-model="keyword" placeholder="搜索关键字" clearable />
          <span class="raw-count">共 {{ filteredMessages.length }} 条</span>
        </div>

        <div v-if="filteredMessages.length" class="raw-list">
          <article
            v-for="message in filteredMessages"
            :key="message.id"
            class="raw-message"
            :class="`raw-message--${message.senderRole}`"
          >
            <header class="raw-message__head">
              <div class="raw-message__speaker">
                <span class="raw-avatar">{{ message.senderName?.slice(0, 1) }}</span>
                <div>
                  <strong>{{ message.senderName }}</strong>
                  <span>{{ roleLabel(message.senderRole) }}<template v-if="message.senderDepartment"> · {{ message.senderDepartment }}</template></span>
                </div>
              </div>
              <div class="raw-message__meta">
                <el-tag
                  :type="originType(message.contentOrigin)"
                  size="small"
                  effect="plain"
                  round
                >
                  {{ originLabel(message.contentOrigin) }}
                </el-tag>
                <time>{{ messageTime(message) }}</time>
              </div>
            </header>
            <p class="raw-message__content">{{ message.content }}</p>
            <div
              v-if="message.contentOrigin === 'corrected' && message.rawContent"
              class="raw-original"
            >
              <span>原始识别文本（未被覆盖）</span>
              <p>{{ message.rawContent }}</p>
            </div>
            <div v-else-if="message.contentOrigin === 'asr' && message.rawContent" class="raw-original">
              <span>ASR 原始转写</span>
              <p>{{ message.rawContent }}</p>
            </div>
          </article>
        </div>
        <p v-else class="raw-empty">当前筛选条件下暂无公开原始对话记录。</p>

        <p class="drawer-note">
          仅展示医生文字消息、智能体实际公开交流内容和 ASR 原始转写；不展示 AI 内部思维链。人工修正不会覆盖原始识别文本。
        </p>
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
}

.drawer-head__main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.drawer-head__name {
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-head__meta {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.record-section__title {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.record-text {
  margin: 0 0 6px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--mb-text-secondary);
}

.record-text__label {
  font-weight: 500;
  color: var(--mb-text);
}

.record-text--muted {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.agent-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.record-timeline {
  padding-left: 4px;
}

.timeline__title {
  margin: 0 0 2px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.timeline__detail {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.opinion-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.opinion-item {
  padding: 12px 14px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.opinion-item__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.opinion-item__agent {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-accent);
}

.opinion-item__text {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.conflict {
  padding: 14px 16px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.conflict--active {
  border-color: var(--el-color-danger-light-7);
}

.conflict__text {
  margin: 8px 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.view-tabs {
  display: flex;
  gap: 6px;
  padding: 5px;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.view-tab {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 7px 14px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: transparent;
  border-radius: 6px;
}

.view-tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.view-tab__count {
  padding: 0 5px;
  font-size: 10px;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
  border-radius: 999px;
}

.raw-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.raw-toolbar .el-select {
  width: 170px;
}

.raw-toolbar .el-input {
  width: 220px;
}

.raw-count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.raw-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.raw-message {
  padding: 12px 14px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.raw-message--ai {
  border-left: 3px solid var(--mb-accent);
}

.raw-message__head {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  justify-content: space-between;
}

.raw-message__speaker {
  display: flex;
  gap: 8px;
  align-items: center;
}

.raw-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  font-size: 12px;
  color: var(--mb-accent);
  background-color: var(--mb-surface);
  border-radius: 50%;
}

.raw-message__speaker strong {
  display: block;
  font-size: 12px;
  color: var(--mb-text);
}

.raw-message__speaker span {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.raw-message__meta {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.raw-message__content {
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.75;
  color: var(--mb-text-secondary);
  white-space: pre-wrap;
}

.raw-original {
  padding: 8px 10px;
  margin-top: 10px;
  background-color: var(--mb-surface);
  border: 1px dashed var(--mb-border);
  border-radius: 6px;
}

.raw-original span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.raw-original p {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
  white-space: pre-wrap;
}

.raw-empty {
  padding: 28px 0;
  font-size: 13px;
  color: var(--mb-text-muted);
  text-align: center;
}

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}
</style>
