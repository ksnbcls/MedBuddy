<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Microphone, Mute, VideoCamera, VideoCameraFilled } from '@element-plus/icons-vue'
import { participationLabels, taskStatusLabels } from '@/mock/patient/mdtCenter'
import { useAuthStore } from '@/stores/auth'
import { useMdtStore } from '@/stores/mdt'
import { MDT_FEE_AMOUNT } from '@/config/medicalFees'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const mdtStore = useMdtStore()
const patientId = computed(() => authStore.user?.patientId)
const taskId = computed(() => String(route.params.taskId ?? ''))

const task = computed(() => mdtStore.getTask(taskId.value))
const authorized = computed(() => Boolean(task.value && task.value.patientId === patientId.value))
const ended = computed(() => ['completed', 'cancelled'].includes(task.value?.taskStatus))
const canParticipate = computed(
  () =>
    authorized.value &&
    ['accepted', 'joined'].includes(task.value?.participation) &&
    Boolean(task.value?.feeConfirmedAt) &&
    !ended.value,
)
const messages = computed(() => mdtStore.getPublicMessages(taskId.value, patientId.value))

const micOn = ref(true)
const cameraOn = ref(true)
const draft = ref('')
const messagesRef = ref(null)

const supplementVisible = ref(false)
const supplementForm = reactive({ symptoms: '', change: '', attachmentName: '' })
const attachmentInput = ref(null)

onMounted(() => {
  if (authorized.value && task.value.participation === 'accepted') {
    mdtStore.joinRoom(taskId.value)
  }
})

function taskLabel(status) {
  return taskStatusLabels[status] ?? status
}

function participationLabel(status) {
  return participationLabels[status] ?? status
}

function sendMessage() {
  const content = draft.value.trim()
  if (!content || !canParticipate.value) return
  if (mdtStore.sendPatientMessage(taskId.value, patientId.value, content)) {
    draft.value = ''
    requestAnimationFrame(() => {
      if (messagesRef.value) messagesRef.value.scrollTop = messagesRef.value.scrollHeight
    })
  }
}

function chooseAttachment(event) {
  const file = event.target.files?.[0]
  if (file) supplementForm.attachmentName = file.name
  event.target.value = ''
}

function submitSupplement() {
  if (!supplementForm.symptoms.trim() && !supplementForm.change.trim()) {
    ElMessage.warning('请至少填写症状描述或病情变化')
    return
  }
  mdtStore.addPatientSupplement(taskId.value, patientId.value, { ...supplementForm })
  supplementVisible.value = false
  supplementForm.symptoms = ''
  supplementForm.change = ''
  supplementForm.attachmentName = ''
  ElMessage.success('补充资料已提交，医生可在会诊中查看（本地演示）')
}

function leaveRoom() {
  mdtStore.exitRoom(taskId.value, patientId.value)
  ElMessage.success('已退出会诊室，会诊仍将继续')
  router.push('/my-treatment?tab=mdt')
}
</script>

