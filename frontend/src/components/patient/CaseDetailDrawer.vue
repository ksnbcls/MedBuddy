<script setup>
import { computed } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'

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
</script>

<template>
  <el-drawer v-model="visible" class="case-drawer" size="720px" :append-to-body="false">
    <template #header>
      <div v-if="record" class="drawer-head">
        <div class="drawer-head__main">
          <h2 class="drawer-head__title">{{ record.diagnosis }}</h2>
          <span class="drawer-head__meta">{{ record.visitDate }} · {{ record.department }}</span>
        </div>
        <StatusTag :status="record.status" />
      </div>
    </template>

    <div v-if="record" class="drawer-body">
      <section class="record-section">
        <h3>基本就诊信息</h3>
        <div class="info-grid">
          <div class="info-item">
            <span>就诊日期</span>
            <strong>{{ record.visitDate }}</strong>
          </div>
          <div class="info-item">
            <span>就诊科室</span>
            <strong>{{ record.department }}</strong>
          </div>
          <div class="info-item">
            <span>接诊医生</span>
            <strong>{{ record.doctor }}</strong>
          </div>
          <div class="info-item">
            <span>就诊类型</span>
            <strong>{{ record.type }}</strong>
          </div>
          <div class="info-item">
            <span>病例状态</span>
            <StatusTag :status="record.status" />
          </div>
        </div>
      </section>

      <section class="record-section">
        <h3>主要症状</h3>
        <div class="tag-row">
          <el-tag
            v-for="item in record.symptoms"
            :key="item"
            size="small"
            effect="plain"
            round
          >
            {{ item }}
          </el-tag>
        </div>
      </section>

      <section class="record-section">
        <h3>诊断结果</h3>
        <p class="record-text">{{ record.diagnosis }}</p>
      </section>

      <section class="record-section">
        <h3>治疗方案</h3>
        <p class="record-text">{{ record.treatment }}</p>
      </section>

      <section class="record-section">
        <h3>用药建议</h3>
        <ul class="med-list">
          <li v-for="item in record.medications" :key="item.name" class="med-item">
            <span class="med-item__name">{{ item.name }}</span>
            <span class="med-item__dose">{{ item.dosage }}</span>
            <span class="med-item__freq">{{ item.frequency }}</span>
          </li>
        </ul>
      </section>

      <section class="record-section">
        <h3>随访记录</h3>
        <ul class="follow-list">
          <li v-for="item in record.followUps" :key="`${item.date}-${item.note}`" class="follow-item">
            <span class="follow-item__date">{{ item.date }}</span>
            <div class="follow-item__body">
              <p class="follow-item__note">{{ item.note }}</p>
              <span class="follow-item__dept">{{ item.department }}</span>
            </div>
          </li>
        </ul>
      </section>

      <p class="drawer-note">以上病例信息为虚构演示数据，不作为真实诊疗依据。</p>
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

.record-section h3 {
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

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.record-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.med-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
}

.med-item {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 10px 12px;
  font-size: 13px;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
}

.med-item__name {
  flex: 1;
  font-weight: 500;
  color: var(--mb-text);
}

.med-item__dose {
  color: var(--mb-text-secondary);
}

.med-item__freq {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.follow-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 0;
}

.follow-item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.follow-item__date {
  flex: none;
  padding: 2px 8px;
  font-size: 12px;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
  border-radius: 999px;
}

.follow-item__note {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--mb-text-secondary);
}

.follow-item__dept {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--mb-text-muted);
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

  .med-item {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
}
</style>
