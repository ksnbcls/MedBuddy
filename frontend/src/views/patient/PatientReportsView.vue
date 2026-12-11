<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import ReportDetailDrawer from '@/components/patient/ReportDetailDrawer.vue'
import { useAuthStore } from '@/stores/auth'
import { useReportsStore } from '@/stores/reports'

const route = useRoute()
const authStore = useAuthStore()
const reportsStore = useReportsStore()
const patientId = computed(() => authStore.user?.patientId)

const keyword = ref('')
const typeFilter = ref('')
const statusFilter = ref('')
const drawerVisible = ref(false)
const activeReportId = ref('')

const typeOptions = [
  { value: 'ai_consultation', label: 'AI 问诊报告' },
  { value: 'mdt_consultation', label: 'MDT 会诊报告' },
]

const statusMeta = {
  pending_review: { label: '报告审核中', type: 'warning' },
  reviewing: { label: '医生正在审核', type: 'primary' },
  returned: { label: '报告正在修改', type: 'danger' },
  approved: { label: '审核通过，待签发', type: 'success' },
  published: { label: '已发布', type: 'info' },
}

const statusOptions = Object.entries(statusMeta).map(([value, item]) => ({
  value,
  label: item.label,
}))

const publishedMap = computed(
  () =>
    new Map(
      reportsStore
        .getPublishedPatientReports(patientId.value)
        .map((report) => [report.reportId, report]),
    ),
)

const allReports = computed(() =>
  reportsStore.getPatientReportSummaries(patientId.value).map((report) => ({
    ...report,
    publishedAt: publishedMap.value.get(report.reportId)?.publishedAt ?? null,
  })),
)

const filteredReports = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return allReports.value.filter((report) => {
    const matchesKeyword =
      !kw ||
      report.title.toLowerCase().includes(kw) ||
      report.reportId.toLowerCase().includes(kw)
    const matchesType = !typeFilter.value || report.reportType === typeFilter.value
    const matchesStatus = !statusFilter.value || report.status === statusFilter.value
    return matchesKeyword && matchesType && matchesStatus
  })
})

const stats = computed(() => {
  const total = allReports.value.length
  const published = allReports.value.filter((item) => item.status === 'published').length
  const processing = allReports.value.filter((item) =>
    ['pending_review', 'reviewing', 'approved', 'returned'].includes(item.status),
  ).length
  return [
    {
      key: 'total',
      label: '报告总数',
      value: total,
      unit: '份',
      trend: '问诊与会诊报告',
      icon: 'Document',
      tone: 'slate',
    },
    {
      key: 'published',
      label: '已发布',
      value: published,
      unit: '份',
      trend: '医生签发后可查看',
      icon: 'CircleCheck',
      tone: 'teal',
    },
    {
      key: 'processing',
      label: '处理中',
      value: processing,
      unit: '份',
      trend: '审核或修改中',
      icon: 'Clock',
      tone: 'amber',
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

function openPublished(report) {
  if (report.status !== 'published') {
    ElMessage.warning('报告尚未正式签发，暂不可查看完整内容')
    return
  }
  activeReportId.value = report.reportId
  drawerVisible.value = true
}

function resetFilters() {
  keyword.value = ''
  typeFilter.value = ''
  statusFilter.value = ''
}

function openFromQuery() {
  const reportId = String(route.query.reportId ?? '')
  if (!reportId) return
  const report = publishedMap.value.get(reportId)
  if (!report) {
    drawerVisible.value = false
    activeReportId.value = ''
    ElMessage.warning('该报告尚未发布或无权查看')
    return
  }
  activeReportId.value = reportId
  drawerVisible.value = true
}

onMounted(openFromQuery)
watch(() => route.query.reportId, openFromQuery)
</script>

<template>
  <section class="patient-reports mb-page">
    <PageHeader title="我的报告" description="查看医生正式签发的 AI 问诊报告与多学科会诊报告">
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
          placeholder="搜索报告名称 / 报告编号"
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

        <el-select v-model="statusFilter" class="toolbar__select" placeholder="全部状态" clearable>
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

      <el-table :data="filteredReports" row-key="reportId" empty-text="暂无报告">
        <el-table-column prop="reportId" label="报告编号" min-width="185" />
        <el-table-column prop="title" label="报告标题" min-width="210" />
        <el-table-column label="报告类型" width="130">
          <template #default="{ row }">{{ typeLabel(row.reportType) }}</template>
        </el-table-column>
        <el-table-column prop="createdAt" label="创建时间" min-width="140" />
        <el-table-column label="签发时间" min-width="140">
          <template #default="{ row }">{{ row.publishedAt || '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="150">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small" effect="plain" round>
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="130" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'published'"
              link
              type="primary"
              size="small"
              @click="openPublished(row)"
            >
              查看报告
            </el-button>
            <span v-else class="report-locked">签发后可查看</span>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <ReportDetailDrawer
      v-model="drawerVisible"
      :report-id="activeReportId"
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

.report-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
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
  margin-bottom: 16px;
}

.toolbar__search {
  width: 250px;
}

.toolbar__select {
  width: 150px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.report-locked {
  font-size: 11px;
  color: var(--mb-text-muted);
}

@media (max-width: 1080px) {
  .report-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .toolbar__count {
    margin-left: 0;
  }
}
</style>
