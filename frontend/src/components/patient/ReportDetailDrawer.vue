<script setup>
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useReportsStore } from '@/stores/reports'
import { useBillingStore } from '@/stores/billing'
import { getDoctorById } from '@/mock/patient/doctors'
import { ORDER_STATUS_LABELS, ORDER_STATUS_TYPES } from '@/stores/billing'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  reportId: { type: String, default: '' },
  patientId: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'select-reviewer'])
const reportsStore = useReportsStore()
const billingStore = useBillingStore()
const paying = ref(false)

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const report = computed(() =>
  reportsStore.getPatientReportById(props.reportId, props.patientId),
)
const activeTask = computed(() => reportsStore.getActiveReviewTask(report.value))
const latestOrder = computed(() =>
  report.value ? billingStore.getLatestOrderForReport(report.value.reportId) : null,
)
const activeOrder = computed(() =>
  report.value ? billingStore.getActiveOrderForReport(report.value.reportId) : null,
)
const order = computed(() => activeOrder.value ?? latestOrder.value)
const canView = computed(() =>
  report.value ? billingStore.canViewReport(report.value, props.patientId) : false,
)
const payable = computed(
  () => Boolean(order.value && order.value.status === 'pending' && report.value?.status === 'approved'),
)
const canOrderAgain = computed(
  () =>
    Boolean(
      order.value &&
        ['closed', 'refunded'].includes(order.value.status) &&
        report.value?.status === 'approved',
    ),
)
const needsReviewer = computed(
  () =>
    report.value?.reportType === 'ai_consultation' &&
    ['pending_review', 'reviewing'].includes(report.value?.status),
)
const paymentState = computed(() =>
  report.value ? billingStore.paymentStateForReport(report.value) : 'not_created',
)
const paymentLabel = computed(() => {
  if (paymentState.value === 'free') return '免费 MDT 报告'
  if (paymentState.value === 'not_created') return '尚未生成订单'
  return ORDER_STATUS_LABELS[paymentState.value] ?? paymentState.value
})
const paymentType = computed(() =>
  paymentState.value === 'free'
    ? 'success'
    : paymentState.value === 'paid'
      ? 'success'
      : paymentState.value === 'pending'
        ? 'warning'
        : paymentState.value === 'refunded'
          ? 'danger'
          : 'info',
)
const amountText = computed(() => {
  if (paymentState.value === 'free') return '免费'
  const amount =
    order.value?.amount ??
    (report.value?.reportType === 'ai_consultation'
      ? billingStore.aiReportPrice
      : Number(report.value?.feeAmount ?? 0))
  return `¥${Number(amount || 0).toFixed(2)}`
})
const reviewer = computed(() => {
  const doctorId = report.value?.reviewerId || report.value?.preferredReviewerId
  return doctorId ? getDoctorById(doctorId) : null
})
const relationPending = computed(
  () =>
    Boolean(report.value?.preferredReviewerId) &&
    !report.value?.reviewerId &&
    !activeTask.value,
)

const statusMeta = {
  pending_review: { label: '待审核', type: 'warning' },
  reviewing: { label: '审核中', type: 'primary' },
  approved: { label: '审核通过', type: 'success' },
  returned: { label: '已退回修改', type: 'danger' },
  published: { label: '已开放', type: 'success' },
}

const taskStatusLabels = {
  pending_accept: '等待医生接受审核任务',
  accepted: '医生已接受，正在审核',
  rejected: '医生已拒绝，请重新选择',
  completed: '审核任务已完成',
  cancelled: '审核任务已取消',
}

function typeLabel(type) {
  return type === 'ai_consultation' ? 'AI 问诊报告' : 'MDT 会诊报告'
}

function statusLabel(status) {
  return statusMeta[status]?.label ?? status
}

function statusType(status) {
  return statusMeta[status]?.type ?? 'info'
}

function openReviewerDialog() {
  emit('select-reviewer', report.value?.reportId)
}

function ensureCurrentOrder(forceNew = false) {
  if (!report.value) return null
  let current = activeOrder.value
  if (current) return current
  current = billingStore.ensureOrderForReport(report.value, { forceNew })
  if (current) {
    report.value.paymentOrderId = current.id
  }
  return current
}

async function pay() {
  if (!report.value) return
  const current = ensureCurrentOrder(false)
  if (!current) {
    ElMessage.warning('当前订单不可支付，请稍后重试')
    return
  }
  try {
    await ElMessageBox.confirm(
      `本次需支付 ${amountText.value}，支付成功后可查看完整报告。退款不会删除报告和历史订单。`,
      '模拟支付',
      {
        confirmButtonText: '确认支付',
        cancelButtonText: '取消',
        type: 'info',
      },
    )
  } catch {
    return
  }
  paying.value = true
  const paid = billingStore.payOrder(current.id)
  paying.value = false
  if (!paid) {
    ElMessage.error('支付失败，订单状态已变化')
    return
  }
  reportsStore.markReportAccessGranted(report.value.reportId, paid.paidAt, {
    actorName: '患者',
    role: '患者',
    comment: 'AI/MDT 报告支付成功，开放完整内容',
  })
  ElMessage.success('支付成功，完整报告已开放')
}

