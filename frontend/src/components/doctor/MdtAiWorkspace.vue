<script setup>
import { computed, ref } from 'vue'
import AttachmentCards from '@/components/chat/AttachmentCards.vue'
import { AI_COLLAB_STEPS, COLLAB_STATUS_LABELS } from '@/mock/doctor/mdtCollaboration'

const props = defineProps({
  task: { type: Object, required: true },
  analysis: { type: Object, default: null },
  messages: { type: Array, default: () => [] },
  patientMessages: { type: Array, default: () => [] },
  finalOpinion: { type: Object, default: null },
  collaborationStatus: { type: String, default: 'idle' },
  aiStep: { type: Number, default: 0 },
  canControl: { type: Boolean, default: false },
})

const emit = defineEmits(['start', 'review', 'confirm', 'rediscuss', 'archive'])

const workspaceTab = ref('collaboration')

const status = computed(() => props.collaborationStatus || 'idle')
const statusLabel = computed(() => COLLAB_STATUS_LABELS[status.value] ?? status.value)
const isPending = computed(() => status.value === 'pending')
const isRevisionRequested = computed(() => status.value === 'revising')
const isAnalyzing = computed(() => status.value === 'analyzing')
const isReady = computed(() =>
  ['awaiting_review', 'confirmed', 'archived'].includes(status.value),
)
const isConfirmed = computed(() => ['confirmed', 'archived'].includes(status.value))
const isArchived = computed(() => status.value === 'archived')

const agents = computed(() => props.analysis?.agents ?? [])
const specialists = computed(() => props.analysis?.specialists ?? [])
const turns = computed(() => props.analysis?.turns ?? [])
const conflicts = computed(() => props.analysis?.conflicts ?? [])
const consensus = computed(() => props.analysis?.consensus ?? [])
const finalContent = computed(
  () => props.finalOpinion?.reviewContent || props.finalOpinion?.content || props.analysis?.finalReport || null,
)
const finalStatus = computed(() => {
  if (!props.finalOpinion) return ''
  if (props.finalOpinion.status === '已确认' || isConfirmed.value) return '已确认'
  if (props.finalOpinion.status === '审核中') return '医生审核版本已保存'
  return '待医生审核'
})

const publicMessages = computed(() => {
  const doctorAndAi = props.messages.map((message) => ({
    id: message.id,
    name: message.name,
    roleLabel: message.type === 'doctor' ? '医生' : 'AI 智能体',
    content: message.content,
    time: message.time,
    attachments: message.attachments ?? [],
  }))
  const patient = props.patientMessages.map((message) => ({
    id: message.id,
    name: message.senderName || '患者',
    roleLabel: '患者',
    content: message.content,
    time: message.createdAt,
    attachments: [],
  }))
  return [...doctorAndAi, ...patient]
})

const currentStep = computed(() => {
  if (status.value === 'analyzing') return Math.max(1, Math.min(4, props.aiStep || 1))
  if (status.value === 'pending') return 0
  if (status.value === 'revising') return 0
  if (status.value === 'awaiting_review') return 5
  if (status.value === 'confirmed') return 5
  if (status.value === 'archived') return 6
  return 0
})

function stepState(index) {
  const key = index + 1
  if (isArchived.value) return 'done'
  if (status.value === 'confirmed') return key <= 5 ? 'done' : 'active'
  if (status.value === 'awaiting_review') {
    if (key <= 4) return 'done'
    return key === 5 ? 'active' : 'pending'
  }
  if (status.value === 'analyzing') {
    if (key < currentStep.value) return 'done'
    if (key === currentStep.value) return 'active'
    return 'pending'
  }
  return 'pending'
}

function agentStatus(agent) {
  if (status.value === 'pending') return '待启动'
  if (status.value === 'analyzing') {
    if (agent.id === 'COORD') return '协作中'
    return props.aiStep >= 2 ? '分析中' : '待分析'
  }
  if (status.value === 'revising') return '待重新分析'
  if (status.value === 'awaiting_review') return '分析完成'
  if (status.value === 'confirmed') return '已完成'
  if (status.value === 'archived') return '已归档'
  return agent.status || '待分析'
}

function agentStatusType(agent) {
  const current = agentStatus(agent)
  if (['完成', '分析完成', '已完成', '已归档'].some((item) => current.includes(item))) return 'success'
  if (current === '分析中' || current === '协作中' || current === '待重新分析') return 'warning'
  return 'info'
}

