<script setup>
defineProps({
  title: {
    type: String,
    required: true,
  },
  value: {
    type: [String, Number],
    required: true,
  },
  unit: {
    type: String,
    default: '',
  },
  trend: {
    type: String,
    default: '',
  },
  icon: {
    type: String,
    default: '',
  },
  tone: {
    type: String,
    default: 'slate',
    validator: (value) => ['teal', 'amber', 'violet', 'slate'].includes(value),
  },
})
</script>

<template>
  <article class="stat-card mb-panel" :class="`stat-card--${tone}`">
    <div class="stat-card__top">
      <span v-if="icon" class="stat-card__icon">
        <el-icon :size="18"><component :is="icon" /></el-icon>
      </span>
      <span class="stat-card__label">{{ title }}</span>
    </div>

    <p class="stat-card__value">
      {{ value }}<span v-if="unit" class="stat-card__unit">{{ unit }}</span>
    </p>

    <p v-if="trend" class="stat-card__trend">{{ trend }}</p>
  </article>
</template>

<style scoped>
.stat-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 18px 20px;
}

.stat-card__top {
  display: flex;
  gap: 10px;
  align-items: center;
}

.stat-card__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
}

.stat-card--teal .stat-card__icon {
  color: var(--mb-tone-teal);
  background-color: var(--mb-tone-teal-bg);
}

.stat-card--amber .stat-card__icon {
  color: var(--mb-tone-amber);
  background-color: var(--mb-tone-amber-bg);
}

.stat-card--violet .stat-card__icon {
  color: var(--mb-tone-violet);
  background-color: var(--mb-tone-violet-bg);
}

.stat-card--slate .stat-card__icon {
  color: var(--mb-tone-slate);
  background-color: var(--mb-tone-slate-bg);
}

.stat-card__label {
  font-size: 13px;
  color: var(--mb-text-secondary);
}

.stat-card__value {
  font-size: 28px;
  font-weight: 600;
  line-height: 1.2;
  color: var(--mb-text);
  font-variant-numeric: tabular-nums;
}

.stat-card__unit {
  margin-left: 4px;
  font-size: 12px;
  font-weight: 400;
  color: var(--mb-text-muted);
}

.stat-card__trend {
  font-size: 12px;
  color: var(--mb-text-muted);
}
</style>
