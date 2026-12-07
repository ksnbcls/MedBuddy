<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppBrand from './AppBrand.vue'
import { useAppStore } from '@/stores/app'
import { useRoleStore } from '@/stores/role'

const appStore = useAppStore()
const roleStore = useRoleStore()
const route = useRoute()

const collapsed = computed(() => appStore.sidebarCollapsed)
const activePath = computed(() => route.path)
</script>

<template>
  <div class="sidebar">
    <AppBrand :collapsed="collapsed" />

    <el-scrollbar class="sidebar__scroll">
      <el-menu
        :default-active="activePath"
        :collapse="collapsed"
        :collapse-transition="false"
        router
        class="sidebar__menu"
      >
        <el-menu-item v-for="item in roleStore.menus" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <template #title>{{ item.title }}</template>
        </el-menu-item>
      </el-menu>
    </el-scrollbar>

    <div class="sidebar__footer">
      <span v-if="!collapsed">演示版本 · 未接入后端</span>
      <span v-else>v0.1</span>
    </div>
  </div>
</template>

<style scoped>
.sidebar {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  background-color: var(--mb-surface);
  border-right: 1px solid var(--mb-border);
}

.sidebar__scroll {
  flex: 1;
  min-height: 0;
  padding: 10px 8px;
}

.sidebar :deep(.el-menu) {
  --el-menu-bg-color: transparent;
  --el-menu-hover-bg-color: var(--mb-surface-muted);
  --el-menu-text-color: var(--mb-text-secondary);
  --el-menu-active-color: var(--mb-accent);
  --el-menu-item-height: 42px;
  border-right: none;
  background-color: transparent;
}

.sidebar :deep(.el-menu-item) {
  margin-bottom: 4px;
  font-size: 14px;
  border-radius: var(--mb-radius-control);
}

.sidebar :deep(.el-menu-item:hover) {
  color: var(--mb-text);
}

.sidebar :deep(.el-menu-item.is-active) {
  font-weight: 600;
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.sidebar :deep(.el-menu--collapse) {
  width: 100%;
}

.sidebar :deep(.el-menu--collapse .el-menu-item) {
  justify-content: center;
  padding: 0;
}

.sidebar__footer {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 44px;
  font-size: 11px;
  color: var(--mb-text-muted);
  white-space: nowrap;
  border-top: 1px solid var(--mb-border);
}
</style>
