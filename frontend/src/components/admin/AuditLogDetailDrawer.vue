<script setup>
import { computed } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  log: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
</script>

<template>
  <el-drawer v-model="visible" class="audit-detail-drawer" size="560px" :append-to-body="false">
    <template #header>
      <div v-if="log" class="drawer-head">
        <div>
          <h2 class="drawer-title">{{ log.action }}</h2>
          <span class="drawer-meta">{{ log.id }}</span>
        </div>
        <StatusTag :status="log.result" />
      </div>
    </template>

    <div v-if="log" class="drawer-body">
      <div class="info-grid">
        <div class="info-item">
          <span>操作时间</span>
          <strong>{{ log.time }}</strong>
        </div>
        <div class="info-item">
          <span>操作人</span>
          <strong>{{ log.operator }}（{{ log.role }}）</strong>
        </div>
        <div class="info-item">
          <span>所属模块</span>
          <strong>{{ log.module }}</strong>
        </div>
        <div class="info-item">
          <span>操作对象</span>
          <strong>{{ log.target }}</strong>
        </div>
        <div class="info-item">
          <span>来源 IP</span>
          <strong>{{ log.ip }}</strong>
        </div>
        <div class="info-item">
          <span>操作结果</span>
          <StatusTag :status="log.result" />
        </div>
      </div>

      <p class="drawer-note">审计日志为只读记录，不支持修改或删除。</p>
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

.drawer-title {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-meta {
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
  gap: 14px 24px;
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

.drawer-note {
  margin: 0;
  padding-top: 12px;
  font-size: 12px;
  color: var(--mb-text-muted);
  border-top: 1px solid var(--mb-border);
}
</style>
