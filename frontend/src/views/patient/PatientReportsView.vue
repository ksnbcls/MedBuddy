<script setup>
import { computed, ref } from 'vue'
import { ArrowRight, Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import ReportDetailDrawer from '@/components/patient/ReportDetailDrawer.vue'
import {
  reportStatusOptions,
  reportTypeOptions,
} from '@/mock/patient/reports'
import { getPatientReportList } from '@/mock/patient/patientData'
import { useAuthStore } from '@/stores/auth'
import { useReportsStore } from '@/stores/reports'

const authStore = useAuthStore()
const reportsStore = useReportsStore()
const reports = computed(() => {
  const patientId = authStore.user?.patientId
  return [...reportsStore.getReportsForPatient(patientId), ...getPatientReportList(patientId)]
})

const keyword = ref('')
const typeFilter = ref('')
const statusFilter = ref('')
const drawerVisible = ref(false)
const activeReportId = ref('')

const filteredReports = computed(() => {
  const kw = keyword.value.trim().toLowerCase()

  return reports.value.filter((item) => {
    const matchesKeyword =
      !kw ||
      item.name.toLowerCase().includes(kw) ||
      item.summary.toLowerCase().includes(kw) ||
      item.source.toLowerCase().includes(kw)
    const matchesType = !typeFilter.value || item.type === typeFilter.value
    const matchesStatus = !statusFilter.value || item.status === statusFilter.value

    return matchesKeyword && matchesType && matchesStatus
  })
})

const activeReport = computed(
  () => reports.value.find((item) => item.id === activeReportId.value) ?? null,
)

const stats = computed(() => {
  const total = reports.value.length
  const pending = reports.value.filter((item) => item.status === '待查看').length
  const consultations = reports.value.filter((item) => item.type === '会诊报告').length

  return [
    {
      key: 'total',
      label: '报告总数',
      value: total,
      unit: '份',
      trend: total ? '问诊与会诊报告' : '暂无报告记录',
      icon: 'Document',
      tone: 'slate',
    },
    {
      key: 'pending',
      label: '待查看报告',
      value: pending,
      unit: '份',
      trend: pending ? '建议尽快查看' : '暂无待查看报告',
      icon: 'Bell',
      tone: 'amber',
    },
    {
      key: 'consultation',
      label: '会诊报告',
      value: consultations,
      unit: '份',
      trend: consultations ? '多学科会诊结论' : '暂无会诊报告',
      icon: 'ChatLineSquare',
      tone: 'violet',
    },
  ]
})

function openDetail(report) {
  activeReportId.value = report.id
  drawerVisible.value = true
}

function resetFilters() {
  keyword.value = ''
  typeFilter.value = ''
  statusFilter.value = ''
}
</script>

<template>
  <section class="patient-reports mb-page">
    <PageHeader title="我的报告" description="查看自己的 AI 问诊报告与多学科会诊报告">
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
          placeholder="搜索报告名称 / 摘要 / 来源"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select
          v-model="typeFilter"
          class="toolbar__select"
          placeholder="全部类型"
          clearable
        >
          <el-option
            v-for="item in reportTypeOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-select
          v-model="statusFilter"
          class="toolbar__select"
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

        <span class="toolbar__count">共 {{ filteredReports.length }} 份报告</span>
      </div>

      <ul v-if="filteredReports.length" class="report-list">
        <li v-for="item in filteredReports" :key="item.id">
          <article
            class="report-card mb-panel"
            role="button"
            tabindex="0"
            @click="openDetail(item)"
            @keydown.enter.prevent="openDetail(item)"
          >
            <div class="report-date">
              <strong>{{ item.date.slice(5) }}</strong>
              <span>{{ item.date.slice(0, 4) }}</span>
            </div>

            <div class="report-main">
              <div class="report-title-row">
                <h3 class="report-name">{{ item.name }}</h3>
                <StatusTag :status="item.status" />
              </div>
              <div class="report-meta">
                <el-tag size="small" effect="plain" round>{{ item.type }}</el-tag>
                <span>{{ item.source }}</span>
                <span v-if="item.doctor" class="report-meta__dot">·</span>
                <span v-if="item.doctor">{{ item.doctor }} 审核</span>
              </div>
            </div>

            <div class="report-side">
              <span v-if="item.type === '会诊报告'" class="report-tag">多学科会诊</span>
              <span class="report-action">
                查看详情
                <el-icon><ArrowRight /></el-icon>
              </span>
            </div>
          </article>
        </li>
      </ul>

      <div v-else class="report-empty">
        <template v-if="!reports.length">
          <p class="report-empty__title">暂无报告</p>
          <p class="report-empty__desc">完成 AI 问诊或多学科会诊后，报告会显示在这里。</p>
          <RouterLink class="report-empty__link" to="/consultation">前往 AI 问诊</RouterLink>
        </template>
        <p v-else class="report-empty__desc">没有匹配的报告，试试调整搜索或筛选条件。</p>
      </div>
    </section>

    <ReportDetailDrawer v-model="drawerVisible" :report="activeReport" />
  </section>
</template>

<style scoped>
.patient-reports {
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
  width: 140px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.report-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.report-card {
  display: flex;
  gap: 18px;
  align-items: center;
  padding: 18px 20px;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    transform 0.16s ease;
}

.report-card:hover,
.report-card:focus-visible {
  background-color: var(--mb-surface-muted);
  border-color: var(--mb-accent);
  outline: none;
  transform: translateY(-1px);
}

.report-date {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 2px;
  align-items: center;
  justify-content: center;
  width: 64px;
  padding: 8px 0;
  background-color: var(--mb-surface-muted);
  border-radius: 10px;
}

.report-date strong {
  font-size: 18px;
  font-weight: 600;
  line-height: 1.2;
  color: var(--mb-text);
  font-variant-numeric: tabular-nums;
}

.report-date span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.report-main {
  flex: 1;
  min-width: 0;
}

.report-title-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.report-name {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.report-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin-top: 8px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.report-meta__dot {
  color: var(--mb-border-strong);
}

.report-side {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: 8px;
  align-items: flex-end;
}

.report-tag {
  padding: 2px 9px;
  font-size: 11px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.report-action {
  display: inline-flex;
  gap: 2px;
  align-items: center;
  font-size: 12px;
  color: var(--mb-accent);
}

.report-empty {
  padding: 32px 16px;
  text-align: center;
}

.report-empty__title {
  margin: 0;
  font-size: 14px;
  font-weight: 500;
  color: var(--mb-text-secondary);
}

.report-empty__desc {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.report-empty__link {
  display: inline-block;
  margin-top: 10px;
  font-size: 12px;
  color: var(--mb-accent);
}

@media (max-width: 1320px) {
  .report-stats {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 1080px) {
  .report-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .toolbar__count {
    margin-left: 0;
  }
}

@media (max-width: 720px) {
  .report-card {
    flex-wrap: wrap;
    gap: 12px;
  }

  .report-side {
    align-items: flex-start;
    margin-left: 82px;
  }
}
</style>
