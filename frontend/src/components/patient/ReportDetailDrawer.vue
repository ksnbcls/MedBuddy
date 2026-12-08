<script setup>
import { computed } from 'vue'
import { Cpu, UserFilled } from '@element-plus/icons-vue'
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

const indicatorType = { 正常: 'success', 偏高: 'danger', 偏低: 'warning', 异常: 'danger' }

function rowClassName({ row }) {
  return row.status === '正常' ? '' : 'indicator-row--abnormal'
}
</script>

<template>
  <el-drawer v-model="visible" class="report-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="report" class="drawer-head">
        <div class="drawer-head__main">
          <h2 class="drawer-head__title">{{ report.name }}</h2>
          <span class="drawer-head__meta">
            {{ report.examDate }} · {{ report.type }} · {{ report.department }}
          </span>
        </div>
        <StatusTag :status="report.status" />
      </div>
    </template>

    <div v-if="report" class="drawer-body">
      <section class="report-section">
        <h3>基本检查信息</h3>
        <div class="info-grid">
          <div class="info-item">
            <span>检查日期</span>
            <strong>{{ report.examDate }}</strong>
          </div>
          <div class="info-item">
            <span>检查类型</span>
            <strong>{{ report.type }}</strong>
          </div>
          <div class="info-item">
            <span>所属科室</span>
            <strong>{{ report.department }}</strong>
          </div>
          <div class="info-item">
            <span>检查机构</span>
            <strong>{{ report.examOrg }}</strong>
          </div>
          <div class="info-item">
            <span>报告编号</span>
            <strong>{{ report.reportNo }}</strong>
          </div>
          <div class="info-item">
            <span>报告状态</span>
            <StatusTag :status="report.status" />
          </div>
        </div>
      </section>

      <section class="report-section">
        <h3>检查指标</h3>
        <el-table :data="report.indicators" size="small" :row-class-name="rowClassName">
          <el-table-column prop="name" label="指标名称" min-width="150" />
          <el-table-column prop="value" label="结果" min-width="130" />
          <el-table-column prop="reference" label="参考范围" min-width="150" />
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="indicatorType[row.status]" size="small" effect="plain" round>
                {{ row.status }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
        <p class="section-note">标注异常的项目建议结合临床情况，由医生进一步判断。</p>
      </section>

      <section class="report-section">
        <h3>AI 辅助解读</h3>
        <div class="ai-block">
          <div class="block-head">
            <span class="block-icon block-icon--ai"><el-icon><Cpu /></el-icon></span>
            <span class="block-title">AI 辅助解读</span>
            <el-tag size="small" effect="plain" round>仅供参考</el-tag>
          </div>
          <p class="block-text">{{ report.aiSummary }}</p>
          <p class="block-note">AI 解读由演示数据生成，不作为诊断依据。</p>
        </div>
      </section>

      <section class="report-section">
        <h3>医生审核意见</h3>
        <div class="doctor-block">
          <div class="block-head">
            <span class="block-icon"><el-icon><UserFilled /></el-icon></span>
            <span class="block-title">{{ report.doctor }}</span>
            <span class="block-meta">审核于 {{ report.reviewedAt }}</span>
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

.drawer-body :deep(.el-table) {
  background-color: transparent;
}

.drawer-body :deep(.el-table__body .indicator-row--abnormal td.el-table__cell) {
  background-color: var(--el-color-danger-light-9);
}

.section-note {
  margin: 8px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--mb-text-muted);
}

.ai-block,
.doctor-block {
  padding: 14px 16px;
  border-radius: var(--mb-radius-control);
}

.ai-block {
  background-color: var(--mb-accent-soft);
  border-left: 3px solid var(--mb-accent);
}

.doctor-block {
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-left: 3px solid var(--mb-border-strong);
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

.block-icon--ai {
  color: var(--mb-accent);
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

.block-note {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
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
