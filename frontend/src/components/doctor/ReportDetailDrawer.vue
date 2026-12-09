<script setup>
import { computed, ref, watch } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { getPatientById } from '@/mock/doctor/patients'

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

const emit = defineEmits(['update:modelValue', 'review'])

const opinion = ref('')
const opinionError = ref('')

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const patient = computed(() =>
  props.report ? getPatientById(props.report.patientId) : null,
)

const isPending = computed(() => props.report?.status === '待审核')

watch(
  () => props.report?.id,
  () => {
    opinion.value = ''
    opinionError.value = ''
  },
)

function submitReview(status) {
  if (!props.report || props.report.status !== '待审核') return

  if (!opinion.value.trim()) {
    opinionError.value = '请填写审核意见后再提交'
    return
  }

  opinionError.value = ''
  emit('review', {
    id: props.report.id,
    status,
    opinion: opinion.value.trim(),
  })
}
</script>

<template>
  <el-drawer v-model="visible" class="report-drawer" size="760px" :append-to-body="false">
    <template #header>
      <div v-if="report" class="drawer-head">
        <div class="drawer-head__main">
          <h2 class="drawer-head__name">{{ report.name }}</h2>
          <span class="drawer-head__meta">
            {{ report.id }} · 会诊任务 {{ report.mdtId }} · {{ report.department }}
          </span>
        </div>
        <StatusTag :status="report.status" />
      </div>
    </template>

    <div v-if="report" class="drawer-body">
      <section class="report-section">
        <h3 class="report-section__title">患者基本信息</h3>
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
        <p v-else class="report-text">未找到关联的患者信息。</p>
      </section>

      <section class="report-section">
        <h3 class="report-section__title">主诉及会诊摘要</h3>
        <p class="report-text"><span class="report-text__label">主诉：</span>{{ report.chiefComplaint }}</p>
        <p class="report-text"><span class="report-text__label">会诊摘要：</span>{{ report.caseSummary }}</p>
      </section>

      <section class="report-section">
        <h3 class="report-section__title">参与专家</h3>
        <div class="tag-row">
          <el-tag v-for="item in report.participants" :key="item" size="small" effect="plain" round>
            {{ item }}
          </el-tag>
        </div>
      </section>

      <section class="report-section">
        <h3 class="report-section__title">专科智能体意见</h3>
        <div class="ai-list">
          <article v-for="item in report.specialistOpinions" :key="item.agent" class="ai-item">
            <header class="ai-item__head">
              <span class="ai-item__agent">{{ item.agent }}</span>
              <el-tag size="small" effect="plain" round>AI 辅助意见</el-tag>
            </header>
            <p class="ai-item__opinion">{{ item.opinion }}</p>
          </article>
        </div>
      </section>

      <section class="report-section">
        <h3 class="report-section__title">医生讨论要点</h3>
        <ul class="discussion-list">
          <li v-for="item in report.doctorDiscussion" :key="item">{{ item }}</li>
        </ul>
      </section>

      <section class="report-section">
        <h3 class="report-section__title">综合会诊结论</h3>
        <p class="report-text">{{ report.conclusion }}</p>
      </section>

      <section class="report-section">
        <h3 class="report-section__title">风险提示</h3>
        <ul class="discussion-list">
          <li v-for="item in report.risks" :key="item">{{ item }}</li>
        </ul>
      </section>

      <section class="report-section">
        <h3 class="report-section__title">随访建议</h3>
        <ul class="discussion-list">
          <li v-for="item in report.followUp" :key="item">{{ item }}</li>
        </ul>
      </section>

      <section class="report-section review">
        <h3 class="report-section__title">审核意见</h3>

        <template v-if="isPending">
          <el-input
            v-model="opinion"
            type="textarea"
            :rows="3"
            maxlength="200"
            show-word-limit
            placeholder="请填写审核意见（必填）"
          />
          <p v-if="opinionError" class="review__error">{{ opinionError }}</p>

          <div class="review__actions">
            <el-button type="success" @click="submitReview('已通过')">审核通过</el-button>
            <el-button type="danger" @click="submitReview('已驳回')">审核驳回</el-button>
          </div>
        </template>

        <template v-else>
          <p class="review__done">
            该报告已完成审核（{{ report.reviewedAt }}），不可重复审核。
          </p>
          <p class="review__opinion">{{ report.reviewOpinion }}</p>
        </template>
      </section>

      <p class="drawer-note">以上报告、AI 意见与审核记录均为虚构演示数据。</p>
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

.report-section__title {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.report-text {
  margin: 0 0 6px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--mb-text-secondary);
}

.report-text__label {
  color: var(--mb-text);
  font-weight: 500;
}

.ai-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-item {
  padding: 12px 14px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.ai-item__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.ai-item__agent {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-accent);
}

.ai-item__opinion {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.evidence-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
  list-style: decimal;
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.discussion-list {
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

.review {
  padding-top: 16px;
  border-top: 1px solid var(--mb-border);
}

.review__error {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--el-color-danger);
}

.review__actions {
  display: flex;
  gap: 10px;
  margin-top: 14px;
}

.review__done {
  margin: 0 0 8px;
  font-size: 13px;
  color: var(--mb-text-muted);
}

.review__opinion {
  margin: 0;
  padding: 12px 14px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}
</style>
