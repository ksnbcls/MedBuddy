<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import {
  participationLabels,
  participationTypes,
  taskStatusLabels,
  taskStatusTypes,
} from '@/mock/patient/mdtCenter'
import { useAuthStore } from '@/stores/auth'
import { useMdtStore } from '@/stores/mdt'
import { useReportsStore } from '@/stores/reports'

const authStore = useAuthStore()
const mdtStore = useMdtStore()
const reportsStore = useReportsStore()
const router = useRouter()
const patientId = computed(() => authStore.user?.patientId)

const reportStatusLabels = {
  pending_review: '报告审核中',
  reviewing: '医生正在审核',
  returned: '报告正在修改',
  approved: '审核通过，待签发',
  published: '已签发',
}

const activeTab = ref('invitations')
const drawerVisible = ref(false)
const activeConsultation = ref(null)

const invitations = computed(() => mdtStore.getInvitations(patientId.value))
const upcoming = computed(() => mdtStore.getUpcoming(patientId.value))
const history = computed(() => mdtStore.getHistory(patientId.value))

const tabs = computed(() => [
  { key: 'invitations', label: '会诊邀请', count: invitations.value.length },
  { key: 'upcoming', label: '待参加会诊', count: upcoming.value.length },
  { key: 'history', label: '我的会诊', count: history.value.length },
])

function openDetail(consultation) {
  activeConsultation.value = consultation
  drawerVisible.value = true
}

function taskLabel(status) {
  return taskStatusLabels[status] ?? status
}

function taskType(status) {
  return taskStatusTypes[status] ?? 'info'
}

function participationLabel(status) {
  return participationLabels[status] ?? status
}

function participationType(status) {
  return participationTypes[status] ?? 'info'
}

function reportLabel(status) {
  return reportStatusLabels[status] ?? status
}

function patientReport(consultation) {
  if (!consultation.reportId) return null
  return reportsStore.getPatientReportStatus(consultation.reportId, patientId.value)
}

function canViewReport(consultation) {
  return patientReport(consultation)?.status === 'published'
}

function reportStatusLabel(consultation) {
  const report = patientReport(consultation)
  return report ? reportLabel(report.status) : '暂无已签发报告'
}

function openReport(consultation) {
  if (!canViewReport(consultation)) {
    ElMessage.warning('报告尚未正式签发，暂不可查看')
    return
  }
  router.push({ path: '/reports', query: { reportId: consultation.reportId } })
}

async function acceptInvitation(consultation) {
  try {
    await ElMessageBox.confirm(
      `接受后「${consultation.topic}」将加入待参加会诊，请按时参加。`,
      '接受会诊邀请',
      {
        confirmButtonText: '接受邀请',
        cancelButtonText: '再想想',
        type: 'info',
      },
    )
  } catch {
    return
  }

  if (mdtStore.acceptInvitation(consultation.id)) {
    ElMessage.success('已接受会诊邀请')
    activeTab.value = 'upcoming'
  }
}

async function declineInvitation(consultation) {
  try {
    const result = await ElMessageBox.prompt(
      '请填写拒绝原因，便于医生了解情况。',
      '拒绝会诊邀请',
      {
        confirmButtonText: '确认拒绝',
        cancelButtonText: '取消',
        inputPlaceholder: '例如：时间冲突，无法参加',
      },
    )
    if (mdtStore.declineInvitation(consultation.id, result.value?.trim() || '')) {
      ElMessage.success('已拒绝会诊邀请')
    }
  } catch {
    // 用户取消
  }
}

function joinRoom(consultation) {
  if (mdtStore.joinRoom(consultation.id)) {
    ElMessage.success('已进入会诊室（模拟入口）')
    router.push(`/mdt-room/${consultation.taskId || consultation.id}`)
  }
}
</script>

