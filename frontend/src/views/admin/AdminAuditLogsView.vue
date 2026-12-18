<script setup>
import { computed, ref } from 'vue'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import AuditLogDetailDrawer from '@/components/admin/AuditLogDetailDrawer.vue'
import {
  auditModuleOptions,
  auditResultOptions,
  useAuditStore,
} from '@/stores/audit'

const auditStore = useAuditStore()
const keyword = ref('')
const moduleFilter = ref('')
const resultFilter = ref('')
const page = ref(1)
const pageSize = 10
const drawerVisible = ref(false)
const activeLog = ref(null)

const filteredLogs = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return auditStore.getLogs().filter((item) => {
    const matchesKeyword =
      !kw ||
      item.operator.toLowerCase().includes(kw) ||
      item.target.toLowerCase().includes(kw) ||
      item.action.toLowerCase().includes(kw)
    const matchesModule = !moduleFilter.value || item.module === moduleFilter.value
    const matchesResult = !resultFilter.value || item.result === resultFilter.value
    return matchesKeyword && matchesModule && matchesResult
  })
})

const pagedLogs = computed(() => {
  const start = (page.value - 1) * pageSize
  return filteredLogs.value.slice(start, start + pageSize)
})

function resetFilters() {
  keyword.value = ''
  moduleFilter.value = ''
  resultFilter.value = ''
  page.value = 1
}

function openDetail(log) {
  activeLog.value = log
  drawerVisible.value = true
}
</script>

<template>
  <section class="admin-audit mb-page">
    <PageHeader title="审计日志" description="关键操作留痕与追溯查询，日志只读不可修改">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="mb-panel panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索操作人 / 对象 / 动作"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="moduleFilter" class="toolbar__select" placeholder="全部模块" clearable>
          <el-option
            v-for="item in auditModuleOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-select v-model="resultFilter" class="toolbar__select" placeholder="全部结果" clearable>
          <el-option
            v-for="item in auditResultOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>
        <span class="toolbar__count">共 {{ filteredLogs.length }} 条日志</span>
      </div>

      <el-table :data="pagedLogs" row-key="id">
        <el-table-column prop="time" label="操作时间" width="150" />
        <el-table-column prop="operator" label="操作人" min-width="110" />
        <el-table-column prop="role" label="角色" width="80" />
        <el-table-column prop="module" label="模块" width="100" />
        <el-table-column prop="action" label="操作" min-width="110" />
        <el-table-column prop="target" label="操作对象" min-width="170" />
        <el-table-column label="结果" width="80">
          <template #default="{ row }">
            <StatusTag :status="row.result" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button text type="primary" size="small" @click="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="table-footer">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="filteredLogs.length"
          layout="prev, pager, next"
          background
        />
      </div>
    </section>

    <AuditLogDetailDrawer v-model="drawerVisible" :log="activeLog" />
  </section>
</template>

<style scoped>
.admin-audit {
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

.table-footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