<template>
  <section class="mdt-room-page mb-page">
    <header class="room-head">
      <el-button text class="room-back" @click="router.push('/my-treatment?tab=mdt')">
        <el-icon><ArrowLeft /></el-icon>
        返回我的诊疗
      </el-button>
      <div class="room-title">
        <h1>{{ authorized ? task?.topic : '会诊室' }}</h1>
        <p v-if="authorized && task">{{ task.scheduledAt }} · {{ task.chiefDoctor?.name }} 主诊</p>
      </div>
      <el-tag v-if="task && authorized" :type="ended ? 'info' : 'primary'" effect="plain" round>
        {{ taskLabel(task.taskStatus) }}
      </el-tag>
    </header>

    <div v-if="!authorized" class="mb-panel room-error">
      <h2>无权进入该会诊室</h2>
      <p>只能进入发送给当前患者的会诊任务。</p>
      <el-button type="primary" plain @click="router.push('/my-treatment?tab=mdt')">返回我的诊疗</el-button>
    </div>

    <div v-else-if="!['accepted', 'joined'].includes(task.participation)" class="mb-panel room-error">
      <h2>尚未接受会诊邀请</h2>
      <p>请先在我的诊疗中接受邀请并确认收费方案后再进入会诊室。</p>
      <el-button type="primary" plain @click="router.push('/my-treatment?tab=mdt')">返回我的诊疗</el-button>
    </div>

    <div v-else-if="!task.feeConfirmedAt" class="mb-panel room-error">
      <h2>尚未确认收费方案</h2>
      <p>
        本次会诊收费固定为 ¥{{ MDT_FEE_AMOUNT.toFixed(2) }}，
        请先在我的诊疗中确认收费方案后再进入会诊室。
      </p>
      <el-button type="primary" plain @click="router.push('/my-treatment?tab=mdt')">返回我的诊疗</el-button>
    </div>

    <div v-else class="room-layout">
      <aside class="mb-panel room-info">
        <h2>会诊信息</h2>
        <div class="info-row">
          <span>会诊主题</span>
          <strong>{{ task.topic }}</strong>
        </div>
        <div class="info-row">
          <span>主诊医生</span>
          <strong>{{ task.chiefDoctor?.name }} · {{ task.chiefDoctor?.department }}</strong>
        </div>
        <div class="info-row">
          <span>会诊时间</span>
          <strong>{{ task.scheduledAt }}</strong>
        </div>
        <div class="info-row">
          <span>会诊状态</span>
          <strong>{{ taskLabel(task.taskStatus) }}</strong>
        </div>
        <div class="info-row">
          <span>我的参与状态</span>
          <strong>{{ participationLabel(task.participation) }}</strong>
        </div>
        <div class="info-row">
          <span>收费方案</span>
          <strong>
            ¥{{ MDT_FEE_AMOUNT.toFixed(2) }}
            <el-tag
              :type="task.feeConfirmedAt ? 'success' : 'warning'"
              size="small"
              effect="plain"
              round
            >
              {{ task.feeConfirmedAt ? '已确认' : '待确认' }}
            </el-tag>
          </strong>
        </div>
        <div class="info-block">
          <span>会诊原因</span>
          <p>{{ task.reason }}</p>
        </div>
        <div class="info-block">
          <span>参与医生</span>
          <div class="tag-row">
            <el-tag v-for="doctor in task.doctors" :key="doctor.id" size="small" effect="plain" round>
              {{ doctor.name }} · {{ doctor.department }}
            </el-tag>
          </div>
        </div>
      </aside>

      <section class="mb-panel room-video">
        <header class="video-head">
          <h2>视频会诊</h2>
          <span class="mock-label">模拟画面 · 非真实音视频</span>
        </header>

        <div class="video-grid">
          <div
            v-for="(doctor, index) in task.doctors"
            :key="doctor.id"
            class="video-tile"
            :class="{ 'video-tile--main': index === 0 }"
          >
            <span class="video-avatar">{{ doctor.name.slice(0, 1) }}</span>
            <strong>{{ doctor.name }}</strong>
            <small>{{ doctor.title }} · {{ doctor.department }}</small>
            <span class="speaking-dot">{{ index === 0 ? '发言中' : '在线' }}</span>
          </div>
          <div class="video-tile video-tile--self">
            <span class="video-avatar">{{ authStore.user?.name?.slice(0, 1) }}</span>
            <strong>{{ authStore.user?.name }}</strong>
            <small>患者本人 · {{ cameraOn ? '摄像头开启' : '摄像头关闭' }}</small>
            <span class="speaking-dot">{{ micOn ? '麦克风开启' : '麦克风静音' }}</span>
          </div>
        </div>

        <div v-if="ended" class="ended-banner">会诊已结束，交流与音视频控制已关闭</div>

        <footer class="video-controls">
          <el-button
            circle
            :type="micOn ? 'default' : 'danger'"
            :aria-label="micOn ? '关闭麦克风' : '打开麦克风'"
            :disabled="ended"
            @click="micOn = !micOn"
          >
            <el-icon><Microphone v-if="micOn" /><Mute v-else /></el-icon>
          </el-button>
          <el-button
            circle
            :type="cameraOn ? 'default' : 'danger'"
            :aria-label="cameraOn ? '关闭摄像头' : '打开摄像头'"
            :disabled="ended"
            @click="cameraOn = !cameraOn"
          >
            <el-icon><VideoCamera v-if="cameraOn" /><VideoCameraFilled v-else /></el-icon>
          </el-button>
          <el-button class="leave-btn" type="danger" plain size="small" @click="leaveRoom">
            退出会诊
          </el-button>
        </footer>
      </section>

      <aside class="mb-panel room-chat">
        <header class="chat-head">
          <h2>会诊交流</h2>
          <el-button size="small" text type="primary" @click="supplementVisible = true">
            补充资料
          </el-button>
        </header>

        <ul ref="messagesRef" class="chat-messages">
          <li v-for="message in messages" :key="message.id" class="chat-msg">
            <span class="chat-avatar">{{ message.senderName?.slice(0, 1) }}</span>
            <div>
              <p class="chat-meta">
                {{ message.senderName }}
                <span>{{ message.senderRole === 'doctor' ? '医生' : '患者' }}</span>
                <small>{{ message.createdAt }}</small>
              </p>
              <p class="chat-text">{{ message.content }}</p>
            </div>
          </li>
          <li v-if="!messages.length" class="chat-empty">暂无公开交流消息。</li>
        </ul>

        <footer class="chat-composer">
          <textarea
            v-model="draft"
            rows="2"
            :disabled="ended"
            placeholder="向会诊医生发送消息…"
            @keydown.enter.exact.prevent="sendMessage"
          ></textarea>
          <el-button
            type="primary"
            :disabled="ended || !draft.trim()"
            @click="sendMessage"
          >
            发送
          </el-button>
        </footer>
      </aside>
    </div>

    <el-dialog v-model="supplementVisible" title="补充病情资料" width="480px" :append-to-body="false">
      <div class="supplement-form">
        <label>
          <span>症状描述</span>
          <el-input v-model="supplementForm.symptoms" type="textarea" :rows="2" maxlength="200" />
        </label>
        <label>
          <span>病情变化</span>
          <el-input v-model="supplementForm.change" type="textarea" :rows="2" maxlength="200" />
        </label>
        <div class="attachment-row">
          <el-button size="small" @click="attachmentInput?.click()">上传资料（模拟）</el-button>
          <span>{{ supplementForm.attachmentName || '未选择文件' }}</span>
          <input ref="attachmentInput" type="file" hidden @change="chooseAttachment" />
        </div>
        <p class="supplement-note">资料仅与当前会诊任务关联，本阶段为本地模拟。</p>
      </div>
      <template #footer>
        <el-button @click="supplementVisible = false">取消</el-button>
        <el-button type="primary" @click="submitSupplement">提交</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.mdt-room-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-bottom: 8px;
}