function kindLabel(kind) {
  return (
    {
      case: '病例整理',
      analysis: '独立分析',
      challenge: '提出质疑',
      revision: '观点修正',
      support: '补充意见',
      consensus: '形成共识',
    }[kind] ?? '讨论'
  )
}

function turnLabel(turn) {
  if (!turn.to) return turn.from?.name ?? '系统'
  return `${turn.from?.name ?? '系统'} → ${turn.to?.name ?? '系统'}`
}

function goReview() {
  emit('review')
}

function start() {
  emit('start')
}

function confirm() {
  emit('confirm')
}

function rediscuss() {
  emit('rediscuss')
}

function archive() {
  emit('archive')
}
</script>

<template>
  <div class="mdt-ai-workspace">
    <div class="ai-workspace__tabs">
      <button
        type="button"
        class="ai-workspace__tab"
        :class="{ 'ai-workspace__tab--active': workspaceTab === 'collaboration' }"
        @click="workspaceTab = 'collaboration'"
      >
        AI 协作分析
      </button>
      <button
        type="button"
        class="ai-workspace__tab"
        :class="{ 'ai-workspace__tab--active': workspaceTab === 'discussion' }"
        @click="workspaceTab = 'discussion'"
      >
        公开讨论记录
        <span v-if="publicMessages.length">{{ publicMessages.length }}</span>
      </button>
    </div>

    <template v-if="workspaceTab === 'collaboration'">
      <div class="ai-workspace__banner">
        <el-tag type="warning" effect="plain" size="small" round>模拟</el-tag>
        <span>模拟 AI 协作过程，用于界面演示，不代表真实模型推理。</span>
      </div>

      <div class="ai-workspace__status">
        <div>
          <p class="ai-workspace__eyebrow">当前状态</p>
          <h3>{{ statusLabel }}</h3>
        </div>
        <el-tag
          size="small"
          effect="plain"
          round
          :type="isArchived ? 'info' : isConfirmed ? 'success' : isAnalyzing ? 'warning' : 'primary'"
        >
          {{ task.topic }}
        </el-tag>
      </div>

      <div v-if="isPending" class="ai-workspace__empty">
        <p>会诊对话已结束，等待主治医生启动智能体协作分析。</p>
        <el-button v-if="canControl" type="primary" @click="start">
          开始 AI 协作分析
        </el-button>
        <span v-else class="ai-workspace__readonly">仅主治医生可以启动分析。</span>
      </div>

      <div v-else-if="isRevisionRequested" class="ai-workspace__empty">
        <p>医生已要求重新讨论，将根据本轮反馈重新整理病例并修正意见。</p>
        <el-button v-if="canControl" type="primary" @click="start">
          开始重新讨论
        </el-button>
        <span v-else class="ai-workspace__readonly">等待主治医生启动重新讨论。</span>
      </div>

      <div v-else-if="isAnalyzing" class="ai-workspace__empty">
        <p>智能体正在协作分析，请稍候。</p>
        <span class="ai-workspace__readonly">
          当前为模拟进度，真实环境由后端 AI 服务返回阶段状态。
        </span>
      </div>

      <div v-else-if="status === 'awaiting_review'" class="ai-workspace__review-note">
        <strong>AI 协作分析已完成。</strong>
        <span>请主治医生审核最终综合意见，可修改、确认或要求重新讨论。</span>
      </div>

      <div class="ai-workspace__steps">
        <div
          v-for="(step, index) in AI_COLLAB_STEPS"
          :key="step.key"
          class="ai-step"
          :class="`ai-step--${stepState(index)}`"
        >
          <span class="ai-step__dot">{{ step.key }}</span>
          <span class="ai-step__label">{{ step.label }}</span>
        </div>
      </div>

      <section class="ai-workspace__section">
        <header class="ai-workspace__section-head">
          <h4>参与讨论的智能体</h4>
          <span>{{ agents.length }} 个</span>
        </header>
        <div class="ai-agent-list">
          <article v-for="agent in agents" :key="agent.id" class="ai-agent">
            <div class="ai-agent__main">
              <strong>{{ agent.name }}</strong>
              <small>{{ agent.specialty }} · {{ agent.role }}</small>
            </div>
            <el-tag size="small" effect="plain" round :type="agentStatusType(agent)">
              {{ agentStatus(agent) }}
            </el-tag>
          </article>
        </div>
      </section>

      <template v-if="isReady">
        <section class="ai-workspace__section">
          <header class="ai-workspace__section-head">
            <h4>各专科独立意见</h4>
            <span>模拟生成</span>
          </header>
          <div class="ai-opinion-list">
            <article v-for="agent in specialists" :key="`opinion-${agent.id}`" class="ai-opinion">
              <strong>{{ agent.name }} · {{ agent.specialty }}</strong>
              <p>{{ agent.opinion }}</p>
              <ul v-if="agent.evidence?.length">
                <li v-for="item in agent.evidence" :key="item">{{ item }}</li>
              </ul>
            </article>
          </div>
        </section>

        <section class="ai-workspace__section">
          <header class="ai-workspace__section-head">
            <h4>多方讨论过程</h4>
            <span>观点提出、质疑、修正与共识</span>
          </header>
          <ol class="ai-discussion">
            <li v-for="turn in turns" :key="turn.id" class="ai-discussion__item">
              <div class="ai-discussion__head">
                <strong>{{ turnLabel(turn) }}</strong>
                <el-tag size="small" effect="plain" round>{{ kindLabel(turn.kind) }}</el-tag>
              </div>
              <p>{{ turn.content }}</p>
              <small>{{ turn.createdAt }}</small>
            </li>
          </ol>
        </section>

        <section v-if="conflicts.length" class="ai-workspace__section">
          <header class="ai-workspace__section-head">
            <h4>观点冲突与处理</h4>
            <span>{{ conflicts.length }} 项</span>
          </header>
          <article v-for="(conflict, index) in conflicts" :key="index" class="ai-conflict">
            <strong>{{ conflict.topic }}</strong>
            <p>参与智能体：{{ conflict.agents.join('、') }}</p>
            <p>分歧：{{ conflict.detail }}</p>
            <p>处理：{{ conflict.resolution }}</p>
          </article>
        </section>

        <section v-if="consensus.length" class="ai-workspace__section">
          <header class="ai-workspace__section-head">
            <h4>最终共识</h4>
          </header>
          <ul class="ai-consensus">
            <li v-for="item in consensus" :key="item">{{ item }}</li>
          </ul>
        </section>

        <section class="ai-workspace__section">
          <header class="ai-workspace__section-head">
            <h4>最终综合报告</h4>
            <el-tag size="small" effect="plain" round>{{ finalStatus }}</el-tag>
          </header>
          <div v-if="finalContent" class="ai-report">
            <h5>病例摘要</h5>
            <p>{{ finalContent.caseSummary || '暂无' }}</p>
            <h5>专科意见</h5>
            <ul>
              <li v-for="item in finalContent.specialistOpinions || []" :key="item">{{ item }}</li>
            </ul>
            <h5>医生讨论</h5>
            <ul>
              <li v-for="item in finalContent.doctorDiscussion || []" :key="item">{{ item }}</li>
            </ul>
            <h5>综合分析与建议</h5>
            <p>{{ finalContent.analysis || '暂无' }}</p>
            <h5>风险提示</h5>
            <ul>
              <li v-for="item in finalContent.risks || []" :key="item">{{ item }}</li>
            </ul>
            <h5>随访建议</h5>
            <ul>
              <li v-for="item in finalContent.followUp || []" :key="item">{{ item }}</li>
            </ul>
          </div>
          <p v-else class="ai-workspace__readonly">最终意见尚未生成。</p>
        </section>

        <div class="ai-workspace__actions">
          <template v-if="canControl && status === 'awaiting_review'">
            <el-button type="primary" @click="goReview">审核 / 修改最终意见</el-button>
            <el-button
              type="success"
              :disabled="finalOpinion?.status !== '审核中'"
              @click="confirm"
            >
              确认并生成报告
            </el-button>
            <el-button plain type="warning" @click="rediscuss">要求重新讨论</el-button>
          </template>
          <template v-else-if="canControl && status === 'confirmed'">
            <el-button type="warning" plain @click="archive">归档会诊</el-button>
            <span class="ai-workspace__readonly">报告已生成，等待统一报告审核。</span>
          </template>
          <span v-else-if="isArchived" class="ai-workspace__readonly">
            会诊已归档，最终报告和讨论记录只读。
          </span>
          <span v-else-if="!canControl" class="ai-workspace__readonly">
            仅主治医生可以启动分析、审核、要求重新讨论和归档。
          </span>
        </div>
      </template>
    </template>

    <template v-else>
      <div class="ai-workspace__banner">
        <el-tag type="warning" effect="plain" size="small" round>记录</el-tag>
        <span>会诊期间产生的医生、智能体及患者公开交流记录。</span>
      </div>
      <ul v-if="publicMessages.length" class="ai-public-list">
        <li v-for="message in publicMessages" :key="message.id" class="ai-public-item">
          <header>
            <strong>{{ message.name }}</strong>
            <span>{{ message.roleLabel }}</span>
            <small>{{ message.time }}</small>
          </header>
          <p>{{ message.content }}</p>
          <AttachmentCards v-if="message.attachments.length" :attachments="message.attachments" />
        </li>
      </ul>
      <p v-else class="ai-workspace__readonly">暂无公开讨论记录。</p>
    </template>
  </div>
