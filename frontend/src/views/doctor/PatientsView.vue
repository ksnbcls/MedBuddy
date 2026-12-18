<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import PatientDetailDrawer from '@/components/doctor/PatientDetailDrawer.vue'
import { currentDoctorId } from '@/mock/doctor/mdtRooms'
import { patients as seedPatients } from '@/mock/doctor/patients'
import {
  relationStatusLabels,
  relationStatusTypes,
} from '@/mock/patient/doctorRelations'
import { useDoctorRelationsStore } from '@/stores/doctorRelations'
import { useReportsStore } from '@/stores/reports'

const relationsStore = useDoctorRelationsStore()
const reportsStore = useReportsStore()
const patientList = ref(seedPatients.map((item) => ({ ...item })))
const activeTab = ref('mine')
const keyword = ref('')
const statusFilter = ref('')
const currentPage = ref(1)
const pageSize = 8

const linkedRelations = computed(() => relationsStore.getAcceptedPatients(currentDoctorId))
const linkedPatients = computed(() =>
  linkedRelations.value
    .map((relation) => ({
      relation,
      patient: patientList.value.find((item) => item.id === relation.patientId),
    }))
    .filter((item) => item.patient),
)

const receivedApplications = computed(() =>
  relationsStore
    .getReceivedApplications(currentDoctorId)
    .map((relation) => ({
      relation,
      patient: patientList.value.find((item) => item.id === relation.patientId),
    }))
    .filter((item) => item.patient),
)

const outgoingInvitations = computed(() =>
  relationsStore
    .getOutgoingInvitations(currentDoctorId)
    .map((relation) => ({
      relation,
      patient: patientList.value.find((item) => item.id === relation.patientId),
    }))
    .filter((item) => item.patient),
)

const pendingRelationCount = computed(
  () =>
    receivedApplications.value.filter((item) => item.relation.status === 'pending').length +
    outgoingInvitations.value.filter((item) => item.relation.status === 'pending').length,
)

const tabs = computed(() => [
  { key: 'mine', label: '我的患者', count: linkedPatients.value.length },
  { key: 'search', label: '查找患者', count: 0 },
  { key: 'relations', label: '关联申请', count: pendingRelationCount.value },
])

const stats = computed(() => {
  const list = linkedPatients.value.map((item) => item.patient)
  const total = list.length
  const normal = list.filter((item) => item.status === '正常').length
  const focus = list.filter((item) => item.status === '重点关注').length
  const follow = list.filter((item) => item.status === '待随访').length
  const ratio = (count) => (total === 0 ? '0%' : `${Math.round((count / total) * 100)}%`)

  return [
    {
      key: 'total',
      label: '我的患者',
      value: total,
      unit: '人',
      trend: '已完成医患关联',
      icon: 'UserFilled',
      tone: 'slate',
    },
    {
      key: 'normal',
      label: '正常患者',
      value: normal,
      unit: '人',
      trend: `占比 ${ratio(normal)}`,
      icon: 'CircleCheck',
      tone: 'teal',
    },
    {
      key: 'focus',
      label: '重点关注',
      value: focus,
      unit: '人',
      trend: `占比 ${ratio(focus)}`,
      icon: 'WarningFilled',
      tone: 'violet',
    },
    {
      key: 'follow',
      label: '待随访患者',
      value: follow,
      unit: '人',
      trend: `占比 ${ratio(follow)}`,
      icon: 'AlarmClock',
      tone: 'amber',
    },
  ]
})

const filteredLinkedPatients = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return linkedPatients.value.filter(({ patient }) => {
    const matchesKeyword =
      !kw ||
      patient.name.toLowerCase().includes(kw) ||
      patient.id.toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || patient.status === statusFilter.value
    return matchesKeyword && matchesStatus
  })
})

const pagedLinkedPatients = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredLinkedPatients.value.slice(start, start + pageSize)
})