<template>
  <section class="patient-mdt mb-page">
    <PageHeader title="会诊中心" description="查看会诊邀请、待参加会诊与历史会诊记录">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <div class="mdt-tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="mdt-tab"
        :class="{ 'mdt-tab--active': activeTab === tab.key }"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
        <span v-if="tab.count" class="mdt-tab__count">{{ tab.count }}</span>
      </button>
    </div>

    <div v-if="activeTab === 'invitations'" class="mdt-list">
      <article v-for="item in invitations" :key="item.id" class="mdt-card mb-panel">
        <header class="mdt-card__head">
          <div>
            <h3>{{ item.topic }}</h3>
            <p>{{ item.scheduledAt }} · 主诊医生 {{ item.chiefDoctor?.name }}</p>
          </div>
          <el-tag :type="participationType(item.participation)" size="small" effect="plain" round>
            {{ participationLabel(item.participation) }}
          </el-tag>
        </header>

        <div class="mdt-card__row">
          <span>参与医生</span>
          <div class="tag-row">
            <el-tag
              v-for="doctor in item.doctors"
              :key="doctor.id"
              size="small"
              effect="plain"
              round
            >
              {{ doctor.name }} · {{ doctor.department }}
            </el-tag>
          </div>
        </div>
        <p class="mdt-card__text"><strong>会诊原因：</strong>{{ item.reason }}</p>
        <p class="mdt-card__text"><strong>邀请留言：</strong>{{ item.inviteMessage }}</p>

        <footer class="mdt-card__actions">
          <el-button size="small" @click="openDetail(item)">查看详情</el-button>
          <el-button size="small" @click="declineInvitation(item)">拒绝</el-button>
          <el-button type="primary" size="small" @click="acceptInvitation(item)">
            接受邀请
          </el-button>
        </footer>
      </article>

      <section v-if="!invitations.length" class="mb-panel empty-panel">
        <p class="empty-panel__title">暂无会诊邀请</p>
        <p class="empty-panel__desc">医生邀请您参加多学科会诊后，会显示在这里。</p>
      </section>
    </div>

    <div v-else-if="activeTab === 'upcoming'" class="mdt-list">
      <article v-for="item in upcoming" :key="item.id" class="mdt-card mb-panel">
        <header class="mdt-card__head">
          <div>
            <h3>{{ item.topic }}</h3>
            <p>{{ item.scheduledAt }} · 主诊医生 {{ item.chiefDoctor?.name }}</p>
          </div>
          <div class="mdt-card__tags">
            <el-tag :type="taskType(item.status)" size="small" effect="plain" round>
              {{ taskLabel(item.status) }}
            </el-tag>
            <el-tag :type="participationType(item.participation)" size="small" effect="plain" round>
              {{ participationLabel(item.participation) }}
            </el-tag>
          </div>
        </header>

        <div class="mdt-card__row">
          <span>参与医生</span>
          <div class="tag-row">
            <el-tag
              v-for="doctor in item.doctors"
              :key="doctor.id"
              size="small"
              effect="plain"
              round
            >
              {{ doctor.name }} · {{ doctor.department }}
            </el-tag>
          </div>
        </div>

        <footer class="mdt-card__actions">
          <el-button size="small" @click="openDetail(item)">查看详情</el-button>
          <el-button
            type="primary"
            size="small"
            :disabled="item.participation === 'joined'"
            @click="joinRoom(item)"
          >
            {{ item.participation === 'joined' ? '已进入会诊室' : '进入会诊室' }}
          </el-button>
        </footer>
      </article>

      <section v-if="!upcoming.length" class="mb-panel empty-panel">
        <p class="empty-panel__title">暂无待参加会诊</p>
        <p class="empty-panel__desc">接受会诊邀请后，可以在这里查看安排并进入会诊室。</p>
        <el-button v-if="invitations.length" type="primary" plain @click="activeTab = 'invitations'">
          查看会诊邀请
        </el-button>
      </section>
    </div>

    <div v-else class="mdt-list">
      <article v-for="item in history" :key="item.id" class="mdt-card mb-panel">
        <header class="mdt-card__head">
          <div>
            <h3>{{ item.topic }}</h3>
            <p>{{ item.scheduledAt }} · 主诊医生 {{ item.chiefDoctor?.name }}</p>
          </div>
          <el-tag :type="taskType(item.status)" size="small" effect="plain" round>
            {{ taskLabel(item.status) }}
          </el-tag>
        </header>

        <div class="mdt-card__row">
          <span>参与医生</span>
          <div class="tag-row">
            <el-tag
              v-for="doctor in item.doctors"
              :key="doctor.id"
              size="small"
              effect="plain"
              round
            >
              {{ doctor.name }} · {{ doctor.department }}
            </el-tag>
          </div>
        </div>

        <div class="mdt-card__meta">
          <span>患者参与：{{ participationLabel(item.participation) }}</span>
          <span>报告状态：{{ reportStatusLabel(item) }}</span>
        </div>

        <footer class="mdt-card__actions">
          <el-button size="small" @click="openDetail(item)">查看详情</el-button>
          <el-button
            v-if="canViewReport(item)"
            type="primary"
            size="small"
            @click="openReport(item)"
          >
            查看会诊报告
          </el-button>
          <el-button v-else size="small" disabled>报告未签发</el-button>
        </footer>
      </article>

      <section v-if="!history.length" class="mb-panel empty-panel">
        <p class="empty-panel__title">暂无历史会诊</p>
        <p class="empty-panel__desc">已结束的会诊记录会显示在这里。</p>
      </section>
    </div>

    <el-drawer v-model="drawerVisible" class="mdt-detail-drawer" size="620px" :append-to-body="false">
      <template #header>
        <div v-if="activeConsultation" class="drawer-head">
          <div>
            <h2 class="drawer-title">{{ activeConsultation.topic }}</h2>
            <span class="drawer-meta">{{ activeConsultation.taskId }}</span>
          </div>
          <el-tag :type="taskType(activeConsultation.status)" size="small" effect="plain" round>
            {{ taskLabel(activeConsultation.status) }}
          </el-tag>
        </div>
      </template>

      <div v-if="activeConsultation" class="drawer-body">
        <div class="info-grid">
          <div class="info-item">
            <span>会诊时间</span>
            <strong>{{ activeConsultation.scheduledAt }}</strong>
          </div>
          <div class="info-item">
            <span>主诊医生</span>
            <strong>
              {{ activeConsultation.chiefDoctor?.name }} ·
              {{ activeConsultation.chiefDoctor?.department }}
            </strong>
          </div>
          <div class="info-item">
            <span>患者参与状态</span>
            <el-tag
              :type="participationType(activeConsultation.participation)"
              size="small"
              effect="plain"
              round
            >
              {{ participationLabel(activeConsultation.participation) }}
            </el-tag>
          </div>
          <div class="info-item">
            <span>报告状态</span>
            <strong>{{ reportStatusLabel(activeConsultation) }}</strong>
          </div>
        </div>

        <section>
          <h3>参与医生</h3>
          <div class="tag-row">
            <el-tag
              v-for="doctor in activeConsultation.doctors"
              :key="doctor.id"
              size="small"
              effect="plain"
              round
            >
              {{ doctor.name }} · {{ doctor.department }}
            </el-tag>
          </div>
        </section>

        <section>
          <h3>会诊原因</h3>
          <p class="detail-text">{{ activeConsultation.reason }}</p>
        </section>

        <section v-if="activeConsultation.inviteMessage">
          <h3>邀请留言</h3>
          <p class="detail-text">{{ activeConsultation.inviteMessage }}</p>
        </section>

        <section v-if="activeConsultation.declineReason">
          <h3>拒绝原因</h3>
          <p class="detail-text">{{ activeConsultation.declineReason }}</p>
        </section>

        <section
          v-if="['scheduled', 'in_progress'].includes(activeConsultation.status)"
          class="room-note"
        >
          <h3>会诊室</h3>
          <p class="detail-text">
            本阶段为会诊室入口预留：后续将支持观看医生视频、听取讨论、麦克风交流、文字消息与补充病情资料，当前不包含真实音视频通信。
          </p>
          <el-button
            type="primary"
            plain
            size="small"
            :disabled="activeConsultation.participation === 'joined'"
            @click="joinRoom(activeConsultation)"
          >
            {{ activeConsultation.participation === 'joined' ? '已进入会诊室' : '进入会诊室' }}
          </el-button>
        </section>

        <p class="drawer-note">
          患者不展示 AI 内部推理过程；会诊报告仅在医生审核签发后开放。
        </p>
      </div>
    </el-drawer>
  </section>
