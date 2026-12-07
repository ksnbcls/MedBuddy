<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useRoleStore } from '@/stores/role'

const route = useRoute()
const roleStore = useRoleStore()

const pageTitle = computed(() => route.meta?.title ?? '工作台')
</script>

<template>
  <el-breadcrumb class="breadcrumb" separator="/">
    <el-breadcrumb-item>{{ roleStore.currentRole.label }}</el-breadcrumb-item>
    <el-breadcrumb-item>{{ pageTitle }}</el-breadcrumb-item>
  </el-breadcrumb>
</template>

<style scoped>
.breadcrumb {
  font-size: 13px;
}

.breadcrumb :deep(.el-breadcrumb__inner) {
  color: var(--mb-text-muted);
  font-weight: 400;
}

.breadcrumb :deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
  color: var(--mb-text);
  font-weight: 500;
}
</style>
