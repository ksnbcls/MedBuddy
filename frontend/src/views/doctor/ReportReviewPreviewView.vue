<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import ReportDetailDrawer from '@/components/doctor/ReportDetailDrawer.vue'
import { currentDoctorId } from '@/mock/doctor/mdtRooms'
import { patients } from '@/mock/doctor/patients'
import { doctors } from '@/mock/patient/doctors'
import { useAuthStore } from '@/stores/auth'
import { useReportsStore } from '@/stores/reports'

const authStore = useAuthStore()
const reportsStore = useReportsStore()
const doctorId = computed(() => authStore.user?.doctorId || currentDoctorId)
const doctorName = computed(() => authStore.user?.name || '王医生')

const patientMap = new Map(patients.map((item) => [item.id, item]))
const doctorMap = new Map(doctors.map((item) => [item.id, item]))

const activeType = ref('ai_consultation')
const statusFilter = ref('')
const keyword = ref('')
const currentPage = ref(1)
const pageSize = 8
const drawerVisible = ref(false)
const activeReportId = ref('')

const typeTabs = [
  { key: 'ai_consultation', label: 'AI 问诊报告' },
  { key: 'mdt_consultation', label: 'MDT 会诊报告' },
]

const statusOptions = [
  { value: 'pending_review', label: '待审核' },
  { value: 'reviewing', label: '审核中' },
  { value: 'approved', label: '已通过待签发' },
  { value: 'returned', label: '已退回' },
  { value: 'published', label: '已发布' },
]

const statusMeta = {
  pending_review: { label: '待审核', type: 'warning' },
  reviewing: { label: '审核中', type: 'primary' },
  approved: { label: '已通过待签发', type: 'success' },
  returned: { label: '已退回', type: 'danger' },
  published: { label: '已发布', type: 'info' },
}

const scopedReports = computed(() =>
  reportsStore
    .getAllReports()
    .filter(
      (report) =>
        report.reportType === activeType.value &&
        report.reviewerId === doctorId.value &&
        (activeType.value !== 'mdt_consultation' ||
          !['pending_review', 'reviewing'].includes(report.status)),
    ),
)

const filteredReports = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return scopedReports.value.filter((report) => {
    const patient = patientMap.get(report.patientId)
    const matchesKeyword =
      !kw ||
      report.reportId.toLowerCase().includes(kw) ||
      report.title.toLowerCase().includes(kw) ||
      report.patientId.toLowerCase().includes(kw) ||
      (patient?.name ?? '').toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || report.status === statusFilter.value
    return matchesKeyword && matchesStatus
  })
})

const pagedReports = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredReports.value.slice(start, start + pageSize)
})

watch([activeType, statusFilter, keyword], () => {
  currentPage.value = 1
})

const stats = computed(() => {
  const count = (status) => scopedReports.value.filter((item) => item.status === status).length
  return [
    {
      key: 'pending',
      label: '待审核',
      value: count('pending_review'),
      unit: '份',
      trend: '患者已选择审核医生',
      icon: 'Clock',
      tone: 'amber',
    },
    {
      key: 'reviewing',
      label: '审核中',
      value: count('reviewing'),
      unit: '份',
      trend: '正在处理的报告',
      icon: 'EditPen',
      tone: 'violet',
    },
    {
      key: 'approved',
      label: '待签发',
      value: count('approved'),
      unit: '份',
      trend: 'AI 审核通过后自动生成支付订单',
      icon: 'CircleCheck',
      tone: 'teal',
    },
    {
      key: 'published',
      label: '已发布',
      value: count('published'),
      unit: '份',
      trend: '患者可见报告',
      icon: 'Document',
      tone: 'slate',
    },
  ]
})

function patientName(patientId) {
  return patientMap.get(patientId)?.name ?? patientId
}

function reviewerName(reviewerId) {
  if (!reviewerId) return '公共队列'
  if (reviewerId === doctorId.value) return doctorName.value
  return doctorMap.get(reviewerId)?.name ?? reviewerId
}

function statusLabel(status) {
  return statusMeta[status]?.label ?? status
}

function statusType(status) {
  return statusMeta[status]?.type ?? 'info'
}

function sourceText(report) {
  return report.reportType === 'ai_consultation'
    ? `问诊记录 ${report.sourceId}`
    : `会诊任务 ${report.sourceId}`
}

function openDetail(report) {
  activeReportId.value = report.reportId
  drawerVisible.value = true
}