function createNewOrder() {
  if (!report.value) return
  const newOrder = ensureCurrentOrder(true)
  if (!newOrder) {
    ElMessage.warning('当前报告不满足重新下单条件')
    return
  }
  ElMessage.success('已重新生成待支付订单')
}
</script>

<template>
  <el-drawer v-model="visible" class="patient-report-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="report" class="drawer-head">
        <div>
          <h2>{{ report.title }}</h2>
          <span>{{ report.reportId }} · {{ typeLabel(report.reportType) }}</span>
        </div>
        <el-tag :type="canView ? 'success' : statusType(report.status)" effect="plain" round>
          {{ canView ? '可查看完整报告' : statusLabel(report.status) }}
        </el-tag>
      </div>
      <div v-else class="drawer-head">
        <h2>报告详情</h2>
      </div>
    </template>

    <div v-if="report" class="drawer-body">
      <div class="info-grid">
        <div class="info-item">
          <span>报告类型</span>
          <strong>{{ typeLabel(report.reportType) }}</strong>
        </div>
        <div class="info-item">
          <span>审核状态</span>
          <el-tag :type="statusType(report.status)" size="small" effect="plain" round>
            {{ statusLabel(report.status) }}
          </el-tag>
        </div>
        <div class="info-item">
          <span>支付状态</span>
          <el-tag :type="paymentType" size="small" effect="plain" round>
            {{ paymentLabel }}
          </el-tag>
        </div>
        <div class="info-item">
          <span>报告费用</span>
          <strong>{{ amountText }}</strong>
        </div>
        <div class="info-item">
          <span>审核医生</span>
          <strong>{{ reviewer ? `${reviewer.name} · ${reviewer.department}` : '待选择' }}</strong>
        </div>
        <div class="info-item">
          <span>当前版本</span>
          <strong>v{{ report.version }}</strong>
        </div>
        <div class="info-item">
          <span>创建时间</span>
          <strong>{{ report.createdAt }}</strong>
        </div>
        <div class="info-item">
          <span>开放时间</span>
          <strong>{{ report.publishedAt || '—' }}</strong>
        </div>
      </div>

      <el-alert
        v-if="!canView"
        type="warning"
        :closable="false"
        show-icon
        :title="
          report.status === 'returned'
            ? '报告已退回修改'
            : report.status === 'approved'
              ? '报告审核已通过，完成支付后开放完整内容'
              : '报告尚未完成审核与开放条件'
        "
        :description="
          report.status === 'returned'
            ? report.returnReason || '医生已退回报告，修改后重新提交审核。退回阶段不需要支付。'
            : paymentState === 'paid'
              ? '支付已完成，但报告仍需审核通过后才能查看。'
              : '当前可查看基本信息；完整报告内容在审核通过并满足支付/免费条件后开放。'
        "
      />

      <el-alert
        v-if="relationPending"
        type="info"
        :closable="false"
        show-icon
        title="已选择审核医生，等待建立医患关联"
        :description="`${reviewer?.name || '所选医生'} 接受关联申请后，系统才会生成正式审核任务；推荐不等于自动建立医患关系。`"
      />

      <el-alert
        v-if="report.reportType === 'ai_consultation' && activeTask"
        type="info"
        :closable="false"
        show-icon
        :title="taskStatusLabels[activeTask.status] ?? activeTask.status"
        :description="`审核医生：${getDoctorById(activeTask.doctorId)?.name || activeTask.doctorId}`"
      />

      <el-alert
        v-if="report.reportType === 'ai_consultation' && report.status === 'returned'"
        type="danger"
        :closable="false"
        show-icon
        title="等待医生修改后重新提交"
        :description="report.returnReason || '报告被退回，不需要支付，修改后重新进入审核。'"
      />

      <section v-if="order" class="order-box">
        <div class="order-head">
          <h3>支付订单</h3>
          <el-tag :type="ORDER_STATUS_TYPES[order.status] ?? 'info'" size="small" effect="plain" round>
            {{ ORDER_STATUS_LABELS[order.status] ?? order.status }}
          </el-tag>
        </div>
        <div class="order-grid">
          <span>订单编号</span><strong>{{ order.orderNo }}</strong>
          <span>订单金额</span><strong>¥{{ Number(order.amount).toFixed(2) }}</strong>
          <span>金额快照</span><strong>下单后金额固定，不随平台调价变化</strong>
          <span>创建时间</span><strong>{{ order.createdAt }}</strong>
          <span v-if="order.paidAt">支付时间</span><strong v-if="order.paidAt">{{ order.paidAt }}</strong>
        </div>
      </section>

      <section v-if="!canView" class="access-guide">
        <h3>如何查看完整报告</h3>
        <ol>
          <li>AI 问诊报告需要先选择审核医生并完成审核；没有关联医生时先发起医患关联申请。</li>
          <li>医生审核通过后，系统生成支付订单。</li>
          <li>患者支付成功后才开放完整报告；退款不会删除报告和历史订单。</li>
          <li>MDT 免费报告在主治医生确认后直接开放；收费 MDT 报告支付成功后开放。</li>
        </ol>
      </section>

      <template v-if="canView">
        <section class="content-block">
          <h3>报告摘要</h3>
          <p>{{ report.content.summary }}</p>
        </section>

        <section v-for="section in report.content.sections" :key="section.key">
          <h3>{{ section.title }}</h3>
          <ul>
            <li v-for="item in section.items" :key="item">{{ item }}</li>
          </ul>
        </section>

        <section v-if="report.content.advice.length">
          <h3>医生建议</h3>
          <ul>
            <li v-for="item in report.content.advice" :key="item">{{ item }}</li>
          </ul>
        </section>

        <section>
          <h3>结论</h3>
          <p class="content-text">{{ report.content.conclusion }}</p>
        </section>

        <section v-if="report.content.followUp.length">
          <h3>随访计划</h3>
          <ul>
            <li v-for="item in report.content.followUp" :key="item">{{ item }}</li>
          </ul>
        </section>

        <section v-if="report.reviewComment">
          <h3>医生审核意见</h3>
          <p class="content-text">{{ report.reviewComment }}</p>
        </section>
      </template>

      <section v-if="needsReviewer" class="drawer-action">
        <el-button type="primary" plain @click="openReviewerDialog">
          {{ activeTask || relationPending ? '更换审核医生' : '选择审核医生' }}
        </el-button>
      </section>

      <div v-if="payable" class="pay-action">
        <div>
          <span>待支付金额</span>
          <strong>{{ amountText }}</strong>
        </div>
        <el-button type="primary" :loading="paying" @click="pay">模拟支付并解锁</el-button>
      </div>

      <div v-if="canOrderAgain" class="pay-action">
        <div>
          <span>订单状态</span>
          <strong>{{ paymentLabel }}</strong>
        </div>
        <el-button type="primary" plain @click="createNewOrder">重新生成订单</el-button>
      </div>

      <p class="drawer-note">
        审核状态、支付状态与患者访问权限独立管理。前端隐藏不替代后端权限校验；所有报告数据均为演示数据。
      </p>
    </div>

    <div v-else class="report-unavailable">
      <p>该报告不存在，或不属于当前患者，暂不可查看。</p>
      <el-button type="primary" plain @click="visible = false">返回报告列表</el-button>
    </div>
  </el-drawer>
