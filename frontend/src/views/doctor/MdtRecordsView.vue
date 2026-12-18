<script setup>
import { computed, ref, watch } from 'vue'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import MdtRecordDetailDrawer from '@/components/doctor/MdtRecordDetailDrawer.vue'
import { patients } from '@/mock/doctor/patients'
import { buildMdtCollaboration } from '@/mock/doctor/mdtCollaboration'
import { useMdtStore } from '@/stores/mdt'
import { useReportsStore } from '@/stores/reports'

const mdtStore = useMdtStore()
const reportsStore = useReportsStore()
const recordStatusOptions = ['待开始', '进行中', '已完成', '已取消']
const statusTextMap = {
  scheduled: '待开始',
  in_progress: '进行中',
  completed: '已完成',
  cancelled: '已取消',
}

const patientMap = new Map(patients.map((item) => [item.id, item]))

function patientName(patientId) {
  return patientMap.get(patientId)?.name ?? '未知患者'
}

function buildRecord(task) {
  const sourceId = task.taskId || task.id
  const analysis = task.aiAnalysis ?? buildMdtCollaboration(sourceId, task, task.aiRound || 1)
  const report = reportsStore.getReportBySource('mdt_consultation', sourceId)
  const finalContent = report?.content ?? analysis.finalReport
  const caseSummary =
    report?.content?.summary ||
    analysis.finalReport?.caseSummary ||
    task.reason ||
    '病例摘要待补充'
  const opinions =
    analysis.specialists?.length > 0
      ? analysis.specialists.map((agent) => ({
          agent: agent.name,
          opinion: agent.opinion,
          confidence: '模拟参考',
        }))
      : (finalContent?.specialistOpinions ?? []).map((line) => {
          const [agent, ...rest] = String(line).split('：')
          return {
            agent: agent || '专科智能体',
            opinion: rest.join('：') || String(line),
            confidence: '模拟参考',
          }
        })
  const conflict =
    analysis.conflicts?.[0] ??
    {
      agents: [],
      detail:
        analysis.consensus?.[0] ||
        '各智能体围绕检查优先级和随访安排形成讨论，结果等待主治医生确认。',
      resolution: '由主治医生结合患者实际情况确认最终方案。',
    }
  const confirmed = Boolean(
    report && ['approved', 'published'].includes(report.status),
  )
  const rawMessages = mdtStore.getRawConversationMessages(sourceId)
  const timeline = (analysis.turns ?? []).map((turn) => ({
    time: turn.createdAt,
    title: turn.from?.name || '智能体协作',
    detail: turn.content,
  }))
  return {
    id: sourceId,
    taskId: task.taskId || task.id,
    patientId: task.patientId,
    topic: task.topic,
    agents: (analysis.agents ?? []).map((agent) => agent.name),
    startedAt: task.scheduledAt,
    status: statusTextMap[task.taskStatus] ?? '进行中',
    chiefComplaint: task.chiefComplaint || task.reason || '',
    caseSummary,
    timeline,
    opinions,
    conflict: {
      hasConflict: Boolean(analysis.conflicts?.length),
      summary: conflict.detail,
      resolution: conflict.resolution,
    },
    recommendation:
      report?.content?.conclusion ||
      finalContent?.analysis ||
      analysis.finalReport?.analysis ||
      '最终综合意见待主治医生确认后生成。',
    doctorConfirm: {
      status: confirmed ? '已确认' : '待确认',
      opinion: report?.reviewComment || '',
      confirmedAt: report?.reviewedAt || '',
    },
    reportId: report?.reportId || '',
    rawCount: rawMessages.length,
  }
}

const recordList = computed(() =>
  [...mdtStore.tasks]
    .filter((task) => task.taskStatus !== 'scheduled')
    .map(buildRecord)
    .sort((a, b) => String(b.startedAt).localeCompare(String(a.startedAt))),
)

const keyword = ref('')
const statusFilter = ref('')
const currentPage = ref(1)
const pageSize = 3

