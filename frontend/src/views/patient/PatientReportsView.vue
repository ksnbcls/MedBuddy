<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import ReportDetailDrawer from '@/components/patient/ReportDetailDrawer.vue'
import ReportReviewerDialog from '@/components/patient/ReportReviewerDialog.vue'
import { useAuthStore } from '@/stores/auth'
import { useReportsStore } from '@/stores/reports'
import { useBillingStore, ORDER_STATUS_TYPES } from '@/stores/billing'
import { useMdtStore } from '@/stores/mdt'
import { getDoctorById } from '@/mock/patient/doctors'

const route = useRoute()
const authStore = useAuthStore()
const reportsStore = useReportsStore()
const billingStore = useBillingStore()
const mdtStore = useMdtStore()
const patientId = computed(() => authStore.user?.patientId)

const keyword = ref('')
const typeFilter = ref('')
const statusFilter = ref('')
const currentPage = ref(1)
const pageSize = 4
const drawerVisible = ref(false)
const activeReportId = ref('')
const reviewerVisible = ref(false)
const reviewerReportId = ref('')

const typeOptions = [
  { value: 'ai_consultation', label: 'AI 问诊报告' },
  { value: 'mdt_consultation', label: 'MDT 会诊报告' },
]

const statusMeta = {
  pending_review: { label: '待审核', type: 'warning' },
  reviewing: { label: '医生审核中', type: 'primary' },
  returned: { label: '已退回修改', type: 'danger' },
  approved: { label: '审核通过', type: 'success' },
  published: { label: '已开放', type: 'info' },
}

const statusOptions = Object.entries(statusMeta).map(([value, item]) => ({
  value,
  label: item.label,
}))

const taskLabels = {
  pending_accept: '待医生接受审核任务',
  accepted: '医生审核中',
  rejected: '医生已拒绝',
  completed: '审核已完成',
  cancelled: '任务已取消',
}

const allReports = computed(() =>
  reportsStore.getPatientReportSummaries(patientId.value).map((summary) => {
    const report = reportsStore.getReportById(summary.reportId)
    const activeTask = reportsStore.getActiveReviewTask(report)
    const order = billingStore.getLatestOrderForReport(summary.reportId)
    const canView = billingStore.canViewReport(report, patientId.value)
    const paymentState = billingStore.paymentStateForReport(report)
    const relationPending = Boolean(summary.preferredReviewerId && !activeTask && !summary.reviewerId)
    const mdtTask =
      summary.reportType === 'mdt_consultation'
        ? mdtStore.getTask(summary.sourceId)
        : null
    const reportTime =
      summary.reportType === 'ai_consultation'
        ? summary.consultationStartedAt || summary.createdAt
        : mdtTask?.scheduledAt ||
          mdtTask?.startedAt ||
          summary.mdtConsultationTime ||
          summary.createdAt
    return {
      ...summary,
      report,
      activeTask,
      order,
      canView,
      relationPending,
      paymentState,
      paymentLabel: billingStore.paymentLabelForReport(report),
      amount: billingStore.amountForReport(report),
      reportTimeLabel:
        summary.reportType === 'ai_consultation' ? '问诊开始时间' : '会诊时间',
      reportTime: reportTime || '—',
      reviewerName: summary.reviewerId
        ? getDoctorById(summary.reviewerId)?.name ?? summary.reviewerId
        : '待选择',
      taskLabel: activeTask
        ? taskLabels[activeTask.status] ?? activeTask.status
        : relationPending
          ? '等待医生接受医患关联'
          : '',
    }
  }),
)

const filteredReports = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return allReports.value.filter((report) => {
    const matchesKeyword =
      !kw ||
      report.title.toLowerCase().includes(kw) ||
      report.reportId.toLowerCase().includes(kw) ||
      report.department.toLowerCase().includes(kw)
    const matchesType = !typeFilter.value || report.reportType === typeFilter.value
    const matchesStatus = !statusFilter.value || report.status === statusFilter.value
    return matchesKeyword && matchesType && matchesStatus
  })
})

const paginatedReports = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredReports.value.slice(start, start + pageSize)
})

watch([keyword, typeFilter, statusFilter], () => {
  currentPage.value = 1
})

watch(filteredReports, (list) => {
  const maxPage = Math.max(1, Math.ceil(list.length / pageSize))
  if (currentPage.value > maxPage) currentPage.value = maxPage
})

const stats = computed(() => {
  const total = allReports.value.length
  const unlocked = allReports.value.filter((item) => item.canView).length
  const processing = total - unlocked
  return [
    {
      key: 'total',
      label: '报告总数',
      value: total,
      unit: '份',
      trend: 'AI 问诊与 MDT 会诊报告',
      icon: 'Document',
      tone: 'slate',
    },
    {
      key: 'processing',
      label: '待处理',
      value: processing,
      unit: '份',
      trend: '审核、关联或支付中',
      icon: 'Clock',
      tone: 'amber',
    },
    {
      key: 'unlocked',
      label: '可查看',
      value: unlocked,
      unit: '份',
      trend: '已审核且完成支付',
      icon: 'CircleCheck',
      tone: 'teal',
    },
  ]
})

function typeLabel(type) {
  return type === 'ai_consultation' ? 'AI 问诊报告' : 'MDT 会诊报告'
}

function statusLabel(status) {
  return statusMeta[status]?.label ?? status
}

function statusType(status) {
  return statusMeta[status]?.type ?? 'info'
}

