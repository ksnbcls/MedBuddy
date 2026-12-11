<script setup>
import { computed } from 'vue'
import { relationStatusLabels } from '@/mock/patient/doctorRelations'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  doctor: { type: Object, default: null },
  relation: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const relationLabel = computed(() =>
  props.relation ? relationStatusLabels[props.relation.status] : '未关联',
)
</script>

<template>
  <el-drawer v-model="visible" class="doctor-profile-drawer" size="620px" :append-to-body="false">
    <template #header>
      <div v-if="doctor" class="drawer-head">
        <div>
          <h2 class="drawer-title">{{ doctor.name }}</h2>
          <span class="drawer-meta">{{ doctor.id }} · {{ doctor.department }} · {{ doctor.title }}</span>
        </div>
      </div>
    </template>

    <div v-if="doctor" class="drawer-body">
      <div class="doctor-overview">
        <span class="doctor-avatar">{{ doctor.name.slice(0, 1) }}</span>
        <div>
          <p class="doctor-name">{{ doctor.name }} <span>{{ doctor.title }}</span></p>
          <p class="doctor-hospital">{{ doctor.hospital }} · 从业 {{ doctor.years }} 年</p>
        </div>
      </div>

      <div class="info-grid">
        <div class="info-item">
          <span>医生编号</span>
          <strong>{{ doctor.id }}</strong>
        </div>
        <div class="info-item">
          <span>所属科室</span>
          <strong>{{ doctor.department }}</strong>
        </div>
        <div class="info-item">
          <span>职称</span>
          <strong>{{ doctor.title }}</strong>
        </div>
        <div class="info-item">
          <span>关联状态</span>
          <strong>{{ relationLabel }}</strong>
        </div>
        <div v-if="relation" class="info-item">
          <span>关联时间</span>
          <strong>{{ relation.updatedAt }}</strong>
        </div>
      </div>

      <section>
        <h3>擅长领域</h3>
        <div class="tag-row">
          <el-tag v-for="item in doctor.specialties" :key="item" size="small" effect="plain" round>
            {{ item }}
          </el-tag>
        </div>
      </section>

      <section>
        <h3>医生简介</h3>
        <p class="intro-text">{{ doctor.intro }}</p>
      </section>

      <p class="drawer-note">医生资料为虚构演示数据，仅用于展示关联流程。</p>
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
  gap: 18px;
}

.doctor-overview {
  display: flex;
  gap: 12px;
  align-items: center;
}

.doctor-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  font-size: 20px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 14px;
}

.doctor-name {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.doctor-name span {
  margin-left: 6px;
  font-size: 11px;
  font-weight: 400;
  color: var(--mb-text-muted);
}

.doctor-hospital {
  margin: 4px 0 0;
  font-size: 11px;
  color: var(--mb-text-muted);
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
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.intro-text {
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
</style>