</template>

<style scoped>
.mdt-ai-workspace {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow-y: auto;
  padding: 0 16px 16px;
  gap: 12px;
}

.ai-workspace__tabs {
  display: flex;
  flex-shrink: 0;
  gap: 4px;
  padding: 4px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.ai-workspace__tab {
  flex: 1;
  padding: 6px 10px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background: transparent;
  border-radius: 6px;
}

.ai-workspace__tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-surface);
}

.ai-workspace__banner,
.ai-workspace__review-note {
  display: flex;
  flex-shrink: 0;
  gap: 8px;
  align-items: center;
  padding: 8px 10px;
  font-size: 11px;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.ai-workspace__review-note {
  flex-direction: column;
  align-items: flex-start;
  color: var(--mb-text-secondary);
}

.ai-workspace__review-note strong {
  color: var(--mb-text);
}

.ai-workspace__status {
  display: flex;
  flex-shrink: 0;
  gap: 10px;
  align-items: flex-start;
  justify-content: space-between;
}

.ai-workspace__eyebrow {
  margin: 0 0 3px;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.ai-workspace__status h3 {
  margin: 0;
  font-size: 14px;
  color: var(--mb-text);
}

.ai-workspace__empty,
.ai-workspace__readonly {
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-muted);
}

.ai-workspace__empty {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: flex-start;
  padding: 12px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.ai-workspace__empty p {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-secondary);
}

.ai-workspace__steps {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 6px;
}

.ai-step {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: center;
  min-width: 0;
  opacity: 0.5;
}

.ai-step--done,
.ai-step--active {
  opacity: 1;
}

.ai-step__dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  font-size: 10px;
  color: var(--mb-text-muted);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 50%;
}

