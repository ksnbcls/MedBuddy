<script setup>
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import DoctorCard from '@/components/patient/DoctorCard.vue'
import DoctorProfileDrawer from '@/components/patient/DoctorProfileDrawer.vue'
import { doctorDepartments, doctors, getDoctorById } from '@/mock/patient/doctors'
import { useAuthStore } from '@/stores/auth'
import { useDoctorRelationsStore } from '@/stores/doctorRelations'
import { useReportsStore } from '@/stores/reports'

const authStore = useAuthStore()
const relationsStore = useDoctorRelationsStore()
const reportsStore = useReportsStore()
const patientId = computed(() => authStore.user?.patientId)

const activeTab = ref('mine')
const keyword = ref('')
const departmentFilter = ref('')
const drawerVisible = ref(false)
const activeDoctor = ref(null)
const activeRelation = ref(null)

const myDoctors = computed(() => relationsStore.getAcceptedDoctors(patientId.value))
const applications = computed(() => relationsStore.getPatientApplications(patientId.value))
const invitations = computed(() => relationsStore.getDoctorInvitations(patientId.value))

const tabs = computed(() => [
  { key: 'mine', label: '我的医生', count: myDoctors.value.length },
  { key: 'search', label: '查找医生', count: 0 },
  { key: 'applications', label: '我的申请', count: applications.value.length },
  { key: 'invitations', label: '医生邀请', count: invitations.value.length },
])

const filteredDoctors = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return doctors.filter((doctor) => {
    const matchesKeyword =
      !kw ||
      doctor.name.toLowerCase().includes(kw) ||
      doctor.id.toLowerCase().includes(kw)
    const matchesDepartment =
      !departmentFilter.value || doctor.department === departmentFilter.value
    return matchesKeyword && matchesDepartment
  })
})

function relationFor(doctorId) {
  return relationsStore.latestForDoctor(patientId.value, doctorId)
}

function openDoctor(doctor, relation = null) {
  activeDoctor.value = doctor
  activeRelation.value = relation
  drawerVisible.value = true
}

function resultNote(relation) {
  if (relation.status === 'accepted') return '对方已接受，已加入我的医生'
  if (relation.status === 'rejected') return '对方未接受该申请'
  if (relation.status === 'cancelled') return '您已撤销该申请'
  return ''
}

function searchActionLabel(relation) {
  if (!relation) return ''
  if (relation.status === 'accepted') return '已关联'
  if (relation.status === 'pending') {
    return relation.initiator === 'doctor' ? '待处理邀请' : '审核中'
  }
  return ''
}

async function applyDoctor(doctor) {
  try {
    await ElMessageBox.confirm(
      `确定向「${doctor.name}」发送添加申请吗？申请需医生确认后生效。`,
      '申请添加医生',
      {
        confirmButtonText: '发送申请',
        cancelButtonText: '取消',
        type: 'info',
      },
    )
  } catch {
    return
  }

  relationsStore.applyToDoctor({
    patientId: patientId.value,
    doctorId: doctor.id,
    message: '患者申请添加医生，希望获得持续的健康管理建议。',
  })
  ElMessage.success('申请已发送，等待医生确认')
}

async function cancelApplication(relation) {
  try {
    await ElMessageBox.confirm('确定撤销这条医生关联申请吗？', '撤销申请', {
      confirmButtonText: '确认撤销',
      cancelButtonText: '再想想',
      type: 'warning',
    })
  } catch {
    return
  }

  if (relationsStore.cancelApplication(relation.id)) {
    ElMessage.success('申请已撤销')
  }
}

async function acceptInvitation(relation) {
  try {
    await ElMessageBox.confirm('接受后该医生将加入我的医生列表。', '接受医生邀请', {
      confirmButtonText: '接受邀请',
      cancelButtonText: '拒绝',
      type: 'info',
    })
  } catch {
    return
  }

  if (relationsStore.acceptInvitation(relation.id)) {
    reportsStore.onRelationAccepted(patientId.value, relation.doctorId)
    ElMessage.success('已接受邀请，医生已加入我的医生')
    activeTab.value = 'mine'
  }
}