.room-head {
  display: flex;
  gap: 14px;
  align-items: center;
}

.room-back {
  flex: none;
}

.room-title {
  flex: 1;
  min-width: 0;
}

.room-title h1 {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--mb-text);
}

.room-title p {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.room-error {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-start;
  max-width: 520px;
  padding: 28px;
  margin: 40px auto;
}

.room-error h2 {
  margin: 0;
  font-size: 18px;
  color: var(--mb-text);
}

.room-error p {
  margin: 0;
  font-size: 13px;
  color: var(--mb-text-muted);
}

.room-layout {
  display: grid;
  grid-template-columns: 250px minmax(0, 1fr) 340px;
  gap: 14px;
  height: calc(100vh - 190px);
  min-height: 600px;
}

.room-info,
.room-chat {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px;
  overflow-y: auto;
}

.room-info h2,
.room-chat h2 {
  margin: 0 0 4px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.info-row {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.info-row span,
.info-block > span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.info-row strong {
  font-size: 12px;
  font-weight: 500;
  color: var(--mb-text);
}

.info-block p {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
}

.room-video {
  display: flex;
  flex-direction: column;
  padding: 14px;
  min-height: 0;
}

.video-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.video-head h2 {
  margin: 0;
  font-size: 14px;
  color: var(--mb-text);
}

.mock-label {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.video-grid {
  display: grid;
  flex: 1;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  min-height: 0;
}

.video-tile {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: center;
  justify-content: center;
  background:
    radial-gradient(circle at 50% 45%, var(--mb-accent-soft), transparent 60%),
    var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 12px;
}

.video-tile--main {
  grid-column: span 2;
}

.video-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  font-size: 16px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 50%;
}

.video-tile strong {
  font-size: 12px;
  color: var(--mb-text);
}

.video-tile small {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.speaking-dot {
  padding: 1px 8px;
  font-size: 9px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.ended-banner {
  padding: 8px 12px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--mb-text-muted);
  text-align: center;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.video-controls {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: center;
  padding-top: 10px;
}

.leave-btn {
  margin-left: 10px;
}

.room-chat {
  min-height: 0;
}

.chat-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.chat-messages {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
  padding: 0;
  margin: 0;
  overflow-y: auto;
  list-style: none;
}

.chat-msg {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}

.chat-avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  font-size: 11px;
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  border-radius: 50%;
}

.chat-meta {
  margin: 0;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.chat-meta span {
  margin-left: 4px;
  color: var(--mb-accent);
}

.chat-meta small {
  margin-left: 6px;
}

.chat-text {
  margin: 3px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.chat-empty {
  padding: 18px 0;
  font-size: 12px;
  color: var(--mb-text-muted);
  text-align: center;
}

.chat-composer {
  display: flex;
  gap: 8px;
  align-items: flex-end;
  padding-top: 10px;
  border-top: 1px solid var(--mb-border);
}

.chat-composer textarea {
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

.chat-composer textarea:disabled {
  opacity: 0.6;
}

.supplement-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.supplement-form label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
  color: var(--mb-text-secondary);
}

.attachment-row {
  display: flex;
  gap: 10px;
  align-items: center;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.supplement-note {
  margin: 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

@media (max-width: 1280px) {
  .room-layout {
    grid-template-columns: 220px minmax(0, 1fr) 300px;
  }
}

@media (max-width: 1080px) {
  .room-layout {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
  }

  .room-info {
    order: 3;
  }

  .room-video {
    min-height: 520px;
  }

  .room-chat {
    min-height: 420px;
  }
}
</style>
