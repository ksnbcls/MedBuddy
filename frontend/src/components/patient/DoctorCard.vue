<script setup>
import { computed } from 'vue'
import { relationStatusLabels, relationStatusTypes } from '@/mock/patient/doctorRelations'

const props = defineProps({
  doctor: { type: Object, required: true },
  relation: { type: Object, default: null },
  context: { type: String, default: 'mine' },
})

defineEmits(['view', 'apply', 'cancel', 'accept', 'reject'])

const statusLabel = computed(() =>
  props.relation ? relationStatusLabels[props.relation.status] : '',
)
const statusType = computed(() =>
  props.relation ? relationStatusTypes[props.relation.status] : 'info',
)
const timeLabel = computed(() => {
  if (!props.relation) return ''
  if (props.context === 'application') return props.relation.createdAt
  if (props.context === 'invitation') return props.relation.createdAt
  return props.relation.updatedAt
})
</script>

<template>
  <article class="doctor-card mb-panel">
    <header class="doctor-card__head">
      <span class="doctor-card__avatar">{{ doctor.name.slice(0, 1) }}</span>
      <div class="doctor-card__identity">
        <div class="doctor-card__name-row">
          <h3>{{ doctor.name }}</h3>
          <span class="doctor-card__title">{{ doctor.title }}</span>
        </div>
        <p class="doctor-card__meta">
          {{ doctor.id }} · {{ doctor.department }}
        </p>
      </div>
      <el-tag v-if="relation" :type="statusType" size="small" effect="plain" round>
        {{ statusLabel }}
      </el-tag>
    </header>

    <div class="doctor-card__specialties">
      <span>擅长</span>
      <div class="doctor-card__tags">
        <el-tag
          v-for="item in doctor.specialties"
          :key="item"
          size="small"
          effect="plain"
          round
        >
          {{ item }}
        </el-tag>
      </div>
    </div>

    <p v-if="relation" class="doctor-card__relation">
      <span>
        {{ context === 'application' ? '申请于' : context === 'invitation' ? '邀请于' : '关联于' }}
        {{ timeLabel }}
      </span>
      <span v-if="context === 'invitation'" class="doctor-card__message">
        留言：{{ relation.message }}
      </span>
    </p>

    <footer class="doctor-card__actions">
      <el-button size="small" @click="$emit('view')">查看资料</el-button>
      <slot name="actions" />
    </footer>
  </article>
</template>

<style scoped>
.doctor-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px 20px;
}

.doctor-card__head {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.doctor-card__avatar {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-accent-contrast);
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
  border-radius: 12px;
}

.doctor-card__identity {
  flex: 1;
  min-width: 0;
}

.doctor-card__name-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: baseline;
}

.doctor-card__name-row h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.doctor-card__title {
  font-size: 11px;
  color: var(--mb-text-muted);
}

.doctor-card__meta {
  margin: 4px 0 0;
  overflow: hidden;
  font-size: 11px;
  color: var(--mb-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doctor-card__specialties {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}

.doctor-card__specialties > span {
  flex: none;
  font-size: 11px;
  color: var(--mb-text-muted);
}

.doctor-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.doctor-card__relation {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding-top: 10px;
  margin: 0;
  font-size: 11px;
  color: var(--mb-text-muted);
  border-top: 1px dashed var(--mb-border);
}

.doctor-card__message {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doctor-card__actions {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: flex-end;
  margin-top: auto;
}
</style>