const filteredSearchPatients = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return patientList.value.filter(
    (patient) =>
      !kw ||
      patient.name.toLowerCase().includes(kw) ||
      patient.id.toLowerCase().includes(kw),
  )
})

watch([keyword, statusFilter, activeTab], () => {
  currentPage.value = 1
})

function relationFor(patientId) {
  return relationsStore.latestForDoctor(patientId, currentDoctorId)
}

function openDetail(patient) {
  activePatient.value = patient
  drawerVisible.value = true
}

const drawerVisible = ref(false)
const activePatient = ref(null)

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
}

async function invitePatient(patient) {
  try {
    const result = await ElMessageBox.prompt(
      `向「${patient.name}」发送关联邀请，可填写邀请留言。`,
      '邀请患者',
      {
        confirmButtonText: '发送邀请',
        cancelButtonText: '取消',
        inputPlaceholder: '选填：邀请留言',
        inputType: 'textarea',
      },
    )
    const relation = relationsStore.invitePatient({
      doctorId: currentDoctorId,
      patientId: patient.id,
      message: result.value?.trim() || '医生邀请患者建立关联',
    })
    ElMessage.success(
      relation.status === 'pending' ? '邀请已发送，等待患者确认' : '该患者已有待处理关联',
    )
  } catch {
    // 用户取消
  }
}

