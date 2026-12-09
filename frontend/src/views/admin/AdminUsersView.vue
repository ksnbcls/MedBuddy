<script setup>
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import UserDetailDrawer from '@/components/admin/UserDetailDrawer.vue'
import UserFormDialog from '@/components/admin/UserFormDialog.vue'
import {
  adminUsers,
  userRoleOptions,
  userStatusOptions,
} from '@/mock/admin/users'

const users = ref(adminUsers.map((item) => ({ ...item })))
const keyword = ref('')
const roleFilter = ref('')
const statusFilter = ref('')
const page = ref(1)
const pageSize = 8

const drawerVisible = ref(false)
const formVisible = ref(false)
const activeUser = ref(null)
const editingUser = ref(null)

const filteredUsers = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return users.value.filter((item) => {
    const matchesKeyword =
      !kw ||
      item.name.toLowerCase().includes(kw) ||
      item.id.toLowerCase().includes(kw) ||
      item.phone.includes(kw)
    const matchesRole = !roleFilter.value || item.role === roleFilter.value
    const matchesStatus = !statusFilter.value || item.status === statusFilter.value
    return matchesKeyword && matchesRole && matchesStatus
  })
})

const pagedUsers = computed(() => {
  const start = (page.value - 1) * pageSize
  return filteredUsers.value.slice(start, start + pageSize)
})

function resetFilters() {
  keyword.value = ''
  roleFilter.value = ''
  statusFilter.value = ''
  page.value = 1
}

function openDetail(user) {
  activeUser.value = user
  drawerVisible.value = true
}

function openCreate() {
  editingUser.value = null
  formVisible.value = true
}

function openEdit(user) {
  editingUser.value = user
  formVisible.value = true
}

function nextUserId() {
  const max = users.value.reduce((result, item) => {
    const value = Number(item.id.replace('U', ''))
    return Number.isFinite(value) ? Math.max(result, value) : result
  }, 1000)
  return `U${max + 1}`
}

function handleSave(data) {
  if (editingUser.value) {
    Object.assign(editingUser.value, data)
    ElMessage.success('用户信息已更新（本地演示）')
  } else {
    users.value.unshift({
      id: nextUserId(),
      ...data,
      status: '启用',
      registeredAt: new Date().toISOString().slice(0, 10),
      lastLogin: '—',
    })
    ElMessage.success('用户已新增（本地演示）')
  }
}

async function toggleStatus(user) {
  const next = user.status === '启用' ? '禁用' : '启用'

  try {
    await ElMessageBox.confirm(
      `确定要${next}用户「${user.name}」吗？该操作仅影响本地演示数据。`,
      '账号状态变更',
      {
        confirmButtonText: `确认${next}`,
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }

  user.status = next
  ElMessage.success(`已${next}用户「${user.name}」（本地演示）`)
}
</script>

<template>
  <section class="admin-users mb-page">
    <PageHeader title="用户管理" description="管理平台用户账号、角色与启用状态">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="mb-panel panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索姓名 / 用户编号 / 手机号"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="roleFilter" class="toolbar__select" placeholder="全部角色" clearable>
          <el-option v-for="item in userRoleOptions" :key="item" :label="item" :value="item" />
        </el-select>

        <el-select v-model="statusFilter" class="toolbar__select" placeholder="全部状态" clearable>
          <el-option v-for="item in userStatusOptions" :key="item" :label="item" :value="item" />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>
        <span class="toolbar__count">共 {{ filteredUsers.length }} 位用户</span>
        <el-button class="toolbar__create" type="primary" @click="openCreate">新增用户</el-button>
      </div>

      <el-table :data="pagedUsers" row-key="id">
        <el-table-column prop="id" label="用户编号" width="110" />
        <el-table-column prop="name" label="姓名" min-width="110" />
        <el-table-column prop="role" label="角色" width="90" />
        <el-table-column prop="phone" label="手机号" min-width="130" />
        <el-table-column prop="department" label="科室" min-width="110" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <StatusTag :status="row.status" />
          </template>
        </el-table-column>
        <el-table-column prop="registeredAt" label="注册时间" width="110" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button text type="primary" size="small" @click="openDetail(row)">详情</el-button>
            <el-button text type="primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button
              text
              :type="row.status === '启用' ? 'danger' : 'success'"
              size="small"
              @click="toggleStatus(row)"
            >
              {{ row.status === '启用' ? '禁用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="table-footer">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="filteredUsers.length"
          layout="prev, pager, next"
          background
        />
      </div>
    </section>

    <UserDetailDrawer v-model="drawerVisible" :user="activeUser" />
    <UserFormDialog v-model="formVisible" :user="editingUser" @save="handleSave" />
  </section>
</template>

<style scoped>
.admin-users {
  padding-bottom: 8px;
}

.panel {
  padding: 18px 20px 20px;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 16px;
}

.toolbar__search {
  width: 250px;
}

.toolbar__select {
  width: 130px;
}

.toolbar__count {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.toolbar__create {
  margin-left: auto;
}

.table-footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

@media (max-width: 1080px) {
  .toolbar__create {
    margin-left: 0;
  }
}
</style>
