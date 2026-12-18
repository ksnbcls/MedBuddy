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
import { useBillingStore } from '@/stores/billing'

const authStore = useAuthStore()
const mdtStore = useMdtStore()
const reportsStore = useReportsStore()
const billingStore = useBillingStore()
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
const feeConfirmVisible = ref(false)
const feeConfirmTask = ref(null)
const feeConfirmMode = ref('accept')
const feeConfirmChecked = ref(false)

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
  return reportsStore.getPatientReportById(consultation.reportId, patientId.value)
}

function canViewReport(consultation) {
  const report = patientReport(consultation)
  return Boolean(report && billingStore.canViewReport(report, patientId.value))
}

function canOpenReport(consultation) {
  const report = patientReport(consultation)
  return Boolean(report && ['approved', 'published'].includes(report.status))
}

function reportStatusLabel(consultation) {
  const report = patientReport(consultation)
  if (!report) return '暂无报告'
  if (!['approved', 'published'].includes(report.status)) return reportLabel(report.status)
  if (billingStore.canViewReport(report, patientId.value)) {
    return billingStore.isFreeMdtReport(report) ? '免费开放' : '已支付，已开放'
  }
  const state = billingStore.paymentStateForReport(report)
  if (state === 'pending') return '审核通过，待支付'
  if (state === 'closed') return '订单已关闭'
  if (state === 'refunded') return '已退款'
  return '待生成支付订单'
}

function reportActionLabel(consultation) {
  return canViewReport(consultation) ? '查看会诊报告' : '支付并查看报告'
}

function openReport(consultation) {
  if (!canOpenReport(consultation)) {
    ElMessage.warning('报告尚未完成审核确认，暂不可查看或支付')
    return
  }
  router.push({ path: '/reports', query: { reportId: consultation.reportId } })
}

function feeLabel(task) {
  return task?.feeType === 'paid' ? `¥${Number(task.feeAmount || 0).toFixed(2)}` : '免费'
}

function feeConfirmed(task) {
  return Boolean(task?.feeConfirmedAt)
}

function openFeeConfirm(consultation, mode = 'accept') {
  feeConfirmTask.value = consultation
  feeConfirmMode.value = mode
  feeConfirmChecked.value = false
  feeConfirmVisible.value = true
}

function acceptInvitation(consultation) {
  openFeeConfirm(consultation, 'accept')
}

function confirmFeeScheme() {
  const task = feeConfirmTask.value
  if (!task) return
  if (!feeConfirmChecked.value) {
    ElMessage.warning('请先阅读并确认本次收费方案')
    return
  }
  const ok =
    feeConfirmMode.value === 'accept'
      ? mdtStore.acceptInvitation(task.id)
      : mdtStore.confirmFee(task.taskId || task.id, patientId.value)
  if (!ok) {
    ElMessage.error('收费方案确认失败，请稍后重试')
    return
  }
  feeConfirmVisible.value = false
  if (feeConfirmMode.value === 'accept') {
    activeTab.value = 'upcoming'
    ElMessage.success('已接受会诊邀请并确认收费方案')
  } else {
    ElMessage.success('收费方案已重新确认，可继续参加会诊')
  }
}