async function acceptApplication(relation) {
  try {
    await ElMessageBox.confirm('接受后该患者将加入我的患者列表。', '接受患者申请', {
      confirmButtonText: '接受申请',
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }

  if (relationsStore.acceptPatientApplication(relation.id)) {
    reportsStore.onRelationAccepted(relation.patientId, relation.doctorId)
    ElMessage.success('已接受申请，患者已加入我的患者，报告审核任务已同步生成')
  }
}

async function rejectApplication(relation) {
  try {
    await ElMessageBox.confirm('确定拒绝该患者的关联申请吗？', '拒绝患者申请', {
      confirmButtonText: '确认拒绝',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  if (relationsStore.rejectPatientApplication(relation.id)) {
    reportsStore.onRelationRejected(relation.patientId, relation.doctorId)
    ElMessage.success('已拒绝该患者的申请')
  }
}

async function cancelInvitation(relation) {
  try {
    await ElMessageBox.confirm('确定撤销这条发出的邀请吗？', '撤销邀请', {
      confirmButtonText: '确认撤销',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  if (relationsStore.cancelInvitation(relation.id)) {
    ElMessage.success('邀请已撤销')
  }
}

function relationLabel(status) {
  return relationStatusLabels[status] ?? status
}

function relationType(status) {
  return relationStatusTypes[status] ?? 'info'
}
</script>

<template>
  <section class="patients mb-page">
    <PageHeader title="患者管理" description="管理已关联患者、邀请患者并处理关联申请">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <div class="patient-tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="patient-tab"
        :class="{ 'patient-tab--active': activeTab === tab.key }"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
        <span v-if="tab.count" class="patient-tab__count">{{ tab.count }}</span>
      </button>
    </div>

    <template v-if="activeTab === 'mine'">
      <section class="patient-stats">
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
            placeholder="搜索患者姓名 / 编号"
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
              v-for="item in ['正常', '重点关注', '待随访']"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
          <el-button text type="primary" @click="resetFilters">重置</el-button>
          <span class="toolbar__count">共 {{ filteredLinkedPatients.length }} 位患者</span>
        </div>

        <el-table
          v-if="linkedPatients.length"
          :data="pagedLinkedPatients"
          class="patient-table"
          empty-text="没有匹配的患者，试试调整搜索或筛选条件"
        >
          <el-table-column prop="id" label="患者编号" min-width="120" />
          <el-table-column label="患者姓名" min-width="130">
            <template #default="{ row }">
              <div class="patient-cell">
                <span class="patient-avatar">{{ row.patient.name.slice(0, 1) }}</span>
                <span class="patient-name">{{ row.patient.name }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="性别 / 年龄" width="110">
            <template #default="{ row }">{{ row.patient.gender }} · {{ row.patient.age }} 岁</template>
          </el-table-column>
          <el-table-column label="关联时间" min-width="150">
            <template #default="{ row }">{{ row.relation.updatedAt }}</template>
          </el-table-column>
          <el-table-column label="患者状态" width="110">
            <template #default="{ row }">
              <StatusTag :status="row.patient.status" />
            </template>
          </el-table-column>
          <el-table-column label="关联状态" width="100">
            <template #default>
              <el-tag type="success" size="small" effect="plain" round>已关联</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="100" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openDetail(row.patient)">
                查看详情
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-else class="empty-panel">
          <p class="empty-panel__title">还没有关联患者</p>
          <p class="empty-panel__desc">可以在「查找患者」中发送邀请，或处理患者发来的关联申请。</p>
          <el-button type="primary" plain @click="activeTab = 'search'">查找患者</el-button>
        </div>

        <div v-if="filteredLinkedPatients.length" class="pagination">
          <el-pagination
            v-model:current-page="currentPage"
            :page-size="pageSize"
            :total="filteredLinkedPatients.length"
            layout="total, prev, pager, next"
            background
          />
        </div>
      </section>
    </template>

    <template v-else-if="activeTab === 'search'">
      <section class="panel mb-panel">
        <div class="toolbar">
          <el-input
            v-model="keyword"
            class="toolbar__search"
            placeholder="搜索患者姓名 / 编号"
            clearable
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-button text type="primary" @click="keyword = ''">重置</el-button>
          <span class="toolbar__count">共 {{ filteredSearchPatients.length }} 位患者</span>
        </div>

        <el-table
          :data="filteredSearchPatients"
          class="patient-table"
          empty-text="没有找到匹配的患者"
        >
          <el-table-column prop="id" label="患者编号" min-width="120" />
          <el-table-column label="患者姓名" min-width="120">
            <template #default="{ row }">
              <div class="patient-cell">
                <span class="patient-avatar">{{ row.name.slice(0, 1) }}</span>
                <span class="patient-name">{{ row.name }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="性别 / 年龄" width="110">
            <template #default="{ row }">{{ row.gender }} · {{ row.age }} 岁</template>
          </el-table-column>
          <el-table-column label="患者状态" width="110">
            <template #default="{ row }">
              <StatusTag :status="row.status" />
            </template>
          </el-table-column>
          <el-table-column label="关联状态" width="120">
            <template #default="{ row }">
              <el-tag
                v-if="relationFor(row.id)"
                :type="relationType(relationFor(row.id).status)"
                size="small"
                effect="plain"
                round
              >
                {{ relationLabel(relationFor(row.id).status) }}
              </el-tag>
              <span v-else class="relation-none">未关联</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openDetail(row)">
                查看资料
              </el-button>
              <el-button
                v-if="!relationFor(row.id) || ['rejected', 'cancelled'].includes(relationFor(row.id).status)"
                link
                type="primary"
                size="small"
                @click="invitePatient(row)"
              >
                邀请关联
              </el-button>
              <el-button
                v-else-if="relationFor(row.id).status === 'pending' && relationFor(row.id).initiator === 'patient'"
                link
                type="primary"
                size="small"
                @click="activeTab = 'relations'"
              >
                处理申请
              </el-button>
              <el-button v-else link size="small" disabled>
                {{ relationFor(row.id).status === 'accepted' ? '已关联' : '邀请待处理' }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </template>

    <template v-else>
      <section class="panel mb-panel">
        <header class="section-head">
          <h2>收到的申请</h2>
          <span>{{ receivedApplications.length }} 条</span>
        </header>
        <el-table
          v-if="receivedApplications.length"
          :data="receivedApplications"
          class="patient-table"
          empty-text="暂无患者申请"
        >
          <el-table-column label="患者" min-width="130">
            <template #default="{ row }">
              <div class="patient-cell">
                <span class="patient-avatar">{{ row.patient.name.slice(0, 1) }}</span>
                <span class="patient-name">{{ row.patient.name }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="patient.id" label="患者编号" width="120" />
          <el-table-column label="申请时间" min-width="150">
            <template #default="{ row }">{{ row.relation.createdAt }}</template>
          </el-table-column>
          <el-table-column label="留言" min-width="200">
            <template #default="{ row }">{{ row.relation.message }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="relationType(row.relation.status)" size="small" effect="plain" round>
                {{ relationLabel(row.relation.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <template v-if="row.relation.status === 'pending'">
                <el-button link type="danger" size="small" @click="rejectApplication(row.relation)">
                  拒绝
                </el-button>
                <el-button link type="primary" size="small" @click="acceptApplication(row.relation)">
                  接受
                </el-button>
              </template>
              <span v-else class="relation-none">
                {{ row.relation.status === 'accepted' ? '已接受' : '已拒绝' }}
              </span>
            </template>
          </el-table-column>
        </el-table>
        <p v-else class="empty-text">暂无患者申请。</p>
      </section>

      <section class="panel mb-panel">
        <header class="section-head">
          <h2>我发出的邀请</h2>
          <span>{{ outgoingInvitations.length }} 条</span>
        </header>
        <el-table
          v-if="outgoingInvitations.length"
          :data="outgoingInvitations"
          class="patient-table"
        >
          <el-table-column label="患者" min-width="130">
            <template #default="{ row }">
              <div class="patient-cell">
                <span class="patient-avatar">{{ row.patient.name.slice(0, 1) }}</span>
                <span class="patient-name">{{ row.patient.name }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="patient.id" label="患者编号" width="120" />
          <el-table-column label="邀请时间" min-width="150">
            <template #default="{ row }">{{ row.relation.createdAt }}</template>
          </el-table-column>
          <el-table-column label="留言" min-width="200">
            <template #default="{ row }">{{ row.relation.message }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="relationType(row.relation.status)" size="small" effect="plain" round>
                {{ relationLabel(row.relation.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button
                v-if="row.relation.status === 'pending'"
                link
                type="danger"
                size="small"
                @click="cancelInvitation(row.relation)"
              >
                撤销邀请
              </el-button>
              <span v-else class="relation-none">
                {{ row.relation.status === 'accepted' ? '已接受' : relationLabel(row.relation.status) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
        <p v-else class="empty-text">暂无发出的邀请。</p>
      </section>
    </template>

    <PatientDetailDrawer v-model="drawerVisible" :patient="activePatient" />
  </section>
</template>

<style scoped>
.patients {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}

.patient-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 5px;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.patient-tab {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 7px 14px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: transparent;
  border-radius: 6px;
}

.patient-tab:hover {
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
}

.patient-tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.patient-tab__count {
  min-width: 16px;
  padding: 0 4px;
  font-size: 10px;
  line-height: 16px;
  color: var(--mb-text-muted);
  text-align: center;
  background-color: var(--mb-surface-muted);
  border-radius: 999px;
}

.patient-stats {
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
  width: 240px;
}

.toolbar__status {
  width: 140px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.patient-cell {
  display: flex;
  gap: 8px;
  align-items: center;
}

.patient-avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  font-size: 11px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 50%;
}

.patient-name {
  font-weight: 500;
  color: var(--mb-text);
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding-bottom: 12px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--mb-border);
}

.section-head h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.section-head span {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.relation-none {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.empty-panel {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: center;
  padding: 38px 20px;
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

.empty-text {
  margin: 0;
  padding: 18px 0;
  font-size: 12px;
  color: var(--mb-text-muted);
  text-align: center;
}

@media (max-width: 1320px) {
  .patient-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1080px) {
  .toolbar__search {
    width: 200px;
  }

  .toolbar__count {
    margin-left: 0;
  }
}
</style>
