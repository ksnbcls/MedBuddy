<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CircleCheckFilled } from '@element-plus/icons-vue'
import { doctors, getDoctorById } from '@/mock/patient/doctors'
import { useDoctorRelationsStore } from '@/stores/doctorRelations'
import { useReportsStore } from '@/stores/reports'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  reportId: { type: String, default: '' },
  patientId: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'updated'])

const reportsStore = useReportsStore()
const relationsStore = useDoctorRelationsStore()
const selectedDoctorId = ref('')
const departmentFilter = ref('')

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const report = computed(() => reportsStore.getReportById(props.reportId))
const activeTask = computed(() => reportsStore.getActiveReviewTask(report.value))
const acceptedDoctors = computed(() =>
  relationsStore.getAcceptedDoctors(props.patientId).map((item) => item.doctor),
)
const recommendedDoctors = computed(() => {
  const department = report.value?.department
  const matched = doctors.filter((doctor) => doctor.department === department)
  const source = matched.length ? matched : doctors
  return source.slice(0, 4)
})
const candidates = computed(() =>
  acceptedDoctors.value.length ? acceptedDoctors.value : recommendedDoctors.value,
)
const departmentOptions = computed(() => [
  ...new Set(candidates.value.map((doctor) => doctor.department).filter(Boolean)),
])
const visibleCandidates = computed(() =>
  departmentFilter.value
    ? candidates.value.filter((doctor) => doctor.department === departmentFilter.value)
    : candidates.value,
)
const hasAcceptedRelation = computed(() => acceptedDoctors.value.length > 0)
const selectedDoctor = computed(() => getDoctorById(selectedDoctorId.value))
const selectedRelation = computed(() =>
  selectedDoctorId.value
    ? relationsStore.latestForDoctor(props.patientId, selectedDoctorId.value)
    : null,
)
const pendingDoctorInvitation = computed(
  () =>
    selectedRelation.value?.status === 'pending' &&
    selectedRelation.value.initiator === 'doctor',
)

const taskLabelMap = {
  pending_accept: '等待医生接受审核任务',
  accepted: '医生已接受，正在审核',
  rejected: '医生已拒绝审核任务',
  completed: '审核任务已完成',
  cancelled: '审核任务已取消',
}

function taskLabel(task) {
  return task ? taskLabelMap[task.status] ?? task.status : ''
}

watch(
  () => [props.modelValue, props.reportId],
  () => {
    if (!props.modelValue) return
    departmentFilter.value = ''
    selectedDoctorId.value =
      activeTask.value?.doctorId ||
      report.value?.preferredReviewerId ||
      candidates.value[0]?.id ||
      ''
  },
  { immediate: true },
)

watch(visibleCandidates, (list) => {
  if (!list.some((doctor) => doctor.id === selectedDoctorId.value)) {
    selectedDoctorId.value = list[0]?.id || ''
  }
})

async function confirmSelection() {
  if (!selectedDoctorId.value || !selectedDoctor.value) {
    ElMessage.warning('请选择一位审核医生')
    return
  }
  if (report.value?.status === 'returned') {
    ElMessage.warning('报告已被退回修改，请等待医生重新提交审核')
    return
  }

  if (pendingDoctorInvitation.value) {
    try {
      await ElMessageBox.confirm(
        `「${selectedDoctor.value.name}」已向您发出医患关联邀请。接受邀请后将直接建立关联并生成审核任务。`,
        '接受关联邀请并继续',
        {
          confirmButtonText: '接受并生成审核任务',
          cancelButtonText: '取消',
          type: 'info',
        },
      )
    } catch {
      return
    }
    if (!relationsStore.acceptInvitation(selectedRelation.value.id)) {
      ElMessage.error('接受关联邀请失败')
      return
    }
    reportsStore.requestReviewer(
      props.reportId,
      selectedDoctorId.value,
      '患者选择您作为 AI 问诊报告审核医生。',
    )
    ElMessage.success('已建立医患关联，审核任务已生成')
    visible.value = false
    emit('updated')
    return
  }

  const result = reportsStore.requestReviewer(
    props.reportId,
    selectedDoctorId.value,
    '患者选择您作为 AI 问诊报告审核医生，请接受医患关联后处理审核任务。',
  )

  if (result.ok) {
    ElMessage.success('审核医生已选择，等待医生接受审核任务')
    visible.value = false
  } else if (result.reason === 'relation_pending') {
    ElMessage.success('已发起医患关联申请，医生接受后将生成正式审核任务')
    visible.value = false
  } else if (result.reason === 'relation_invitation_pending') {
    ElMessage.info('该医生已向您发出关联邀请，请先接受邀请')
  } else if (result.reason === 'invalid_status') {
    ElMessage.warning('当前报告状态不允许更换审核医生')
  } else {
    ElMessage.error('提交审核医生失败，请稍后重试')
  }
  emit('updated')
}
</script>