async function rejectInvitation(relation) {
  try {
    await ElMessageBox.confirm('确定拒绝该医生的关联邀请吗？', '拒绝医生邀请', {
      confirmButtonText: '确认拒绝',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  if (relationsStore.rejectInvitation(relation.id)) {
    ElMessage.success('已拒绝医生邀请')
  }
}
</script>

<template>
  <section class="patient-doctors mb-page">
    <PageHeader title="我的医生" description="管理已关联医生，查找医生并处理关联申请与邀请">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <div class="doctor-tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="doctor-tab"
        :class="{ 'doctor-tab--active': activeTab === tab.key }"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
        <span v-if="tab.count" class="doctor-tab__count">{{ tab.count }}</span>
      </button>
    </div>

    <template v-if="activeTab === 'mine'">
      <div v-if="myDoctors.length" class="doctor-grid">
        <DoctorCard
          v-for="item in myDoctors"
          :key="item.relation.id"
          :doctor="item.doctor"
          :relation="item.relation"
          context="mine"
          @view="openDoctor(item.doctor, item.relation)"
        />
      </div>
      <section v-else class="mb-panel empty-panel">
        <p class="empty-panel__title">还没有关联医生</p>
        <p class="empty-panel__desc">可以查找医生并发送添加申请，或等待医生向您发送邀请。</p>
        <el-button type="primary" plain @click="activeTab = 'search'">去查找医生</el-button>
      </section>
    </template>

    <template v-else-if="activeTab === 'search'">
      <section class="mb-panel search-panel">
        <div class="search-toolbar">
          <el-input
            v-model="keyword"
            class="search-toolbar__input"
            placeholder="搜索医生姓名 / 医生编号"
            clearable
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-select
            v-model="departmentFilter"
            class="search-toolbar__select"
            placeholder="全部科室"
            clearable
          >
            <el-option
              v-for="item in doctorDepartments"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
          <el-button text type="primary" @click="keyword = ''; departmentFilter = ''">
            重置
          </el-button>
          <span class="search-toolbar__count">共 {{ filteredDoctors.length }} 位医生</span>
        </div>

        <div v-if="filteredDoctors.length" class="doctor-grid">
          <DoctorCard
            v-for="doctor in filteredDoctors"
            :key="doctor.id"
            :doctor="doctor"
            :relation="relationFor(doctor.id)"
            context="search"
            @view="openDoctor(doctor, relationFor(doctor.id))"
          >
            <template #actions>
              <el-button
                v-if="!relationFor(doctor.id) || ['rejected', 'cancelled'].includes(relationFor(doctor.id).status)"
                type="primary"
                size="small"
                @click="applyDoctor(doctor)"
              >
                申请添加
              </el-button>
              <el-button
                v-else-if="relationFor(doctor.id).status === 'pending' && relationFor(doctor.id).initiator === 'doctor'"
                size="small"
                @click="activeTab = 'invitations'"
              >
                处理邀请
              </el-button>
              <el-button v-else size="small" disabled>
                {{ searchActionLabel(relationFor(doctor.id)) }}
              </el-button>
            </template>
          </DoctorCard>
        </div>

        <div v-else class="empty-search">
          <p class="empty-panel__title">没有找到匹配的医生</p>
          <p class="empty-panel__desc">试试更换医生姓名、编号或科室筛选条件。</p>
        </div>
      </section>
    </template>

    <template v-else-if="activeTab === 'applications'">
      <div v-if="applications.length" class="doctor-grid">
        <DoctorCard
          v-for="relation in applications"
          :key="relation.id"
          :doctor="getDoctorById(relation.doctorId)"
          :relation="relation"
          context="application"
          @view="openDoctor(getDoctorById(relation.doctorId), relation)"
        >
          <template #actions>
            <el-button
              v-if="relation.status === 'pending'"
              type="danger"
              plain
              size="small"
              @click="cancelApplication(relation)"
            >
              撤销申请
            </el-button>
            <span v-else class="result-note">{{ resultNote(relation) }}</span>
          </template>
        </DoctorCard>
      </div>
      <section v-else class="mb-panel empty-panel">
        <p class="empty-panel__title">暂无关联申请</p>
        <p class="empty-panel__desc">主动申请添加医生后，可以在这里查看审核进度。</p>
      </section>
    </template>

    <template v-else>
      <div v-if="invitations.length" class="doctor-grid">
        <DoctorCard
          v-for="relation in invitations"
          :key="relation.id"
          :doctor="getDoctorById(relation.doctorId)"
          :relation="relation"
          context="invitation"
          @view="openDoctor(getDoctorById(relation.doctorId), relation)"
        >
          <template #actions>
            <template v-if="relation.status === 'pending'">
              <el-button size="small" @click="rejectInvitation(relation)">拒绝</el-button>
              <el-button type="primary" size="small" @click="acceptInvitation(relation)">
                接受邀请
              </el-button>
            </template>
            <span v-else class="result-note">
              {{ relation.status === 'accepted' ? '已接受邀请' : '已拒绝邀请' }}
            </span>
          </template>
        </DoctorCard>
      </div>
      <section v-else class="mb-panel empty-panel">
        <p class="empty-panel__title">暂无医生邀请</p>
        <p class="empty-panel__desc">医生向您发送关联邀请后，会显示在这里。</p>
      </section>
    </template>

    <DoctorProfileDrawer
      v-model="drawerVisible"
      :doctor="activeDoctor"
      :relation="activeRelation"
    />
  </section>
</template>

<style scoped>
.patient-doctors {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}

.doctor-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 5px;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.doctor-tab {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 7px 14px;
  font-size: 12px;
  color: var(--mb-text-secondary);
  background-color: transparent;
  border-radius: 6px;
}

.doctor-tab:hover {
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
}

.doctor-tab--active {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.doctor-tab__count {
  min-width: 16px;
  padding: 0 4px;
  font-size: 10px;
  line-height: 16px;
  color: var(--mb-text-muted);
  text-align: center;
  background-color: var(--mb-surface-muted);
  border-radius: 999px;
}

.doctor-tab--active .doctor-tab__count {
  color: var(--mb-accent);
  background-color: var(--mb-surface);
}

.doctor-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
}

.search-panel {
  padding: 18px 20px 20px;
}

.search-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 16px;
}

.search-toolbar__input {
  width: 260px;
}

.search-toolbar__select {
  width: 160px;
}

.search-toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.empty-panel,
.empty-search {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: center;
  padding: 42px 20px;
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

.empty-panel .el-button {
  margin-top: 6px;
}

.result-note {
  font-size: 11px;
  color: var(--mb-text-muted);
}

@media (max-width: 1080px) {
  .search-toolbar__count {
    margin-left: 0;
  }
}

@media (max-width: 720px) {
  .doctor-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .search-toolbar__input {
    width: 100%;
  }
}
</style>
