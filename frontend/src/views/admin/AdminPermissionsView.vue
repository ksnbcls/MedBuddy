<script setup>
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import {
  clonePermissions,
  permissionActions,
  permissionModules,
  permissionRoles,
} from '@/mock/admin/permissions'

const activeRole = ref('patient')
const permissions = ref(clonePermissions())

const rows = permissionModules.map((module) => ({ module }))
const currentRole = computed(
  () => permissionRoles.find((item) => item.key === activeRole.value) ?? permissionRoles[0],
)

function hasPermission(module, action) {
  return (permissions.value[activeRole.value]?.[module] ?? []).includes(action)
}

function togglePermission(module, action, checked) {
  const rolePermissions = permissions.value[activeRole.value]
  const actions = rolePermissions[module] ?? []

  rolePermissions[module] = checked
    ? [...new Set([...actions, action])]
    : actions.filter((item) => item !== action)
}

function resetPermissions() {
  permissions.value = clonePermissions()
  ElMessage.success('已恢复默认权限配置（本地演示）')
}

function savePermissions() {
  ElMessage.success('角色权限已保存（本地演示，不会提交后端）')
}
</script>

<template>
  <section class="admin-permissions mb-page">
    <PageHeader title="角色与权限" description="按角色配置各功能模块的访问与操作权限">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="mb-panel panel">
      <header class="panel-head">
        <h2>选择角色</h2>
        <span class="panel-hint">{{ currentRole.description }}</span>
      </header>

      <div class="role-tabs">
        <button
          v-for="role in permissionRoles"
          :key="role.key"
          type="button"
          class="role-tab"
          :class="{ 'role-tab--active': activeRole === role.key }"
          @click="activeRole = role.key"
        >
          <strong>{{ role.label }}</strong>
          <span>{{ role.description }}</span>
        </button>
      </div>

      <el-table :data="rows" row-key="module" class="permission-table">
        <el-table-column prop="module" label="权限模块" min-width="150" />
        <el-table-column
          v-for="action in permissionActions"
          :key="action"
          :label="action"
          width="110"
          align="center"
        >
          <template #default="{ row }">
            <el-checkbox
              :model-value="hasPermission(row.module, action)"
              @change="(value) => togglePermission(row.module, action, value)"
            />
          </template>
        </el-table-column>
      </el-table>

      <div class="panel-actions">
        <span class="panel-note">权限变更仅保存在本地演示状态，不会提交后端。</span>
        <el-button @click="resetPermissions">恢复默认</el-button>
        <el-button type="primary" @click="savePermissions">保存权限</el-button>
      </div>
    </section>
  </section>
</template>

<style scoped>
.admin-permissions {
  padding-bottom: 8px;
}

.panel {
  padding: 20px 22px;
}

.panel-head {
  display: flex;
  gap: 10px;
  align-items: baseline;
  justify-content: space-between;
  padding-bottom: 14px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--mb-border);
}

.panel-head h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--mb-text);
}

.panel-hint {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.role-tabs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}

.role-tab {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  text-align: left;
  background-color: var(--mb-surface-muted);
  border: 1px solid var(--mb-border);
  border-radius: var(--mb-radius-control);
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.role-tab strong {
  font-size: 13px;
  font-weight: 600;
  color: var(--mb-text);
}

.role-tab span {
  font-size: 11px;
  line-height: 1.5;
  color: var(--mb-text-muted);
}

.role-tab:hover {
  border-color: var(--mb-border-strong);
}

.role-tab--active {
  background-color: var(--mb-accent-soft);
  border-color: var(--mb-accent);
}

.role-tab--active strong {
  color: var(--mb-accent);
}

.permission-table {
  width: 100%;
}

.panel-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-top: 16px;
}

.panel-note {
  margin-right: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

@media (max-width: 1080px) {
  .role-tabs {
    grid-template-columns: minmax(0, 1fr);
  }

  .panel-note {
    width: 100%;
  }
}
</style>
