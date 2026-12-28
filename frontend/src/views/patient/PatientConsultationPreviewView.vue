<script setup>
import { computed, nextTick, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Cpu, Top } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import AttachmentPicker from '@/components/chat/AttachmentPicker.vue'
import AttachmentCards from '@/components/chat/AttachmentCards.vue'
import {
  agentProfiles,
  buildConsultationReply,
  quickSymptoms,
} from '@/mock/patient/consultation'
import { useAuthStore } from '@/stores/auth'
import { useReportsStore } from '@/stores/reports'

const authStore = useAuthStore()
const reportsStore = useReportsStore()
const router = useRouter()
const patient = computed(() => authStore.currentPatientProfile)

const messages = ref([])
const draft = ref('')
const pendingAttachments = ref([])
const isReplying = ref(false)
const ended = ref(false)
const consultationStartedAt = ref('')
const messagesRef = ref(null)
const timers = []
let messageSeq = 0

const activeTopic = computed(
  () => messages.value.find((item) => item.type === 'patient')?.content ?? '',
)

const consultedAgents = computed(() => {
  const names = []
  messages.value.forEach((item) => {
    if (item.type === 'specialist_agent' && !names.includes(item.name)) {
      names.push(item.name)
    }
  })
  return names
})

const consultedAgentsDepartment = computed(() => {
  const first = messages.value.find((item) => item.type === 'specialist_agent')
  return first?.role || '全科医学科'
})

const consultStatus = computed(() => {
  if (ended.value) return '已结束'
  if (isReplying.value) return '分析中'
  if (messages.value.length) return '进行中'
  return '待开始'
})

const statusType = computed(
  () =>
    ({ 待开始: 'info', 分析中: 'warning', 进行中: 'primary', 已结束: 'success' })[
      consultStatus.value
    ],
)

const canEndConsultation = computed(
  () => messages.value.length > 0 && !isReplying.value && !ended.value,
)

