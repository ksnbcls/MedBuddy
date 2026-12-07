<script setup>
import { computed, ref, watch } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  patient: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue'])

const activeTab = ref('basic')

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

watch(
  () => props.modelValue,
  (open) => {
    if (open) activeTab.value = 'basic'
  },
)
</script>

<template>
  <el-drawer v-model="visible" class="patient-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="patient" class="drawer-head">
        <div class="drawer-head__main">
          <h2 class="drawer-head__name">{{ patient.name }}</h2>
          <span class="drawer-head__id">{{ patient.id }}</span>
        </div>
        <StatusTag :status="patient.status" />
      </div>
    </template>

    <div v-if="patient" class="drawer-body">
      <el-tabs v-model="activeTab" class="drawer-tabs">
        <el-tab-pane label="基本信息" name="basic">
          <el-descriptions :column="2" border>
            <el-descriptions-item label="姓名">{{ patient.name }}</el-descriptions-item>
            <el-descriptions-item label="性别">{{ patient.gender }}</el-descriptions-item>
            <el-descriptions-item label="年龄">{{ patient.age }} 岁</el-descriptions-item>
            <el-descriptions-item label="联系电话">{{ patient.phone }}</el-descriptions-item>
            <el-descriptions-item label="身高">{{ patient.height || '—' }}</el-descriptions-item>
            <el-descriptions-item label="体重">{{ patient.weight || '—' }}</el-descriptions-item>
            <el-descriptions-item label="血型">{{ patient.bloodType || '—' }}</el-descriptions-item>
            <el-descriptions-item label="登记时间">{{ patient.registeredAt }}</el-descriptions-item>
            <el-descriptions-item label="地址" :span="2">
              {{ patient.address || '—' }}
            </el-descriptions-item>
            <el-descriptions-item label="最近就诊" :span="2">
              {{ patient.lastVisit || '—' }}
            </el-descriptions-item>
          </el-descriptions>
        </el-tab-pane>

        <el-tab-pane label="健康档案" name="health">
          <div class="health-grid">
            <section class="health-block">
              <h3 class="health-block__title">既往病史</h3>
              <div class="health-block__tags">
                <el-tag v-for="item in patient.medicalHistory" :key="item" size="small" effect="plain">
                  {{ item }}
                </el-tag>
                <span v-if="!patient.medicalHistory.length" class="health-block__empty">无</span>
              </div>
            </section>

            <section class="health-block">
              <h3 class="health-block__title">过敏史</h3>
              <div class="health-block__tags">
                <el-tag
                  v-for="item in patient.allergies"
                  :key="item"
                  size="small"
                  effect="plain"
                  type="danger"
                >
                  {{ item }}
                </el-tag>
                <span v-if="!patient.allergies.length" class="health-block__empty">无</span>
              </div>
            </section>

            <section class="health-block">
              <h3 class="health-block__title">慢性疾病</h3>
              <div class="health-block__tags">
                <el-tag
                  v-for="item in patient.chronicDiseases"
                  :key="item"
                  size="small"
                  effect="plain"
                  type="warning"
                >
                  {{ item }}
                </el-tag>
                <span v-if="!patient.chronicDiseases.length" class="health-block__empty">无</span>
              </div>
            </section>

            <section class="health-block">
              <h3 class="health-block__title">当前症状</h3>
              <div class="health-block__tags">
                <el-tag
                  v-for="item in patient.currentSymptoms"
                  :key="item"
                  size="small"
                  effect="plain"
                >
                  {{ item }}
                </el-tag>
                <span v-if="!patient.currentSymptoms.length" class="health-block__empty">无</span>
              </div>
            </section>
          </div>
        </el-tab-pane>

        <el-tab-pane label="历史病例" name="cases">
          <el-table :data="patient.cases" size="small" empty-text="暂无病例记录">
            <el-table-column prop="name" label="病例名称" min-width="140" />
            <el-table-column prop="diagnosis" label="诊断结果" min-width="200" />
            <el-table-column prop="visitTime" label="就诊时间" width="120" />
            <el-table-column label="病例状态" width="100">
              <template #default="{ row }">
                <StatusTag :status="row.status" />
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="AI 会诊记录" name="mdt">
          <div class="mdt-list">
            <article v-for="record in patient.mdtRecords" :key="record.id" class="mdt-item">
              <div class="mdt-item__head">
                <span class="mdt-item__id">{{ record.id }}</span>
                <span class="mdt-item__time">{{ record.time }}</span>
                <StatusTag :status="record.status" />
              </div>

              <div class="mdt-item__agents">
                <span class="mdt-item__label">参与智能体</span>
                <el-tag
                  v-for="agent in record.agents"
                  :key="agent"
                  size="small"
                  effect="plain"
                  round
                  >{{ agent }}</el-tag
                >
              </div>

              <p class="mdt-item__suggestion">
                <span class="mdt-item__label">综合建议</span>{{ record.suggestion }}
              </p>
            </article>

            <p v-if="!patient.mdtRecords.length" class="drawer-empty">暂无 AI 会诊记录</p>
          </div>
        </el-tab-pane>
      </el-tabs>

      <p class="drawer-note">以上患者信息、健康档案、病例与会诊记录均为虚构演示数据。</p>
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
  gap: 10px;
  align-items: baseline;
  min-width: 0;
}

.drawer-head__name {
  font-size: 18px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-head__id {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.drawer-tabs :deep(.el-tabs__item) {
  font-size: 14px;
}

.drawer-tabs :deep(.el-tabs__item.is-active) {
  color: var(--mb-accent);
}

.drawer-tabs :deep(.el-tabs__active-bar) {
  background-color: var(--mb-accent);
}

.drawer-tabs :deep(.el-descriptions__label) {
  width: 92px;
  color: var(--mb-text-secondary);
}

.health-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.health-block {
  padding: 14px 16px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.health-block__title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.health-block__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.health-block__empty {
  font-size: 13px;
  color: var(--mb-text-muted);
}

.mdt-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.mdt-item {
  padding: 16px 18px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.mdt-item__head {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 10px;
}

.mdt-item__id {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.mdt-item__time {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mdt-item__agents {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.mdt-item__label {
  margin-right: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.mdt-item__suggestion {
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.drawer-empty {
  margin: 0;
  font-size: 13px;
  color: var(--mb-text-muted);
}

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}

@media (max-width: 820px) {
  .health-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
