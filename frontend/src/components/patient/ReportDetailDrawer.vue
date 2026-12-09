<script setup>
import { computed } from 'vue'
import { UserFilled } from '@element-plus/icons-vue'
import StatusTag from '@/components/common/StatusTag.vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  report: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
</script>

<template>
  <el-drawer v-model="visible" class="report-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="report" class="drawer-head">
        <div class="drawer-head__main">
          <h2 class="drawer-head__title">{{ report.name }}</h2>
          <span class="drawer-head__meta">
            {{ report.date }} · {{ report.type }} · {{ report.source }}
          </span>
        </div>
        <StatusTag :status="report.status" />
      </div>
    </template>

    <div v-if="report" class="drawer-body">
      <section class="report-section">
        <h3>基本报告信息</h3>
        <div class="info-grid">
          <div class="info-item">
            <span>报告类型</span>
            <strong>{{ report.type }}</strong>
          </div>
          <div class="info-item">
            <span>报告日期</span>
            <strong>{{ report.date }}</strong>
          </div>
          <div class="info-item">
            <span>报告来源</span>
            <strong>{{ report.source }}</strong>
          </div>
          <div class="info-item">
            <span>报告状态</span>
            <StatusTag :status="report.status" />
          </div>
          <div v-if="report.doctor" class="info-item">
            <span>审核医生</span>
            <strong>{{ report.doctor }}</strong>
          </div>
          <div v-if="report.reviewedAt" class="info-item">
            <span>审核时间</span>
            <strong>{{ report.reviewedAt }}</strong>
          </div>
        </div>
      </section>

      <section class="report-section">
        <h3>报告摘要</h3>
        <p class="report-text">{{ report.summary }}</p>
      </section>

      <section v-if="report.participants?.length" class="report-section">
        <h3>参与会诊专家</h3>
        <div class="tag-row">
          <el-tag v-for="item in report.participants" :key="item" size="small" effect="plain" round>
            {{ item }}
          </el-tag>
        </div>
      </section>

      <section class="report-section">
        <h3>AI 辅助建议</h3>
        <ul class="advice-list">
          <li v-for="item in report.aiAdvice" :key="item">{{ item }}</li>
        </ul>
        <p class="section-note">AI 内容仅作辅助参考，不替代医生诊断。</p>
      </section>

      <section v-if="report.doctorOpinion" class="report-section">
        <h3>医生审核意见</h3>
        <div class="doctor-block">
          <div class="block-head">
            <span class="block-icon"><el-icon><UserFilled /></el-icon></span>
            <span class="block-title">{{ report.doctor || '接诊医生' }}</span>
            <span v-if="report.reviewedAt" class="block-meta">审核于 {{ report.reviewedAt }}</span>
          </div>
          <p class="block-text">{{ report.doctorOpinion }}</p>
        </div>
      </section>

      <section class="report-section">
        <h3>后续健康建议</h3>
        <ul class="advice-list">
          <li v-for="item in report.followUp" :key="item">{{ item }}</li>
        </ul>
      </section>

      <p class="drawer-note">以上报告内容为虚构演示数据，不作为真实诊疗依据。</p>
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
  min-width: 0;
}

.drawer-head__title {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--mb-text);
}

.drawer-head__meta {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.report-section h3 {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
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
  align-items: flex-start;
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

.report-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.advice-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  list-style: disc;
}

.section-note {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.doctor-block {
  padding: 14px 16px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-left: 3px solid var(--mb-border-strong);
  border-radius: var(--mb-radius-control);
}

.block-head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
}

.block-icon {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  font-size: 13px;
  color: var(--mb-text-secondary);
  background-color: var(--mb-surface);
  border-radius: 7px;
}

.block-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.block-meta {
  margin-left: auto;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.block-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}

@media (max-width: 640px) {
  .info-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
