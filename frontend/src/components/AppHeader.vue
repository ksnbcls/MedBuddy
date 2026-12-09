<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowDown, Expand, Fold, Moon, Sunny } from '@element-plus/icons-vue'
import AppBreadcrumb from './AppBreadcrumb.vue'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'

const appStore = useAppStore()
const authStore = useAuthStore()
const router = useRouter()

const isDark = computed(() => appStore.theme === 'dark')
const avatarText = computed(() => authStore.user?.name?.slice(0, 1) ?? '医')

async function handleUserCommand(command) {
  if (command === 'profile') {
    await router.push('/profile')
    return
  }
  if (command === 'logout') {
    authStore.logout()
    await router.push('/login')
  }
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

      <el-dropdown trigger="click" @command="handleUserCommand">
        <button class="user-menu" type="button">
          <el-avatar class="header__avatar" :size="30">{{ avatarText }}</el-avatar>
          <span class="user-menu__meta">
            <strong class="user-menu__name">{{ authStore.user?.name }}</strong>
            <small class="user-menu__role">{{ authStore.roleLabel }}</small>
          </span>
          <el-icon class="user-menu__arrow"><ArrowDown /></el-icon>
        </button>

        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="profile" :disabled="authStore.role === 'admin'">
              个人中心
            </el-dropdown-item>
            <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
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

.user-menu {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 4px 8px;
  color: var(--mb-text);
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: 999px;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.user-menu:hover {
  border-color: var(--mb-accent);
}

.user-menu__meta {
  display: flex;
  flex-direction: column;
  gap: 1px;
  align-items: flex-start;
  min-width: 0;
}

.user-menu__name {
  max-width: 96px;
  overflow: hidden;
  font-size: 12px;
  font-weight: 500;
  line-height: 1.3;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-menu__role {
  font-size: 10px;
  line-height: 1.2;
  color: var(--mb-text-muted);
}

.user-menu__arrow {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.header__avatar {
  flex: none;
  color: var(--mb-accent-contrast);
  background-color: var(--mb-accent);
  font-size: 12px;
}

@media (max-width: 1180px) {
  .header__demo {
    display: none;
  }
}

@media (max-width: 720px) {
  .user-menu__meta {
    display: none;
  }
}
</style>