</template>

<style scoped>
.drawer-head { display: flex; gap: 12px; align-items: center; justify-content: space-between; }
.drawer-head h2 { margin: 0; font-size: 17px; font-weight: 600; color: var(--mb-text); }
.drawer-head span { display: block; margin-top: 4px; font-size: 12px; color: var(--mb-text-muted); }
.drawer-body { display: flex; flex-direction: column; gap: 16px; }
.info-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 24px; }
.info-item { display: flex; flex-direction: column; gap: 4px; align-items: flex-start; }
.info-item span { font-size: 12px; color: var(--mb-text-muted); }
.info-item strong { font-size: 13px; font-weight: 500; color: var(--mb-text); }
h3 { margin: 0 0 8px; font-size: 14px; font-weight: 600; color: var(--mb-text); }
p, ul { margin: 0; font-size: 13px; line-height: 1.8; color: var(--mb-text-secondary); }
ul { padding-left: 18px; }
.content-block { padding: 12px 14px; background-color: var(--mb-surface-muted); border-radius: var(--mb-radius-control); }
.content-text { white-space: pre-wrap; }
.order-box { padding: 12px 14px; background-color: var(--mb-surface-muted); border: 1px solid var(--mb-border); border-radius: var(--mb-radius-control); }
.order-head { display: flex; align-items: center; justify-content: space-between; }
.order-grid { display: grid; grid-template-columns: 90px minmax(0, 1fr); gap: 6px 10px; margin-top: 8px; font-size: 12px; }
.order-grid span { color: var(--mb-text-muted); }
.order-grid strong { font-weight: 500; color: var(--mb-text-secondary); }
.access-guide { padding: 12px 14px; background-color: var(--mb-surface-muted); border-radius: var(--mb-radius-control); }
.access-guide ol { margin: 0; padding-left: 18px; font-size: 12px; line-height: 1.8; color: var(--mb-text-secondary); }
.drawer-action { display: flex; justify-content: flex-end; }
.pay-action { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 14px 16px; background-color: var(--mb-accent-soft); border-radius: var(--mb-radius-control); }
.pay-action div { display: flex; flex-direction: column; gap: 4px; }
.pay-action span { font-size: 12px; color: var(--mb-text-muted); }
.pay-action strong { font-size: 18px; color: var(--accent); }
.drawer-note { padding-top: 12px; font-size: 12px; color: var(--mb-text-muted); border-top: 1px solid var(--mb-border); }
.report-unavailable { display: flex; flex-direction: column; gap: 12px; align-items: flex-start; padding: 24px 0; font-size: 13px; color: var(--mb-text-muted); }
@media (max-width: 640px) { .info-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