function paymentType(state) {
  if (state === 'not_created') return 'info'
  return ORDER_STATUS_TYPES[state] ?? 'info'
}

function actionLabel(report) {
  if (report.canView) return '查看报告'
  if (
    report.reportType === 'ai_consultation' &&
    ['pending_review', 'reviewing'].includes(report.status)
  ) {
    if (report.relationPending) return '查看关联进度'
    return report.activeTask ? '更换审核医生' : '选择审核医生'
  }
  if (report.status === 'approved') return '去支付'
  if (report.status === 'returned') return '查看退回原因'
  return '查看进度'
}

function openReport(report) {
  activeReportId.value = report.reportId
  drawerVisible.value = true
}

function openReviewer(report) {
  reviewerReportId.value = report.reportId
  reviewerVisible.value = true
}

function handlePrimary(report) {
  if (
    report.reportType === 'ai_consultation' &&
    ['pending_review', 'reviewing'].includes(report.status) &&
    !report.canView &&
    !report.relationPending
  ) {
    openReviewer(report)
    return
  }
  openReport(report)
}

function resetFilters() {
  keyword.value = ''
  typeFilter.value = ''
  statusFilter.value = ''
}

function openFromQuery() {
  const reportId = String(route.query.reportId ?? '')
  const selectReviewer = Boolean(route.query.selectReviewer)
  if (!reportId) return
  const report = reportsStore.getPatientReportById(reportId, patientId.value)
  if (!report) {
    drawerVisible.value = false
    activeReportId.value = ''
    ElMessage.warning('该报告不存在或不属于当前患者')
    return
  }
  activeReportId.value = reportId
  if (selectReviewer) {
    reviewerReportId.value = reportId
    reviewerVisible.value = true
  } else {
    drawerVisible.value = true
  }
}

onMounted(openFromQuery)
watch(() => [route.query.reportId, route.query.selectReviewer], openFromQuery)
</script>

<template>
  <section class="patient-reports mb-page">
    <PageHeader title="我的报告" description="查看审核进度、支付订单与最终开放的 AI 问诊和 MDT 报告">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="report-stats">
      <StatCard
        v-for="item in stats"
        :key="item.key"
        :title="item.label"
        :value="item.value"
        :unit="item.unit"
        :trend="item.trend"
        :icon="item.icon"
        :tone="item.tone"
      />
    </section>

    <section class="mb-panel panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索报告名称 / 科室 / 报告编号"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="typeFilter" class="toolbar__select" placeholder="全部类型" clearable>
          <el-option
            v-for="item in typeOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>

        <el-select v-model="statusFilter" class="toolbar__select" placeholder="全部审核状态" clearable>
          <el-option
            v-for="item in statusOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>
        <span class="toolbar__count">共 {{ filteredReports.length }} 份报告</span>
      </div>

      <el-table :data="paginatedReports" row-key="reportId" empty-text="暂无报告">
        <el-table-column label="问诊开始时间 / 会诊时间" min-width="185">
          <template #default="{ row }">
            <div class="report-time">
              <span class="report-time__label">{{ row.reportTimeLabel }}</span>
              <span>{{ row.reportTime }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="department" label="科室" min-width="140" />
        <el-table-column label="报告类型" width="120">
          <template #default="{ row }">{{ typeLabel(row.reportType) }}</template>
        </el-table-column>
        <el-table-column label="审核医生" width="110">
          <template #default="{ row }">{{ row.reviewerName }}</template>
        </el-table-column>
        <el-table-column label="审核进度" width="160">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small" effect="plain" round>
              {{ statusLabel(row.status) }}
            </el-tag>
            <p v-if="row.taskLabel" class="task-note">{{ row.taskLabel }}</p>
          </template>
        </el-table-column>
        <el-table-column label="支付状态" width="140">
          <template #default="{ row }">
            <el-tag :type="paymentType(row.paymentState)" size="small" effect="plain" round>
              {{ row.paymentLabel }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="金额" width="100">
          <template #default="{ row }">
            ¥{{ Number(row.amount || 0).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column label="创建时间" min-width="140">
          <template #default="{ row }">{{ row.createdAt }}</template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="handlePrimary(row)">
              {{ actionLabel(row) }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="filteredReports.length > pageSize" class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredReports.length"
          layout="total, prev, pager, next"
          background
        />
      </div>
    </section>

    <ReportDetailDrawer
      v-model="drawerVisible"
      :report-id="activeReportId"
      :patient-id="patientId"
      @select-reviewer="openReviewer"
    />

    <ReportReviewerDialog
      v-model="reviewerVisible"
      :report-id="reviewerReportId"
      :patient-id="patientId"
    />
  </section>
</template>

<style scoped>
.patient-reports {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}
.report-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.panel { padding: 18px 20px 20px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 16px; }
.toolbar__search { width: 250px; }
.toolbar__select { width: 155px; }
.toolbar__count { margin-left: auto; font-size: 12px; color: var(--mb-text-muted); }
.task-note { margin: 4px 0 0; font-size: 11px; color: var(--mb-text-muted); }
.report-time { display: flex; flex-direction: column; gap: 2px; }
.report-time__label { font-size: 11px; color: var(--mb-text-muted); }
.pagination { display: flex; justify-content: flex-end; margin-top: 16px; }
@media (max-width: 1080px) {
  .report-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .toolbar__count { margin-left: 0; }
}
</style>