async function acceptTask(report) {
  try {
    await ElMessageBox.confirm(
      '接受后该报告将进入您的审核中列表，患者会在报告页看到审核进度。',
      '接受审核任务',
      { confirmButtonText: '接受任务', cancelButtonText: '取消', type: 'info' },
    )
  } catch {
    return
  }

  if (
    reportsStore.acceptReviewTask(report.reportId, doctorId.value, {
      actorName: doctorName.value,
    })
  ) {
    ElMessage.success('已接受审核任务，请查看报告详情并完成审核')
    activeReportId.value = report.reportId
    drawerVisible.value = true
  } else {
    ElMessage.error('接受失败，该任务可能已被处理')
  }
}

function activeTask(report) {
  return reportsStore.getActiveReviewTask(report)
}

function taskLabel(task) {
  if (!task) return '—'
  if (task.status === 'pending_accept') return '待接受任务'
  if (task.status === 'accepted') return '审核中'
  if (task.status === 'rejected') return '已拒绝'
  if (task.status === 'completed') return '已完成'
  if (task.status === 'cancelled') return '已取消'
  return task.status
}
</script>

<template>
  <section class="reports mb-page">
    <PageHeader title="报告审核" description="统一审核 AI 问诊报告与 MDT 会诊报告，完成签发发布">
      <template #actions>
        <el-tag type="warning" effect="plain" round>Mock 预览</el-tag>
      </template>
    </PageHeader>

    <div class="report-tabs">
      <button
        v-for="tab in typeTabs"
        :key="tab.key"
        type="button"
        class="report-tab"
        :class="{ 'report-tab--active': activeType === tab.key }"
        @click="activeType = tab.key"
      >
        {{ tab.label }}
      </button>
    </div>

    <el-alert
      v-if="activeType === 'mdt_consultation'"
      type="info"
      :closable="false"
      show-icon
      title="MDT 报告审核已合并到主治医生确认最终意见环节"
      description="新生成的 MDT 报告在主治医生确认最终综合意见时自动完成报告审核；本页仅展示已确认或历史遗留的 MDT 报告，不再提供重复审核。"
    />
    <el-alert
      v-else
      type="info"
      :closable="false"
      show-icon
      title="AI 问诊报告由患者选择审核医生"
      description="报告进入待医生接受状态后，需先接受审核任务，再通过或退回；审核通过后系统自动生成平台定价的支付订单。"
    />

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

    <section class="panel mb-panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索报告编号 / 标题 / 患者"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="statusFilter" class="toolbar__status" placeholder="全部状态" clearable>
          <el-option
            v-for="item in statusOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>

        <el-button
          text
          type="primary"
          @click="keyword = ''; statusFilter = ''"
        >
          重置
        </el-button>
        <span class="toolbar__count">共 {{ filteredReports.length }} 份报告</span>
      </div>

      <el-table :data="pagedReports" class="report-table" empty-text="当前分类下暂无报告">
        <el-table-column prop="reportId" label="报告编号" width="160" />
        <el-table-column label="报告标题" min-width="160">
          <template #default="{ row }">
            <span class="report-title">{{ row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column label="患者" width="80">
          <template #default="{ row }">{{ patientName(row.patientId) }}</template>
        </el-table-column>
        <el-table-column label="报告来源" min-width="150">
          <template #default="{ row }">{{ sourceText(row) }}</template>
        </el-table-column>
        <el-table-column label="负责审核医生" width="100">
          <template #default="{ row }">{{ reviewerName(row.reviewerId) }}</template>
        </el-table-column>
        <el-table-column prop="updatedAt" label="更新时间" width="130" />
        <el-table-column label="审核任务" width="110">
          <template #default="{ row }">
            <el-tag
              v-if="activeTask(row)"
              :type="activeTask(row).status === 'pending_accept' ? 'warning' : 'primary'"
              size="small"
              effect="plain"
              round
            >
              {{ taskLabel(activeTask(row)) }}
            </el-tag>
            <span v-else class="task-empty">—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small" effect="plain" round>
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="activeTask(row)?.status === 'pending_accept'"
              link
              type="primary"
              size="small"
              @click="acceptTask(row)"
            >
              接受任务
            </el-button>
            <el-button link type="primary" size="small" @click="openDetail(row)">
              查看详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="filteredReports.length" class="pagination">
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
      :doctor-id="doctorId"
      :doctor-name="doctorName"
    />
  </section>
</template>

<style scoped>
.reports {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}

.report-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 5px;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.report-tab {
  padding: 7px 16px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: transparent;
  border-radius: 6px;
}

.report-tab:hover {
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
}

.report-tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.report-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.panel {
  padding: 18px 20px 20px;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 14px;
}

.toolbar__search {
  width: 260px;
}

.toolbar__status {
  width: 160px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.report-title {
  font-weight: 500;
  color: var(--mb-text);
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

@media (max-width: 1320px) {
  .report-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1080px) {
  .toolbar__search {
    width: 220px;
  }

  .toolbar__count {
    margin-left: 0;
  }
}
</style>
