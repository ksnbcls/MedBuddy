<script setup>
import { computed } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { getPatientById } from '@/mock/doctor/patients'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  record: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const patient = computed(() =>
  props.record ? getPatientById(props.record.patientId) : null,
)
</script>

<template>
  <el-drawer v-model="visible" class="record-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="record" class="drawer-head">
        <div class="drawer-head__main">
          <h2 class="drawer-head__name">{{ record.topic }}</h2>
          <span class="drawer-head__meta">{{ record.id }} · {{ record.startedAt }}</span>
        </div>
        <StatusTag :status="record.status" />
      </div>
    </template>

    <div v-if="record" class="drawer-body">
      <section class="record-section">
        <h3 class="record-section__title">患者基本信息</h3>
        <el-descriptions v-if="patient" :column="2" border>
          <el-descriptions-item label="姓名">{{ patient.name }}</el-descriptions-item>
          <el-descriptions-item label="患者编号">{{ patient.id }}</el-descriptions-item>
          <el-descriptions-item label="性别">{{ patient.gender }}</el-descriptions-item>
          <el-descriptions-item label="年龄">{{ patient.age }} 岁</el-descriptions-item>
          <el-descriptions-item label="患者状态">
            <StatusTag :status="patient.status" />
          </el-descriptions-item>
          <el-descriptions-item label="联系电话">{{ patient.phone }}</el-descriptions-item>
        </el-descriptions>
        <p v-else class="record-text">未找到关联的患者信息。</p>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">会诊主题及主诉</h3>
        <p class="record-text"><span class="record-text__label">会诊主题：</span>{{ record.topic }}</p>
        <p class="record-text"><span class="record-text__label">主诉：</span>{{ record.chiefComplaint }}</p>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">参与智能体</h3>
        <div class="agent-tags">
          <el-tag
            v-for="agent in record.agents"
            :key="agent"
            size="small"
            effect="plain"
            round
          >
            {{ agent }}
          </el-tag>
        </div>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">会诊过程时间线</h3>
        <el-timeline class="record-timeline">
          <el-timeline-item
            v-for="(step, index) in record.timeline"
            :key="`${step.time}-${index}`"
            :timestamp="step.time"
            placement="top"
          >
            <p class="timeline__title">{{ step.title }}</p>
            <p class="timeline__detail">{{ step.detail }}</p>
          </el-timeline-item>
        </el-timeline>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">智能体分析意见</h3>
        <div class="opinion-list">
          <article v-for="item in record.opinions" :key="item.agent" class="opinion-item">
            <header class="opinion-item__head">
              <span class="opinion-item__agent">{{ item.agent }}</span>
              <el-tag size="small" effect="plain" round>置信度 {{ item.confidence }}</el-tag>
            </header>
            <p class="opinion-item__text">{{ item.opinion }}</p>
          </article>
        </div>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">意见冲突及处理结果</h3>
        <div class="conflict" :class="{ 'conflict--active': record.conflict.hasConflict }">
          <el-tag
            size="small"
            effect="plain"
            :type="record.conflict.hasConflict ? 'danger' : 'success'"
            round
          >
            {{ record.conflict.hasConflict ? '存在意见分歧' : '意见一致' }}
          </el-tag>
          <p class="conflict__text"><span class="record-text__label">冲突说明：</span>{{ record.conflict.summary }}</p>
          <p class="conflict__text"><span class="record-text__label">处理结果：</span>{{ record.conflict.resolution }}</p>
        </div>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">最终综合建议</h3>
        <p class="record-text">{{ record.recommendation }}</p>
      </section>

      <section class="record-section">
        <h3 class="record-section__title">医生确认结果</h3>
        <p class="record-text">
          <el-tag
            size="small"
            effect="plain"
            :type="record.doctorConfirm.status === '已确认' ? 'success' : 'warning'"
            round
          >
            {{ record.doctorConfirm.status }}
          </el-tag>
        </p>
        <template v-if="record.doctorConfirm.confirmedAt">
          <p class="record-text">{{ record.doctorConfirm.opinion }}</p>
          <p class="record-text record-text--muted">确认时间：{{ record.doctorConfirm.confirmedAt }}</p>
        </template>
        <p v-else class="record-text record-text--muted">会诊仍在进行中，等待医生确认。</p>
      </section>

      <p class="drawer-note">以上会诊记录、智能体意见与确认结果均为虚构演示数据。</p>
    </div>
  </el-drawer>
</template>

<style scoped>
.drawer-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.drawer-head__main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.drawer-head__name {
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-head__meta {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.record-section__title {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.record-text {
  margin: 0 0 6px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--mb-text-secondary);
}

.record-text__label {
  font-weight: 500;
  color: var(--mb-text);
}

.record-text--muted {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.agent-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.record-timeline {
  padding-left: 4px;
}

.timeline__title {
  margin: 0 0 2px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.timeline__detail {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.opinion-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.opinion-item {
  padding: 12px 14px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.opinion-item__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.opinion-item__agent {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-accent);
}

.opinion-item__text {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.conflict {
  padding: 14px 16px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.conflict--active {
  border-color: var(--el-color-danger-light-7);
}

.conflict__text {
  margin: 8px 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}
</style>