.ai-step--done .ai-step__dot {
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  border-color: var(--mb-accent);
}

.ai-step--active .ai-step__dot {
  color: var(--mb-accent);
  border: 2px solid var(--mb-accent);
}

.ai-step__label {
  max-width: 100%;
  overflow: hidden;
  font-size: 10px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-workspace__section {
  flex-shrink: 0;
  padding-top: 4px;
}

.ai-workspace__section-head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.ai-workspace__section-head h4 {
  margin: 0;
  font-size: 13px;
  color: var(--mb-text);
}

.ai-workspace__section-head span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.ai-agent-list,
.ai-opinion-list,
.ai-public-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ai-agent {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  padding: 8px 10px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.ai-agent__main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.ai-agent__main strong,
.ai-opinion strong,
.ai-public-item strong {
  font-size: 12px;
  color: var(--mb-text);
}

.ai-agent__main small,
.ai-public-item small {
  color: var(--mb-text-muted);
}

.ai-opinion,
.ai-conflict,
.ai-public-item {
  padding: 10px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.ai-opinion p,
.ai-conflict p,
.ai-public-item p {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.ai-opinion ul,
.ai-report ul {
  margin: 6px 0 0;
  padding-left: 18px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.ai-discussion {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.ai-discussion__item {
  padding: 10px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.ai-discussion__head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.ai-discussion__head strong {
  font-size: 12px;
  color: var(--mb-text);
}

.ai-discussion__item p {
  margin: 6px 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.ai-discussion__item small {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.ai-consensus {
  margin: 0;
  padding-left: 18px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.ai-report h5 {
  margin: 10px 0 4px;
  font-size: 12px;
  color: var(--mb-accent);
}

.ai-report h5:first-child {
  margin-top: 0;
}

.ai-report p {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.ai-workspace__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  padding-top: 8px;
  border-top: 1px solid var(--mb-border);
}

.ai-public-item header {
  display: flex;
  gap: 8px;
  align-items: baseline;
  justify-content: space-between;
}

.ai-public-item header span {
  margin-right: auto;
  font-size: 10px;
  color: var(--mb-text-muted);
}

@media (max-width: 1180px) {
  .ai-workspace__steps {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