<template>
  <el-dialog v-model="visible" title="选择报告审核医生" width="680px" :append-to-body="false">
    <div v-if="report" class="reviewer-dialog">
      <section class="reviewer-summary">
        <div>
          <h3>{{ report.title }}</h3>
          <p>{{ report.reportId }} · AI 问诊报告</p>
        </div>
        <el-tag v-if="activeTask" :type="activeTask.status === 'rejected' ? 'danger' : 'warning'" effect="plain" round>
          {{ taskLabel(activeTask) }}
        </el-tag>
        <el-tag v-else type="info" effect="plain" round>尚未分配审核医生</el-tag>
      </section>

      <el-alert
        v-if="report.status === 'returned'"
        type="warning"
        :closable="false"
        show-icon
        title="报告当前已退回修改"
        description="请等待医生修改并重新提交审核，暂不需要重新支付。"
      />

      <el-alert
        v-else-if="hasAcceptedRelation"
        type="info"
        :closable="false"
        show-icon
        title="从我的关联医生中选择"
        description="选择后会生成待医生接受的审核任务；更换医生时，原审核任务会保留在历史记录中。"
      />

      <el-alert
        v-else
        type="warning"
        :closable="false"
        show-icon
        title="您当前还没有关联医生"
        description="以下为系统按问诊涉及科室推荐的医生。推荐不代表自动建立医患关系，选择后需要医生接受您的关联申请，才会生成正式审核任务。"
      />

      <div v-if="candidates.length" class="reviewer-filter">
        <span class="reviewer-filter__label">按科室筛选</span>
        <el-select
          v-model="departmentFilter"
          class="reviewer-filter__select"
          placeholder="全部科室"
          clearable
        >
          <el-option
            v-for="department in departmentOptions"
            :key="department"
            :label="department"
            :value="department"
          />
        </el-select>
      </div>

      <section v-if="visibleCandidates.length" class="doctor-options">
        <button
          v-for="doctor in visibleCandidates"
          :key="doctor.id"
          type="button"
          class="doctor-option"
          :class="{ 'doctor-option--active': selectedDoctorId === doctor.id }"
          @click="selectedDoctorId = doctor.id"
        >
          <span class="doctor-avatar">{{ doctor.name.slice(0, 1) }}</span>
          <span class="doctor-main">
            <span class="doctor-name">
              {{ doctor.name }}
              <el-tag size="small" effect="plain" round>{{ doctor.title }}</el-tag>
            </span>
            <span class="doctor-meta">{{ doctor.department }} · {{ doctor.hospital }}</span>
            <span class="doctor-intro">{{ doctor.intro }}</span>
          </span>
          <el-icon v-if="selectedDoctorId === doctor.id" class="doctor-check">
            <CircleCheckFilled />
          </el-icon>
        </button>
      </section>

      <div v-else class="reviewer-empty">
        暂无可推荐医生，请先前往“我的医生”查找并关联医生。
      </div>

      <el-alert
        v-if="pendingDoctorInvitation"
        type="success"
        :closable="false"
        show-icon
        :title="`${selectedDoctor?.name} 已向您发出关联邀请`"
        description="接受邀请后将建立正式医患关联，并立即生成报告审核任务。"
      />

      <p v-if="activeTask" class="reviewer-note">
        当前审核医生：{{ getDoctorById(activeTask.doctorId)?.name || activeTask.doctorId }}。
        选择其他医生后，原审核任务会标记为已取消并保留历史。
      </p>
    </div>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button
        type="primary"
        :disabled="!selectedDoctorId || report?.status === 'returned'"
        @click="confirmSelection"
      >
        {{ pendingDoctorInvitation ? '接受邀请并继续' : activeTask ? '更换审核医生' : '确认选择' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.reviewer-dialog {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.reviewer-summary {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 14px 16px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.reviewer-summary h3 {
  margin: 0;
  font-size: 15px;
  color: var(--mb-text);
}

.reviewer-summary p {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.reviewer-filter {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.reviewer-filter__label {
  flex: none;
  font-size: 12px;
  color: var(--mb-text-secondary);
}

.reviewer-filter__select {
  flex: 1;
}

.doctor-options {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.doctor-option {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 14px;
  text-align: left;
  cursor: pointer;
  background-color: var(--mb-surface);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.doctor-option:hover,
.doctor-option--active {
  border-color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.doctor-avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-accent);
  background-color: var(--mb-surface-muted);
  border-radius: 50%;
}

.doctor-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.doctor-name {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.doctor-meta {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.doctor-intro {
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-secondary);
}

.doctor-check {
  flex: none;
  color: var(--mb-accent);
}

.reviewer-empty {
  padding: 24px;
  font-size: 13px;
  color: var(--mb-text-muted);
  text-align: center;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.reviewer-note {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}
</style>