function nowTime() {
  const now = new Date()
  return `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
}

function nowDateTime() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

function scrollToBottom() {
  nextTick(() => {
    const element = messagesRef.value
    if (element) element.scrollTop = element.scrollHeight
  })
}

function pushMessage(payload) {
  messageSeq += 1
  messages.value.push({
    id: `MSG-${Date.now()}-${messageSeq}`,
    time: nowTime(),
    ...payload,
  })
  scrollToBottom()
}

function scheduleReply(script) {
  isReplying.value = true
  let delay = 300

  timers.push(
    setTimeout(() => {
      const coordinator = agentProfiles.coordinator
      pushMessage({
        type: 'main_agent',
        agentId: coordinator.id,
        name: coordinator.name,
        role: coordinator.role,
        badge: coordinator.badge,
        tone: coordinator.tone,
        content: script.dispatch,
      })
    }, delay),
  )

  script.specialists.forEach((agentId) => {
    delay += 420
    timers.push(
      setTimeout(() => {
        const agent = agentProfiles[agentId]
        pushMessage({
          type: 'specialist_agent',
          agentId,
          name: agent.name,
          role: agent.role,
          badge: agent.badge,
          tone: agent.tone,
          content: script.replies[agentId],
        })
      }, delay),
    )
  })

  delay += 500
  timers.push(
    setTimeout(() => {
      const coordinator = agentProfiles.coordinator
      pushMessage({
        type: 'main_agent',
        agentId: coordinator.id,
        name: coordinator.name,
        role: coordinator.role,
        badge: coordinator.badge,
        tone: coordinator.tone,
        content: script.summary,
      })
      isReplying.value = false
      scrollToBottom()
    }, delay),
  )
}

function sendMessage(text) {
  const content = (text ?? draft.value).trim()
  const attachments = [...pendingAttachments.value]
  if ((!content && !attachments.length) || isReplying.value || ended.value) return

  if (!consultationStartedAt.value) consultationStartedAt.value = nowDateTime()
  draft.value = ''
  pendingAttachments.value = []
  pushMessage({
    type: 'patient',
    name: patient.value?.name ?? '患者',
    content,
    attachments,
  })
  scheduleReply(buildConsultationReply(content || '请查看我上传的附件'))
}

function useQuick(question) {
  sendMessage(question.text)
}

async function endConsultation() {
  if (!canEndConsultation.value) return

  try {
    await ElMessageBox.confirm(
      '结束后将根据本次问诊内容生成 AI 问诊报告，本对话将不再继续。确定结束问诊吗？',
      '结束问诊',
      {
        confirmButtonText: '结束并生成报告',
        cancelButtonText: '继续问诊',
        type: 'warning',
      },
    )
  } catch {
    return
  }

  const finalSummary = [...messages.value]
    .reverse()
    .find((item) => item.type === 'main_agent' && item.content.includes('阶段性小结'))
  const advice = messages.value
    .filter((item) => item.type === 'specialist_agent')
    .map((item) => item.content)
    .slice(0, 3)

  const report = reportsStore.addConsultationReport({
    patientId: authStore.user?.patientId,
    topic: activeTopic.value,
    summary: finalSummary?.content.replace(/^阶段性小结：/, '') ?? '',
    advice,
    department: consultedAgentsDepartment.value,
    consultationStartedAt: consultationStartedAt.value,
  })

  ended.value = true
  ElMessage.success('问诊已完成，正在为您生成待审核报告，请选择审核医生')
  await router.push({ path: '/reports', query: { reportId: report.reportId, selectReviewer: '1' } })
}

onUnmounted(() => {
  timers.forEach((timer) => clearTimeout(timer))
})
</script>

<template>
  <section class="consult-page mb-page">
    <PageHeader title="AI 智能问诊" description="多智能体协作的辅助问诊，帮助梳理症状与就医方向">
      <template #actions>
        <el-tag type="warning" effect="plain" round>Mock 预览</el-tag>
      </template>
    </PageHeader>

    <div class="consult-layout">
      <section class="chat-panel mb-panel">
        <header class="chat-head">
          <div class="chat-head__main">
            <h2 class="chat-title">问诊对话</h2>
            <p class="chat-subtitle">AI 多智能体协作 · 仅提供辅助参考</p>
          </div>
          <div class="chat-head__actions">
            <el-tag :type="statusType" effect="plain" round>{{ consultStatus }}</el-tag>
            <el-button
              v-if="messages.length && !ended"
              class="end-consult-btn"
              size="small"
              type="primary"
              plain
              :disabled="!canEndConsultation"
              @click="endConsultation"
            >
              结束问诊
            </el-button>
          </div>
        </header>

        <div ref="messagesRef" class="chat-body">
          <div v-if="!messages.length" class="welcome">
            <span class="welcome__icon">
              <el-icon :size="26"><Cpu /></el-icon>
            </span>
            <h3 class="welcome__title">AI 多智能体辅助问诊</h3>
            <p class="welcome__desc">
              描述您的症状，主智能体会协调专科智能体共同分析，并给出初步建议与就医方向。
            </p>
            <ol class="welcome__steps">
              <li><span>1</span>描述症状与持续时间</li>
              <li><span>2</span>主智能体调度专科分析</li>
              <li><span>3</span>整合意见并给出建议</li>
            </ol>
            <div class="welcome__chips">
              <button
                v-for="item in quickSymptoms"
                :key="item.label"
                type="button"
                class="quick-chip"
                @click="useQuick(item)"
              >
                {{ item.label }}
              </button>
            </div>
            <p class="welcome__note">AI 仅提供辅助参考，不能代替医生诊断。</p>
          </div>

          <ul v-else class="message-list">
            <li
              v-for="message in messages"
              :key="message.id"
              class="msg"
              :class="`msg--${message.type}`"
            >
              <span
                class="msg__avatar"
                :class="
                  message.type === 'patient'
                    ? 'msg__avatar--patient'
                    : `msg__avatar--${message.tone}`
                "
              >
                {{
                  message.type === 'patient'
                    ? '患'
                    : message.agentId === 'coordinator'
                      ? '协'
                      : message.name.slice(0, 1)
                }}
              </span>

              <div class="msg__main">
                <div class="msg__head">
                  <span class="msg__name">
                    {{ message.type === 'patient' ? patient.name : message.name }}
                  </span>
                  <span
                    v-if="message.type !== 'patient'"
                    class="msg__badge"
                    :class="
                      message.agentId === 'coordinator'
                        ? 'msg__badge--main'
                        : 'msg__badge--specialist'
                    "
                  >
                    {{ message.badge }}
                  </span>
                  <span v-if="message.type !== 'patient'" class="msg__role">
                    {{ message.role }}
                  </span>
                  <span class="msg__time">{{ message.time }}</span>
                </div>
                <p v-if="message.content" class="msg__content">{{ message.content }}</p>
                <AttachmentCards
                  v-if="message.attachments?.length"
                  :attachments="message.attachments"
                />
              </div>
            </li>

            <li v-if="isReplying" class="msg msg--typing">
              <span class="msg__avatar msg__avatar--accent">AI</span>
              <div class="msg__main">
                <span class="typing-dots"><i></i><i></i><i></i></span>
                <span class="typing-text">智能体正在分析…</span>
              </div>
            </li>
          </ul>
        </div>

        <footer class="composer">
          <div class="composer__chips">
            <span class="composer__chips-label">常见症状</span>
            <button
              v-for="item in quickSymptoms"
              :key="item.label"
              type="button"
              class="quick-chip quick-chip--sm"
              @click="useQuick(item)"
            >
              {{ item.label }}
            </button>
          </div>

          <div class="composer__row">
            <div class="composer__field">
              <AttachmentPicker
                v-model="pendingAttachments"
                :disabled="isReplying || ended"
              />
              <textarea
                v-model="draft"
                class="composer__input"
                rows="2"
                :disabled="isReplying"
                placeholder="请描述您的症状、持续时间和伴随情况…"
                @keydown.enter.exact.prevent="sendMessage()"
              ></textarea>
              <el-button
                class="composer__send"
                circle
                type="primary"
                aria-label="发送消息"
                :disabled="(!draft.trim() && !pendingAttachments.length) || isReplying"
                @click="sendMessage()"
              >
                <el-icon><Top /></el-icon>
              </el-button>
            </div>
          </div>

          <p class="composer__note">
            AI 建议仅供辅助参考，不能替代医生诊断；紧急情况请立即拨打 120。
          </p>
        </footer>
      </section>

      <aside class="consult-side">
        <section class="mb-panel side-card">
          <header class="side-card__head">
            <h2>患者信息</h2>
          </header>
          <div class="patient-head">
            <span class="patient-avatar">{{ patient.name.slice(0, 1) }}</span>
            <div>
              <p class="patient-name">{{ patient.name }}</p>
              <p class="patient-meta">{{ patient.gender }} · {{ patient.age }} 岁</p>
            </div>
          </div>
          <div class="side-rows">
            <div class="side-row">
              <span>患者编号</span>
              <strong>{{ patient.id }}</strong>
            </div>
            <div class="side-row">
              <span>联系电话</span>
              <strong>{{ patient.phone }}</strong>
            </div>
            <div class="side-row">
              <span>身高 / 体重</span>
              <strong>{{ patient.height }} / {{ patient.weight }}</strong>
            </div>
          </div>
        </section>

        <section class="mb-panel side-card">
          <header class="side-card__head">
            <h2>健康档案</h2>
          </header>
          <div class="health-block">
            <h3>过敏史</h3>
            <div v-if="patient?.allergies?.length" class="tag-row">
              <el-tag
                v-for="item in patient.allergies"
                :key="item"
                size="small"
                type="danger"
                effect="plain"
                round
              >
                {{ item }}
              </el-tag>
            </div>
            <p v-else class="side-note">暂无记录</p>
          </div>
          <div class="health-block">
            <h3>慢性疾病</h3>
            <div v-if="patient?.chronicDiseases?.length" class="tag-row">
              <el-tag
                v-for="item in patient.chronicDiseases"
                :key="item"
                size="small"
                effect="plain"
                round
              >
                {{ item }}
              </el-tag>
            </div>
            <p v-else class="side-note">暂无记录</p>
          </div>
        </section>

        <section class="mb-panel side-card">
          <header class="side-card__head">
            <h2>当前问诊</h2>
            <el-tag :type="statusType" size="small" effect="plain" round>
              {{ consultStatus }}
            </el-tag>
          </header>
          <div class="side-rows">
            <div class="side-row side-row--column">
              <span>当前主诉</span>
              <strong class="side-row__text">{{ activeTopic || '尚未填写' }}</strong>
            </div>
          </div>
          <div class="health-block">
            <h3>已调度智能体</h3>
            <div v-if="consultedAgents.length" class="tag-row">
              <el-tag
                v-for="item in consultedAgents"
                :key="item"
                size="small"
                effect="plain"
                round
              >
                {{ item }}
              </el-tag>
            </div>
            <p v-else class="side-note">发送症状后，主智能体会自动调度专科智能体。</p>
          </div>
        </section>

        <section class="mb-panel side-card">
          <header class="side-card__head">
            <h2>问诊注意事项</h2>
          </header>
          <ul class="notice-list">
            <li>AI 建议仅作辅助参考，不能替代医生诊断。</li>
            <li>出现胸痛、呼吸困难、意识异常等紧急情况，请立即就医或拨打 120。</li>
            <li>请如实描述症状与用药情况，便于获得更准确的建议。</li>
            <li>涉及个人隐私的信息请谨慎提供。</li>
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
  grid-template-columns: minmax(0, 1fr) 300px;
  gap: 16px;
  height: calc(100vh - 196px);
  min-height: 620px;
}

/* 对话区 */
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

.chat-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.chat-subtitle {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.chat-head__actions {
  display: flex;
  flex: none;
  gap: 8px;
  align-items: center;
}

.chat-body {
  flex: 1;
  min-height: 0;
  padding: 18px 20px;
  overflow-y: auto;
}

/* 欢迎引导 */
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

.welcome__steps {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
  margin: 18px 0;
  padding: 0;
  list-style: none;
}

.welcome__steps li {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 6px 12px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface-muted);
  border-radius: 999px;
}

.welcome__steps span {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  font-size: 10px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 50%;
}

.welcome__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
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

.quick-chip:hover {
  color: var(--mb-accent);
  border-color: var(--mb-accent);
}

.quick-chip--sm {
  padding: 3px 10px;
  font-size: 11px;
}

/* 消息 */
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

.msg__avatar--teal {
  background-color: var(--mb-tone-teal);
}

.msg__avatar--amber {
  background-color: var(--mb-tone-amber);
}

.msg__avatar--violet {
  background-color: var(--mb-tone-violet);
}

.msg__avatar--slate {
  background-color: var(--mb-tone-slate);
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

.msg__badge--specialist {
  color: var(--mb-accent);
  border: 1px solid var(--mb-accent);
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

.msg--specialist_agent .msg__content {
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
}

.msg--typing {
  align-items: center;
}

.typing-dots {
  display: inline-flex;
  gap: 3px;
  align-items: center;
  padding: 6px 10px;
  margin-bottom: 4px;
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
  margin-left: 6px;
  font-size: 11px;
  color: var(--mb-text-muted);
}

/* 输入区 */
.composer {
  flex: none;
  padding: 12px 20px 14px;
  border-top: 1px solid var(--mb-border);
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

.composer__input-wrap {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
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

.composer__field :deep(.attach-picker) {
  display: contents;
}

.composer__field :deep(.attach-preview) {
  order: 0;
  margin: 0 0 6px;
}

.composer__field :deep(.attach-actions) {
  order: 2;
  margin: 4px 0 0;
}

.composer__field .composer__input {
  order: 1;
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

.composer__note {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

/* 右侧信息区 */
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
  font-weight: 500;
  color: var(--mb-text);
  text-align: right;
}

.side-row__text {
  line-height: 1.6;
  text-align: left;
  overflow-wrap: anywhere;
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
