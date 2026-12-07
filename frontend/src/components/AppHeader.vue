<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowDown, Expand, Fold, Moon, Sunny } from '@element-plus/icons-vue'
import AppBreadcrumb from './AppBreadcrumb.vue'
import { useAppStore } from '@/stores/app'
import { useRoleStore } from '@/stores/role'

const appStore = useAppStore()
const roleStore = useRoleStore()
const router = useRouter()

const isDark = computed(() => appStore.theme === 'dark')
const avatarText = computed(() => roleStore.currentRole.shortLabel.slice(0, 1))

function handleRoleChange(roleKey) {
  if (roleKey === roleStore.role) return
  roleStore.setRole(roleKey)
  router.push(roleStore.homePath)
}
</script>

<template>
  <div class="header">
    <div class="header__left">
      <el-tooltip
        :content="appStore.sidebarCollapsed ? '展开导航' : '收起导航'"
        placement="bottom"
      >
        <el-button
          class="header__icon-btn"
          text
          circle
          type="primary"
          aria-label="切换导航栏"
          @click="appStore.toggleSidebar()"
        >
          <el-icon>
            <Expand v-if="appStore.sidebarCollapsed" />
            <Fold v-else />
          </el-icon>
        </el-button>
      </el-tooltip>

      <AppBreadcrumb class="header__breadcrumb" />
    </div>

    <div class="header__right">
      <el-tag class="header__demo" size="small" effect="plain" round>演示模式</el-tag>

      <el-tooltip
        :content="isDark ? '切换为浅色主题' : '切换为深色主题'"
        placement="bottom"
      >
        <el-button
          class="header__icon-btn"
          text
          circle
          aria-label="切换主题"
          @click="appStore.toggleTheme()"
        >
          <el-icon>
            <Sunny v-if="isDark" />
            <Moon v-else />
          </el-icon>
        </el-button>
      </el-tooltip>

      <el-dropdown trigger="click" @command="handleRoleChange">
        <button class="role-switch" type="button">
          <el-icon class="role-switch__icon">
            <component :is="roleStore.currentRole.icon" />
          </el-icon>
          <span class="role-switch__label">{{ roleStore.currentRole.shortLabel }}</span>
          <el-icon class="role-switch__arrow"><ArrowDown /></el-icon>
        </button>

        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-for="item in roleStore.roleOptions" :key="item.key" :command="item.key">
              <span class="role-option">
                <span>{{ item.label }}</span>
                <span v-if="item.key === roleStore.role" class="role-option__current">当前</span>
              </span>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <el-avatar class="header__avatar" :size="32">{{ avatarText }}</el-avatar>
    </div>
  </div>
</template>

<style scoped>
.header {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: 56px;
  padding: 0 20px 0 14px;
  background-color: var(--mb-surface);
  border-bottom: 1px solid var(--mb-border);
}

.header__left,
.header__right {
  display: flex;
  gap: 12px;
  align-items: center;
  min-width: 0;
}

.header__breadcrumb {
  min-width: 0;
}

.header__icon-btn {
  width: 32px;
  height: 32px;
  color: var(--mb-text-secondary);
}

.header__icon-btn:hover {
  color: var(--mb-accent);
  background-color: var(--mb-accent-soft);
}

.header__demo {
  color: var(--mb-text-muted);
  border-color: var(--mb-border-strong);
}

.role-switch {
  display: flex;
  gap: 6px;
  align-items: center;
  padding: 5px 10px;
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 999px;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.role-switch:hover {
  border-color: var(--mb-accent);
}

.role-switch__icon {
  color: var(--mb-accent);
}

.role-switch__label {
  font-size: 13px;
  white-space: nowrap;
}

.role-switch__arrow {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.role-option {
  display: flex;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  min-width: 132px;
}

.role-option__current {
  font-size: 12px;
  color: var(--mb-accent);
}

.header__avatar {
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  font-size: 13px;
}

@media (max-width: 1180px) {
  .header__demo {
    display: none;
  }
}
</style>
