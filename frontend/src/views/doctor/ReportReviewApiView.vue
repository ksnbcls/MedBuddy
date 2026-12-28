<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import DoctorReportDetailDrawer from '@/components/doctor/DoctorReportDetailDrawer.vue'
import { getPendingDoctorReports } from '@/api/doctorReports'
import {
  doctorReportErrorText,
  formatDateTime,
  reportStatusLabel,
  reportStatusType,
  taskStatusLabel,
  taskStatusType,
} from '@/utils/doctorReportPresentation'

const reports = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(8)
const loading = ref(false)
const errorMessage = ref('')
const keyword = ref('')
const statusFilter = ref('')
const drawerVisible = ref(false)
const activeReportId = ref(null)
const hasLoaded = ref(false)
let listRequestId = 0

const statusOptions = [
  { value: 'pending_review', label: '待审核' },
  { value: 'reviewing', label: '审核中' },
]

const filteredReports = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return reports.value.filter((report) => {
    const matchesKeyword =
      !kw ||
      String(report.reportNo ?? '').toLowerCase().includes(kw) ||
      String(report.title ?? '').toLowerCase().includes(kw) ||
      String(report.patientName ?? '').toLowerCase().includes(kw) ||
      String(report.patientId ?? '').toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || report.reviewStatus === statusFilter.value
    return matchesKeyword && matchesStatus
  })
})

const emptyText = computed(() => {
  if (loading.value) return '正在加载待审核报告…'
  if (errorMessage.value) return '加载失败'
  if (!reports.value.length) return '暂无待审核报告'
  return '当前页筛选无匹配报告'
})

const stats = computed(() => {
  const pendingTaskCount = reports.value.filter(
    (item) => item.reviewTask?.status === 'pending_accept',
  ).length
  const reviewingCount = reports.value.filter(
    (item) =>
      item.reviewTask?.status === 'accepted' || item.reviewStatus === 'reviewing',
  ).length

  return [
    {
      key: 'total',
      label: '待审核总数',
      value: total.value,
      unit: '份',
      trend: '后端分页统计',
      icon: 'Clock',
      tone: 'amber',
    },
    {
      key: 'current',
      label: '当前页报告',
      value: reports.value.length,
      unit: '份',
      trend: '本页实际返回数量',
      icon: 'Document',
      tone: 'slate',
    },
    {
      key: 'pending-task',
      label: '当前页待接受',
      value: pendingTaskCount,
      unit: '项',
      trend: '审核任务待接受',
      icon: 'EditPen',
      tone: 'violet',
    },
    {
      key: 'reviewing',
      label: '当前页审核中',
      value: reviewingCount,
      unit: '项',
      trend: '审核任务处理中',
      icon: 'CircleCheck',
      tone: 'teal',
    },
  ]
})

async function loadList() {
  const requestId = ++listRequestId
  loading.value = true
  errorMessage.value = ''

  try {
    const data = await getPendingDoctorReports({
      page: page.value,
      pageSize: pageSize.value,
    })
    if (requestId !== listRequestId) return

    reports.value = Array.isArray(data?.items) ? data.items : []
    total.value = Number.isFinite(Number(data?.total)) ? Number(data.total) : 0
    if (Number.isFinite(Number(data?.page)) && Number(data.page) > 0) {
      page.value = Number(data.page)
    }
    hasLoaded.value = true
  } catch (error) {
    if (requestId !== listRequestId) return
    reports.value = []
    total.value = 0
    hasLoaded.value = true
    errorMessage.value = doctorReportErrorText(error, 'list')
  } finally {
    if (requestId === listRequestId) loading.value = false
  }
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadList()
}

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
}

function openDetail(report) {
  activeReportId.value = report.id
  drawerVisible.value = true
}

async function handleReviewed() {
  if (reports.value.length === 1 && page.value > 1) {
    page.value -= 1
  }
  await loadList()
}

watch(drawerVisible, (visible) => {
  if (!visible) activeReportId.value = null
})

onMounted(loadList)
</script>

<template>
  <section class="reports mb-page">
    <PageHeader
      title="报告审核"
      description="审核分配给当前医生的 AI 问诊报告，通过后系统自动发布"
    >
      <template #actions>
        <el-tag type="success" effect="plain" round>真实 API</el-tag>
      </template>
    </PageHeader>

    <div class="report-tabs">
      <button type="button" class="report-tab report-tab--active">AI 问诊报告</button>
    </div>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="仅展示后端授权给当前医生的待审核 AI 报告"
      description="审核通过后报告自动发布；退回必须填写原因。审核权限、报告归属和状态由后端 Token 校验。"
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

    <el-alert
      v-if="errorMessage"
      class="load-error"
      type="error"
      :closable="false"
      show-icon
      :title="errorMessage"
    />

    <section class="panel mb-panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="当前页搜索报告编号 / 标题 / 患者"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select
          v-model="statusFilter"
          class="toolbar__status"
          placeholder="当前页全部状态"
          clearable
        >
          <el-option
            v-for="item in statusOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>
        <el-button :loading="loading" @click="loadList">刷新</el-button>
        <span class="toolbar__count">
          共 {{ total }} 份待审核报告，当前页返回 {{ reports.length }} 份
        </span>
      </div>

      <el-table
        v-loading="loading"
        :data="filteredReports"
        class="report-table"
        row-key="id"
        :empty-text="emptyText"
      >
        <el-table-column prop="reportNo" label="报告编号" width="170" />
        <el-table-column prop="patientName" label="患者姓名" width="110" />
        <el-table-column label="报告标题" min-width="190">
          <template #default="{ row }">
            <span class="report-title">{{ row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
        </el-table-column>
        <el-table-column label="审核状态" width="115">
          <template #default="{ row }">
            <el-tag
              :type="reportStatusType(row.reviewStatus)"
              size="small"
              effect="plain"
              round
            >
              {{ reportStatusLabel(row.reviewStatus) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="审核任务" width="185">
          <template #default="{ row }">
            <div v-if="row.reviewTask" class="task-cell">
              <el-tag
                :type="taskStatusType(row.reviewTask.status)"
                size="small"
                effect="plain"
                round
              >
                {{ taskStatusLabel(row.reviewTask.status) }}
              </el-tag>
              <small>
                任务 #{{ row.reviewTask.id }} · 医生 #{{ row.reviewTask.doctorId }}
              </small>
            </div>
            <span v-else class="task-empty">未分配</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDetail(row)">
              查看详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="hasLoaded && total > 0" class="pagination">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          background
          :disabled="loading"
          @current-change="handlePageChange"
        />
      </div>
    </section>

    <DoctorReportDetailDrawer
      v-model="drawerVisible"
      :report-id="activeReportId"
      @reviewed="handleReviewed"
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

.report-tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.report-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.load-error {
  margin: 0;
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
  width: 290px;
}

.toolbar__status {
  width: 170px;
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

.task-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-start;
}

.task-cell small {
  font-size: 10px;
  color: var(--mb-text-muted);
}

.task-empty {
  font-size: 12px;
  color: var(--mb-text-muted);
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
