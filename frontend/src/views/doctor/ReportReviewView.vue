<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import ReportDetailDrawer from '@/components/doctor/ReportDetailDrawer.vue'
import { reportStatusOptions, reports as seedReports } from '@/mock/doctor/reports'
import { patients } from '@/mock/doctor/patients'

const reportList = ref([...seedReports])

const patientMap = new Map(patients.map((item) => [item.id, item]))
const priorityType = { 高: 'danger', 中: 'warning', 低: 'info' }

function patientName(patientId) {
  return patientMap.get(patientId)?.name ?? '未知患者'
}

const keyword = ref('')
const statusFilter = ref('')
const currentPage = ref(1)
const pageSize = 4

const filteredReports = computed(() => {
  const kw = keyword.value.trim().toLowerCase()

  return reportList.value.filter((report) => {
    const matchesKeyword =
      !kw ||
      report.id.toLowerCase().includes(kw) ||
      report.name.toLowerCase().includes(kw) ||
      patientName(report.patientId).toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || report.status === statusFilter.value

    return matchesKeyword && matchesStatus
  })
})

const filteredTotal = computed(() => filteredReports.value.length)

const pagedReports = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredReports.value.slice(start, start + pageSize)
})

const stats = computed(() => {
  const total = reportList.value.length
  const countOf = (status) => reportList.value.filter((item) => item.status === status).length
  const ratio = (count) => (total === 0 ? '0%' : `${Math.round((count / total) * 100)}%`)

  return [
    {
      key: 'total',
      label: '会诊报告总数',
      value: total,
      unit: '份',
      trend: '全部会诊报告',
      icon: 'Document',
      tone: 'slate',
    },
    {
      key: 'pending',
      label: '待审核',
      value: countOf('待审核'),
      unit: '份',
      trend: '待审核会诊报告',
      icon: 'Clock',
      tone: 'amber',
    },
    {
      key: 'approved',
      label: '已通过',
      value: countOf('已通过'),
      unit: '份',
      trend: `占比 ${ratio(countOf('已通过'))}`,
      icon: 'CircleCheck',
      tone: 'teal',
    },
    {
      key: 'rejected',
      label: '已驳回',
      value: countOf('已驳回'),
      unit: '份',
      trend: `占比 ${ratio(countOf('已驳回'))}`,
      icon: 'CircleClose',
      tone: 'violet',
    },
  ]
})

watch([keyword, statusFilter], () => {
  currentPage.value = 1
})

watch(filteredTotal, (total) => {
  const maxPage = Math.max(1, Math.ceil(total / pageSize))
  if (currentPage.value > maxPage) currentPage.value = maxPage
})

const drawerVisible = ref(false)
const activeReportId = ref('')

const activeReport = computed(
  () => reportList.value.find((item) => item.id === activeReportId.value) ?? null,
)

function openDetail(report) {
  activeReportId.value = report.id
  drawerVisible.value = true
}

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
}

function formatDateTime(date) {
  const pad = (value) => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function handleReview({ id, status, opinion }) {
  const index = reportList.value.findIndex((item) => item.id === id)
  if (index === -1) return

  const current = reportList.value[index]
  if (current.status !== '待审核') return

  reportList.value[index] = {
    ...current,
    status,
    reviewOpinion: opinion,
    reviewedAt: formatDateTime(new Date()),
  }

  ElMessage.success('审核结果已保存到本地演示数据')
}
</script>

<template>
  <section class="reports mb-page">
    <PageHeader title="会诊报告" description="审核会诊报告、综合意见与后续建议，完成签发">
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

    <section class="panel mb-panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索会诊报告编号 / 名称 / 患者"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select
          v-model="statusFilter"
          class="toolbar__status"
          placeholder="全部状态"
          clearable
        >
          <el-option
            v-for="item in reportStatusOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>

        <span class="toolbar__count">共 {{ filteredTotal }} 份报告</span>
      </div>

      <el-table
        :data="pagedReports"
        class="report-table"
        empty-text="没有匹配的会诊报告，试试调整搜索或筛选条件"
      >
        <el-table-column prop="id" label="报告编号" width="150" />
        <el-table-column prop="name" label="报告名称" min-width="220">
          <template #default="{ row }">
            <span class="report-name">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column label="患者" min-width="100">
          <template #default="{ row }">{{ patientName(row.patientId) }}</template>
        </el-table-column>
        <el-table-column prop="mdtId" label="会诊任务" min-width="150" />
        <el-table-column prop="department" label="会诊科室" width="110" />
        <el-table-column prop="submittedAt" label="生成时间" min-width="150" />
        <el-table-column label="优先级" width="90">
          <template #default="{ row }">
            <el-tag :type="priorityType[row.priority]" size="small" effect="plain">
              {{ row.priority }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="审核状态" width="110">
          <template #default="{ row }">
            <StatusTag :status="row.status" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDetail(row)">
              查看详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredTotal"
          layout="total, prev, pager, next"
          background
        />
      </div>
    </section>

    <ReportDetailDrawer v-model="drawerVisible" :report="activeReport" @review="handleReview" />
  </section>
</template>

<style scoped>
.reports {
  padding-bottom: 8px;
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
  width: 140px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.report-name {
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