function confirmFeeForAccepted(consultation) {
  openFeeConfirm(consultation, 'confirm')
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
  if (!feeConfirmed(consultation)) {
    ElMessage.warning('请先确认本次会诊收费方案')
    openFeeConfirm(consultation, 'confirm')
    return
  }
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
        <p class="mdt-card__text">
          <strong>收费方案：</strong>
          <el-tag :type="item.feeType === 'paid' ? 'warning' : 'success'" size="small" effect="plain" round>
            {{ feeLabel(item) }}
          </el-tag>
          <span class="fee-note">
            {{ item.feeType === 'paid' ? '接受邀请前需明确确认收费金额' : '本次会诊免费，无需支付' }}
          </span>
        </p>
        <p class="mdt-card__text"><strong>邀请留言：</strong>{{ item.inviteMessage }}</p>

        <footer class="mdt-card__actions">
          <el-button size="small" @click="openDetail(item)">查看详情</el-button>
          <el-button size="small" @click="declineInvitation(item)">拒绝</el-button>
          <el-button type="primary" size="small" @click="acceptInvitation(item)">
            确认参加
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

        <div class="mdt-card__row">
          <span>收费方案</span>
          <div class="tag-row">
            <el-tag :type="item.feeType === 'paid' ? 'warning' : 'success'" size="small" effect="plain" round>
              {{ feeLabel(item) }}
            </el-tag>
            <el-tag v-if="feeConfirmed(item)" type="success" size="small" effect="plain" round>
              已确认
            </el-tag>
            <el-tag v-else type="danger" size="small" effect="plain" round>
              待确认收费方案
            </el-tag>
          </div>
        </div>

        <footer class="mdt-card__actions">
          <el-button size="small" @click="openDetail(item)">查看详情</el-button>
          <el-button
            v-if="!feeConfirmed(item)"
            type="warning"
            size="small"
            @click="confirmFeeForAccepted(item)"
          >
            确认收费方案
          </el-button>
          <el-button
            type="primary"
            size="small"
            :disabled="item.participation === 'joined' || !feeConfirmed(item)"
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
          <span>收费方案：{{ feeLabel(item) }}</span>
          <span>报告状态：{{ reportStatusLabel(item) }}</span>
        </div>

        <footer class="mdt-card__actions">
          <el-button size="small" @click="openDetail(item)">查看详情</el-button>
          <el-button
            v-if="canOpenReport(item)"
            type="primary"
            size="small"
            @click="openReport(item)"
          >
            {{ reportActionLabel(item) }}
          </el-button>
          <el-button v-else size="small" disabled>报告未确认</el-button>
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
          <div class="info-item">
            <span>收费方案</span>
            <strong>{{ feeLabel(activeConsultation) }}</strong>
          </div>
          <div class="info-item">
            <span>收费确认</span>
            <el-tag
              :type="feeConfirmed(activeConsultation) ? 'success' : 'warning'"
              size="small"
              effect="plain"
              round
            >
              {{ feeConfirmed(activeConsultation) ? '已确认' : '待确认' }}
            </el-tag>
          </div>
        </div>

        <el-alert
          v-if="!feeConfirmed(activeConsultation)"
          type="warning"
          :closable="false"
          show-icon
          title="本次会诊收费方案尚未确认"
          :description="`本次方案为${feeLabel(activeConsultation)}，确认参加即代表接受本次收费方案，确认后需医生调整并重新发起的才能变更。`"
        />

        <el-button
          v-if="!feeConfirmed(activeConsultation) && ['invited', 'accepted'].includes(activeConsultation.participation)"
          type="primary"
          plain
          size="small"
          @click="openFeeConfirm(activeConsultation, activeConsultation.participation === 'invited' ? 'accept' : 'confirm')"
        >
          {{ activeConsultation.participation === 'invited' ? '确认参加并确认收费方案' : '确认收费方案' }}
        </el-button>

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
            :disabled="activeConsultation.participation === 'joined' || !feeConfirmed(activeConsultation)"
            @click="joinRoom(activeConsultation)"
          >
            {{ activeConsultation.participation === 'joined' ? '已进入会诊室' : '进入会诊室' }}
          </el-button>
        </section>

        <p class="drawer-note">
          患者不展示 AI 内部推理过程；MDT 报告在主治医生确认最终意见后完成审核，收费报告需支付成功后开放。
        </p>
      </div>
    </el-drawer>

    <el-dialog
      v-model="feeConfirmVisible"
      :title="feeConfirmMode === 'accept' ? '确认参加会诊并确认收费方案' : '确认本次会诊收费方案'"
      width="540px"
      :append-to-body="false"
    >
      <div v-if="feeConfirmTask" class="fee-confirm">
        <div class="fee-confirm__head">
          <h3>{{ feeConfirmTask.topic }}</h3>
          <el-tag
            :type="feeConfirmTask.feeType === 'paid' ? 'warning' : 'success'"
            effect="plain"
            round
          >
            {{ feeLabel(feeConfirmTask) }}
          </el-tag>
        </div>
        <p><span>主诊医生：</span>{{ feeConfirmTask.chiefDoctor?.name }} · {{ feeConfirmTask.chiefDoctor?.department }}</p>
        <p><span>会诊原因：</span>{{ feeConfirmTask.reason }}</p>
        <p><span>收费说明：</span>{{ feeConfirmTask.feeType === 'paid' ? '本次为收费会诊，确认后将保存收费金额快照，医生不能直接修改已确认金额。' : '本次为免费会诊，确认后无需支付。' }}</p>
        <el-alert
          v-if="feeConfirmTask.feeType === 'paid'"
          type="warning"
          :closable="false"
          show-icon
          title="确认后即接受本次收费金额"
          description="如需调整金额，医生必须取消原方案并重新向您发起确认，您再次确认后才能继续。"
        />
        <el-checkbox v-model="feeConfirmChecked">
          {{
            feeConfirmTask.feeType === 'paid'
              ? `我已阅读并确认本次会诊收费 ${feeLabel(feeConfirmTask)}，同意按此金额接受会诊`
              : '我已知晓本次会诊为免费，并确认参加/继续本次会诊'
          }}
        </el-checkbox>
      </div>
      <template #footer>
        <el-button @click="feeConfirmVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!feeConfirmChecked" @click="confirmFeeScheme">
          {{ feeConfirmMode === 'accept' ? '确认参加' : '确认收费方案' }}
        </el-button>
      </template>
    </el-dialog>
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

.fee-note {
  margin-left: 6px;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.fee-confirm {
  display: flex;
  flex-direction: column;
  gap: 12px;
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.fee-confirm p {
  margin: 0;
  line-height: 1.7;
}

.fee-confirm p span {
  font-weight: 500;
  color: var(--mb-text);
}

.fee-confirm__head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.fee-confirm__head h3 {
  margin: 0;
  font-size: 15px;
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
