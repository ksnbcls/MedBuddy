<script setup>
import { computed } from 'vue'
import { useReportsStore } from '@/stores/reports'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  reportId: { type: String, default: '' },
  patientId: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])
const reportsStore = useReportsStore()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const report = computed(() =>
  reportsStore.getPublishedReportById(props.reportId, props.patientId),
)

function typeLabel(type) {
  return type === 'ai_consultation' ? 'AI 问诊报告' : 'MDT 会诊报告'
}
</script>

<template>
  <el-drawer v-model="visible" class="patient-report-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="report" class="drawer-head">
        <div>
          <h2>{{ report.title }}</h2>
          <span>{{ report.reportId }} · {{ typeLabel(report.reportType) }}</span>
        </div>
        <el-tag type="success" effect="plain" round>已发布</el-tag>
      </div>
      <div v-else class="drawer-head">
        <h2>报告详情</h2>
      </div>
    </template>

    <div v-if="report" class="drawer-body">
      <div class="info-grid">
        <div class="info-item">
          <span>报告类型</span>
          <strong>{{ typeLabel(report.reportType) }}</strong>
        </div>
        <div class="info-item">
          <span>报告版本</span>
          <strong>v{{ report.version }}</strong>
        </div>
        <div class="info-item">
          <span>签发时间</span>
          <strong>{{ report.publishedAt }}</strong>
        </div>
        <div class="info-item">
          <span>签发医生</span>
          <strong>{{ report.reviewerId || '—' }}</strong>
        </div>
      </div>

      <section class="content-block">
        <h3>报告摘要</h3>
        <p>{{ report.content.summary }}</p>
      </section>

      <section v-for="section in report.content.sections" :key="section.key">
        <h3>{{ section.title }}</h3>
        <ul>
          <li v-for="item in section.items" :key="item">{{ item }}</li>
        </ul>
      </section>

      <section v-if="report.content.advice.length">
        <h3>医生建议</h3>
        <ul>
          <li v-for="item in report.content.advice" :key="item">{{ item }}</li>
        </ul>
      </section>

      <section>
        <h3>结论</h3>
        <p class="content-text">{{ report.content.conclusion }}</p>
      </section>

      <section v-if="report.content.followUp.length">
        <h3>随访计划</h3>
        <ul>
          <li v-for="item in report.content.followUp" :key="item">{{ item }}</li>
        </ul>
      </section>

      <p class="drawer-note">
        该报告已由医生审核并正式签发。AI 内部推理、医生审核意见与内部操作记录不会向患者展示。
      </p>
    </div>

    <div v-else class="report-unavailable">
      <p>该报告尚未正式签发，或不属于当前患者，暂不可查看完整内容。</p>
      <el-button type="primary" plain @click="visible = false">返回报告列表</el-button>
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

.drawer-head h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-head span {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 24px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.info-item span {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.info-item strong {
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

h3 {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

p,
ul {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

ul {
  padding-left: 18px;
}

.content-block {
  padding: 12px 14px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.content-text {
  white-space: pre-wrap;
}

.drawer-note {
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}

.report-unavailable {
  display: flex;
  flex-direction: column;
  gap: 12px;
  align-items: flex-start;
  padding: 24px 0;
  font-size: 13px;
  color: var(--mb-text-muted);
}

@media (max-width: 640px) {
  .info-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
