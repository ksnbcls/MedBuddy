<script setup>
import { computed } from 'vue'
import StatusTag from '@/components/common/StatusTag.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  expert: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'approve', 'reject'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const pending = computed(() => props.expert?.status === '待审核')
</script>

<template>
  <el-drawer v-model="visible" class="expert-review-drawer" size="640px" :append-to-body="false">
    <template #header>
      <div v-if="expert" class="drawer-head">
        <div>
          <h2 class="drawer-title">{{ expert.name }}</h2>
          <span class="drawer-meta">{{ expert.title }} · {{ expert.department }}</span>
        </div>
        <StatusTag :status="expert.status" />
      </div>
    </template>

    <div v-if="expert" class="drawer-body">
      <div class="info-grid">
        <div class="info-item">
          <span>申请编号</span>
          <strong>{{ expert.id }}</strong>
        </div>
        <div class="info-item">
          <span>所属机构</span>
          <strong>{{ expert.organization }}</strong>
        </div>
        <div class="info-item">
          <span>科室</span>
          <strong>{{ expert.department }}</strong>
        </div>
        <div class="info-item">
          <span>职称</span>
          <strong>{{ expert.title }}</strong>
        </div>
        <div class="info-item">
          <span>从业年限</span>
          <strong>{{ expert.years }} 年</strong>
        </div>
        <div class="info-item">
          <span>申请时间</span>
          <strong>{{ expert.appliedAt }}</strong>
        </div>
        <div v-if="expert.reviewedAt" class="info-item">
          <span>审核时间</span>
          <strong>{{ expert.reviewedAt }}</strong>
        </div>
      </div>

      <div class="field-block">
        <h3>擅长领域</h3>
        <div class="tag-row">
          <el-tag v-for="item in expert.specialties" :key="item" size="small" effect="plain" round>
            {{ item }}
          </el-tag>
        </div>
      </div>

      <div class="field-block">
        <h3>资质说明</h3>
        <p class="field-text">
          已提交执业资格与职称证明（演示数据），相关材料仅用于界面展示。
        </p>
      </div>

      <p class="drawer-note">审核操作仅保存在本地演示数据中，不会提交后端。</p>
    </div>

    <template #footer>
      <div class="drawer-actions">
        <template v-if="pending">
          <el-button type="danger" plain @click="$emit('reject')">驳回申请</el-button>
          <el-button type="success" @click="$emit('approve')">通过审核</el-button>
        </template>
        <el-button @click="visible = false">关闭</el-button>
      </div>
    </template>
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
  gap: 18px;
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

.field-block h3 {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.field-text {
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

.drawer-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}
</style>