</template>

<style scoped>
.patient-mdt {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}

.mdt-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 5px;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.mdt-tab {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 7px 14px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: transparent;
  border-radius: 6px;
}

.mdt-tab:hover {
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
}

.mdt-tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.mdt-tab__count {
  min-width: 16px;
  padding: 0 4px;
  font-size: 10px;
  line-height: 16px;
  color: var(--mb-text-muted);
  text-align: center;
  background-color: var(--mb-surface-muted);
  border-radius: 999px;
}

.mdt-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(420px, 1fr));
  gap: 16px;
}

.mdt-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 18px 20px;
}

.mdt-card__head {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  justify-content: space-between;
}

.mdt-card__head h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.mdt-card__head p {
  margin: 5px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-card__tags {
  display: flex;
  gap: 6px;
  align-items: center;
}

.mdt-card__row {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.mdt-card__row > span {
  flex: none;
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.mdt-card__text {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.mdt-card__text strong {
  font-weight: 500;
  color: var(--mb-text);
}

.mdt-card__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  padding-top: 8px;
  font-size: 11px;
  color: var(--mb-text-muted);
  border-top: 1px dashed var(--mb-border);
}

.mdt-card__actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  margin-top: auto;
}

.empty-panel {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: center;
  padding: 42px 20px;
  text-align: center;
}

.empty-panel__title {
  margin: 0;
  font-size: 14px;
  font-weight: 500;
  color: var(--mb-text-secondary);
}

.empty-panel__desc {
  margin: 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.drawer-title {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-meta {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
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

.info-item span {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.info-item strong {
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

h3 {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.detail-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.room-note {
  padding: 14px 16px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.room-note .el-button {
  margin-top: 10px;
}

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}

@media (max-width: 1080px) {
  .mdt-list {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
