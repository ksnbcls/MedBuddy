<script setup>
import { computed, ref, watch } from 'vue'
import { ArrowRight, Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import CaseDetailDrawer from '@/components/patient/CaseDetailDrawer.vue'
import {
  caseStatusOptions,
  caseTypeOptions,
} from '@/mock/patient/cases'
import { getPatientCaseList } from '@/mock/patient/patientData'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const cases = computed(() => getPatientCaseList(authStore.user?.patientId))

const keyword = ref('')
const statusFilter = ref('')
const typeFilter = ref('')
const currentPage = ref(1)
const pageSize = 4
const drawerVisible = ref(false)
const activeCaseId = ref('')

const filteredCases = computed(() => {
  const kw = keyword.value.trim().toLowerCase()

  return cases.value.filter((item) => {
    const matchesKeyword =
      !kw ||
      item.diagnosis.toLowerCase().includes(kw) ||
      item.department.toLowerCase().includes(kw) ||
      item.doctor.toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || item.status === statusFilter.value
    const matchesType = !typeFilter.value || item.type === typeFilter.value

    return matchesKeyword && matchesStatus && matchesType
  })
})

const activeCase = computed(
  () => cases.value.find((item) => item.id === activeCaseId.value) ?? null,
)

const paginatedCases = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredCases.value.slice(start, start + pageSize)
})

watch([keyword, statusFilter, typeFilter], () => {
  currentPage.value = 1
})

watch(filteredCases, (list) => {
  const maxPage = Math.max(1, Math.ceil(list.length / pageSize))
  if (currentPage.value > maxPage) currentPage.value = maxPage
})

const stats = computed(() => {
  const total = cases.value.length
  const countOf = (status) => cases.value.filter((item) => item.status === status).length

  return [
    {
      key: 'total',
      label: '病例总数',
      value: total,
      unit: '份',
      trend: total ? '2026 年就诊记录' : '暂无就诊记录',
      icon: 'FolderOpened',
      tone: 'slate',
    },
    {
      key: 'follow',
      label: '待复诊',
      value: countOf('待复诊'),
      unit: '项',
      trend: countOf('待复诊') ? '最近复诊 2026-12-15' : '暂无复诊安排',
      icon: 'AlarmClock',
      tone: 'amber',
    },
    {
      key: 'tracking',
      label: '随访中',
      value: countOf('随访中'),
      unit: '项',
      trend: '需要持续关注',
      icon: 'Bell',
      tone: 'violet',
    },
    {
      key: 'closed',
      label: '已结案',
      value: countOf('已结案'),
      unit: '份',
      trend: '历史病例记录',
      icon: 'CircleCheck',
      tone: 'teal',
    },
  ]
})

function openDetail(item) {
  activeCaseId.value = item.id
  drawerVisible.value = true
}

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
  typeFilter.value = ''
}
</script>

<template>
  <section class="patient-cases mb-page">
    <PageHeader title="我的病例" description="查看就诊记录、诊断结果与随访安排">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="case-stats">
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
          placeholder="搜索诊断名称 / 科室 / 医生"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select
          v-model="statusFilter"
          class="toolbar__select"
          placeholder="全部状态"
          clearable
        >
          <el-option
            v-for="item in caseStatusOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-select
          v-model="typeFilter"
          class="toolbar__select"
          placeholder="全部就诊类型"
          clearable
        >
          <el-option
            v-for="item in caseTypeOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>

        <span class="toolbar__count">共 {{ filteredCases.length }} 份病例</span>
      </div>

      <ul v-if="filteredCases.length" class="case-list">
        <li v-for="item in paginatedCases" :key="item.id">
          <article
            class="case-card mb-panel"
            role="button"
            tabindex="0"
            @click="openDetail(item)"
            @keydown.enter.prevent="openDetail(item)"
          >
            <div class="case-date">
              <strong>{{ item.visitDate.slice(5) }}</strong>
              <span>{{ item.visitDate.slice(0, 4) }}</span>
            </div>

            <div class="case-main">
              <div class="case-title-row">
                <h3 class="case-diagnosis">{{ item.diagnosis }}</h3>
                <StatusTag :status="item.status" />
              </div>
              <div class="case-meta">
                <span>{{ item.department }}</span>
                <span class="case-meta__dot">·</span>
                <span>{{ item.doctor }}</span>
                <el-tag class="case-type" size="small" effect="plain" round>
                  {{ item.type }}
                </el-tag>
              </div>
            </div>

            <span class="case-action">
              查看详情
              <el-icon><ArrowRight /></el-icon>
            </span>
          </article>
        </li>
      </ul>

      <div v-if="filteredCases.length > pageSize" class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredCases.length"
          layout="total, prev, pager, next"
          background
        />
      </div>

      <div v-if="!filteredCases.length" class="case-empty">
        <template v-if="!cases.length">
          <p class="case-empty__title">暂无病例记录</p>
          <p class="case-empty__desc">完成首次问诊后，诊断与随访信息会显示在这里。</p>
          <RouterLink class="case-empty__link" to="/consultation">前往 AI 问诊</RouterLink>
        </template>
        <p v-else class="case-empty__desc">没有匹配的病例，试试调整搜索或筛选条件。</p>
      </div>
    </section>

    <CaseDetailDrawer v-model="drawerVisible" :record="activeCase" />
  </section>
</template>

<style scoped>
.patient-cases {
  padding-bottom: 8px;
}

.case-stats {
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
  margin-bottom: 16px;
}

.toolbar__search {
  width: 260px;
}

.toolbar__select {
  width: 150px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.case-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.case-card {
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

.case-card:hover,
.case-card:focus-visible {
  background-color: var(--mb-surface-muted);
  border-color: var(--mb-accent);
  outline: none;
  transform: translateY(-1px);
}

.case-date {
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

.case-date strong {
  font-size: 18px;
  font-weight: 600;
  line-height: 1.2;
  color: var(--mb-text);
  font-variant-numeric: tabular-nums;
}

.case-date span {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.case-main {
  flex: 1;
  min-width: 0;
}

.case-title-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.case-diagnosis {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.case-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin-top: 8px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.case-meta__dot {
  color: var(--mb-border-strong);
}

.case-type {
  margin-left: 4px;
}

.case-action {
  display: inline-flex;
  flex: none;
  gap: 2px;
  align-items: center;
  font-size: 12px;
  color: var(--mb-accent);
}

.case-empty {
  margin: 0;
  padding: 32px 16px;
  font-size: 13px;
  color: var(--mb-text-muted);
  text-align: center;
}

.case-empty__title {
  margin: 0;
  font-size: 14px;
  font-weight: 500;
  color: var(--mb-text-secondary);
}

.case-empty__desc {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.case-empty__link {
  display: inline-block;
  margin-top: 10px;
  font-size: 12px;
  color: var(--mb-accent);
}

@media (max-width: 1320px) {
  .case-stats {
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

@media (max-width: 720px) {
  .case-card {
    flex-wrap: wrap;
    gap: 12px;
  }

  .case-action {
    margin-left: auto;
  }
}
</style>
