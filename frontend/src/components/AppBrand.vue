<script setup>
import { computed } from 'vue'
import { useRoleStore } from '@/stores/role'

defineProps({
  collapsed: {
    type: Boolean,
    default: false,
  },
})

const roleStore = useRoleStore()
const homePath = computed(() => roleStore.homePath)
</script>

<template>
  <RouterLink class="brand" :class="{ 'brand--collapsed': collapsed }" :to="homePath">
    <span class="brand__mark" aria-hidden="true"></span>
    <span v-if="!collapsed" class="brand__text">
      <span class="brand__name">MedBuddy</span>
      <span class="brand__tagline">多智能体问诊平台</span>
    </span>
  </RouterLink>
</template>

<style scoped>
.brand {
  display: flex;
  flex: none;
  gap: 12px;
  align-items: center;
  height: 56px;
  padding: 0 18px;
  overflow: hidden;
  border-bottom: 1px solid var(--mb-border);
}

.brand--collapsed {
  justify-content: center;
  padding: 0;
}

.brand__mark {
  position: relative;
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: linear-gradient(135deg, var(--mb-accent), var(--mb-accent-strong));
}

.brand__mark::before,
.brand__mark::after {
  position: absolute;
  top: 50%;
  left: 50%;
  content: '';
  background-color: var(--mb-accent-contrast);
  border-radius: 2px;
  transform: translate(-50%, -50%);
}

.brand__mark::before {
  width: 14px;
  height: 3px;
}

.brand__mark::after {
  width: 3px;
  height: 14px;
}

.brand__text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  white-space: nowrap;
}

.brand__name {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--mb-text);
}

.brand__tagline {
  margin-top: 2px;
  font-size: 11px;
  color: var(--mb-text-muted);
}
</style>