const filteredRecords = computed(() => {
  const kw = keyword.value.trim().toLowerCase()

  return recordList.value.filter((record) => {
    const matchesKeyword =
      !kw ||
      record.id.toLowerCase().includes(kw) ||
      record.topic.toLowerCase().includes(kw) ||
      patientName(record.patientId).toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || record.status === statusFilter.value

    return matchesKeyword && matchesStatus
  })
})

const filteredTotal = computed(() => filteredRecords.value.length)

const pagedRecords = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredRecords.value.slice(start, start + pageSize)
})

const stats = computed(() => {
  const total = recordList.value.length
  const countOf = (status) => recordList.value.filter((item) => item.status === status).length
  const ratio = (count) => (total === 0 ? '0%' : `${Math.round((count / total) * 100)}%`)

  return [
    {
      key: 'total',
      label: '会诊总数',
      value: total,
      unit: '次',
      trend: '全部演示会诊',
      icon: 'ChatLineSquare',
      tone: 'slate',
    },
    {
      key: 'done',
      label: '已完成',
      value: countOf('已完成'),
      unit: '次',
      trend: `占比 ${ratio(countOf('已完成'))}`,
      icon: 'CircleCheck',
      tone: 'teal',
    },
    {
      key: 'running',
      label: '进行中',
      value: countOf('进行中'),
      unit: '次',
      trend: `占比 ${ratio(countOf('进行中'))}`,
      icon: 'Clock',
      tone: 'amber',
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
const activeRecordId = ref('')
const initialView = ref('summary')

const activeRecord = computed(
  () => recordList.value.find((item) => item.id === activeRecordId.value) ?? null,
)

function openDetail(record, view = 'summary') {
  activeRecordId.value = record.id
  initialView.value = view
  drawerVisible.value = true
}

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
}
</script>

<template>
  <section class="records mb-page">
    <PageHeader title="会诊记录" description="查看历史会诊过程、智能体意见与医生确认结果">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="record-stats">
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
          placeholder="搜索会诊编号 / 主题 / 患者"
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
            v-for="item in recordStatusOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>

        <span class="toolbar__count">共 {{ filteredTotal }} 条会诊记录</span>
      </div>

      <el-table
        :data="pagedRecords"
        class="record-table"
        empty-text="没有匹配的会诊记录，试试调整搜索或筛选条件"
      >
        <el-table-column prop="id" label="会诊编号" min-width="140" />
        <el-table-column label="患者姓名" width="100">
          <template #default="{ row }">{{ patientName(row.patientId) }}</template>
        </el-table-column>
        <el-table-column prop="topic" label="会诊主题" min-width="220">
          <template #default="{ row }">
            <span class="record-topic">{{ row.topic }}</span>
          </template>
        </el-table-column>
        <el-table-column label="参与智能体" min-width="180">
          <template #default="{ row }">
            <span class="record-agents">{{ row.agents.join(' · ') }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="startedAt" label="会诊时间" min-width="150" />
        <el-table-column label="原始对话" width="100">
          <template #default="{ row }">{{ row.rawCount }} 条</template>
        </el-table-column>
        <el-table-column label="会诊状态" width="100">
          <template #default="{ row }">
            <StatusTag :status="row.status" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDetail(row, 'summary')">
              会诊纪要
            </el-button>
            <el-button link type="primary" size="small" @click="openDetail(row, 'raw')">
              原始对话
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

    <MdtRecordDetailDrawer
      v-model="drawerVisible"
      :record="activeRecord"
      :initial-view="initialView"
    />
  </section>
</template>

<style scoped>
.records {
  padding-bottom: 8px;
}

.record-stats {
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

.record-topic {
  font-weight: 500;
  color: var(--mb-text);
}

.record-agents {
  font-size: 12px;
  color: var(--mb-text-secondary);
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

@media (max-width: 1080px) {
  .record-stats {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .toolbar__search {
    width: 220px;
  }

  .toolbar__count {
    margin-left: 0;
  }
}
</style>
