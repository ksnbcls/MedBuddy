<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import PatientDetailDrawer from '@/components/doctor/PatientDetailDrawer.vue'
import PatientFormDialog from '@/components/doctor/PatientFormDialog.vue'
import { patientStatusOptions, patients as seedPatients } from '@/mock/doctor/patients'

const patientList = ref([...seedPatients])

const keyword = ref('')
const statusFilter = ref('')
const currentPage = ref(1)
const pageSize = 8

const filteredPatients = computed(() => {
  const kw = keyword.value.trim().toLowerCase()

  return patientList.value.filter((patient) => {
    const matchesKeyword =
      !kw ||
      patient.name.toLowerCase().includes(kw) ||
      patient.id.toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || patient.status === statusFilter.value

    return matchesKeyword && matchesStatus
  })
})

const filteredTotal = computed(() => filteredPatients.value.length)

const pagedPatients = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredPatients.value.slice(start, start + pageSize)
})

const stats = computed(() => {
  const total = patientList.value.length
  const normal = patientList.value.filter((item) => item.status === '正常').length
  const focus = patientList.value.filter((item) => item.status === '重点关注').length
  const follow = patientList.value.filter((item) => item.status === '待随访').length
  const ratio = (count) => (total === 0 ? '0%' : `${Math.round((count / total) * 100)}%`)

  return [
    {
      key: 'total',
      label: '患者总数',
      value: total,
      unit: '人',
      trend: `累计登记 ${total} 位患者`,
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

watch([keyword, statusFilter], () => {
  currentPage.value = 1
})

watch(filteredTotal, (total) => {
  const maxPage = Math.max(1, Math.ceil(total / pageSize))
  if (currentPage.value > maxPage) currentPage.value = maxPage
})

const drawerVisible = ref(false)
const activePatient = ref(null)

function openDetail(patient) {
  activePatient.value = patient
  drawerVisible.value = true
}

const formVisible = ref(false)

function openCreate() {
  formVisible.value = true
}

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
}

function formatDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

/** 与演示数据保持一致，列表中的手机号做脱敏展示 */
function maskPhone(phone) {
  return String(phone).replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2')
}

function nextPatientId() {
  const max = patientList.value.reduce((acc, item) => {
    const numeric = Number(String(item.id).slice(1))
    return Number.isFinite(numeric) ? Math.max(acc, numeric) : acc
  }, 0)

  return `P${String(max + 1).padStart(8, '0')}`
}

function handleCreate(form) {
  patientList.value = [
    {
      id: nextPatientId(),
      name: form.name,
      gender: form.gender,
      age: form.age,
      phone: maskPhone(form.phone),
      status: form.status,
      lastVisit: '—',
      registeredAt: formatDate(new Date()),
      height: '',
      weight: '',
      bloodType: '',
      address: form.address,
      medicalHistory: [],
      allergies: [],
      chronicDiseases: [],
      currentSymptoms: [],
      cases: [],
      mdtRecords: [],
    },
    ...patientList.value,
  ]

  resetFilters()
  currentPage.value = 1
  ElMessage.success('已添加到本地演示列表，未提交后端')
}
</script>

<template>
  <section class="patients mb-page">
    <PageHeader title="患者管理" description="管理患者基本资料、健康档案及历史诊疗记录">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon>
          <span>新增患者</span>
        </el-button>
      </template>
    </PageHeader>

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
            v-for="item in patientStatusOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>

        <span class="toolbar__count">共 {{ filteredTotal }} 位患者</span>
      </div>

      <el-table
        :data="pagedPatients"
        class="patient-table"
        empty-text="没有匹配的患者，试试调整搜索或筛选条件"
      >
        <el-table-column prop="id" label="患者编号" min-width="120" />
        <el-table-column prop="name" label="姓名" min-width="90">
          <template #default="{ row }">
            <span class="patient-name">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="gender" label="性别" width="70" />
        <el-table-column prop="age" label="年龄" width="80">
          <template #default="{ row }">{{ row.age }} 岁</template>
        </el-table-column>
        <el-table-column prop="phone" label="联系电话" min-width="130" />
        <el-table-column prop="lastVisit" label="最近就诊时间" min-width="160" />
        <el-table-column label="患者状态" width="110">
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

    <PatientDetailDrawer v-model="drawerVisible" :patient="activePatient" />
    <PatientFormDialog v-model="formVisible" @submit="handleCreate" />
  </section>
</template>

<style scoped>
.patients {
  padding-bottom: 8px;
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

.patient-name {
  font-weight: 500;
  color: var(--mb-text);
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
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
