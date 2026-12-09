<script setup>
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import ExpertReviewDrawer from '@/components/admin/ExpertReviewDrawer.vue'
import { adminExperts, expertStatusOptions } from '@/mock/admin/experts'

const experts = ref(adminExperts.map((item) => ({ ...item })))
const keyword = ref('')
const statusFilter = ref('')
const drawerVisible = ref(false)
const activeExpert = ref(null)

const filteredExperts = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return experts.value.filter((item) => {
    const matchesKeyword =
      !kw ||
      item.name.toLowerCase().includes(kw) ||
      item.organization.toLowerCase().includes(kw) ||
      item.department.toLowerCase().includes(kw)
    const matchesStatus = !statusFilter.value || item.status === statusFilter.value
    return matchesKeyword && matchesStatus
  })
})

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
}

function openReview(expert) {
  activeExpert.value = expert
  drawerVisible.value = true
}

function nowText() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

async function review(action) {
  const expert = activeExpert.value
  if (!expert) return

  const nextStatus = action === 'approve' ? '已入驻' : '已驳回'
  try {
    await ElMessageBox.confirm(
      `确定将「${expert.name}」的入驻申请标记为「${nextStatus}」吗？该操作仅影响本地演示数据。`,
      '专家入驻审核',
      {
        confirmButtonText: '确认提交',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }

  expert.status = nextStatus
  expert.reviewedAt = nowText()
  drawerVisible.value = false
  ElMessage.success(`已将「${expert.name}」标记为${nextStatus}（本地演示）`)
}
</script>

<template>
  <section class="admin-experts mb-page">
    <PageHeader title="专家管理" description="审核专家入驻申请，维护专家资质与擅长领域">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="mb-panel panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索专家 / 机构 / 科室"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="statusFilter" class="toolbar__select" placeholder="全部状态" clearable>
          <el-option
            v-for="item in expertStatusOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-button text type="primary" @click="resetFilters">重置</el-button>
        <span class="toolbar__count">共 {{ filteredExperts.length }} 位专家</span>
      </div>

      <el-table :data="filteredExperts" row-key="id">
        <el-table-column prop="id" label="申请编号" width="120" />
        <el-table-column prop="name" label="专家姓名" min-width="100" />
        <el-table-column label="科室 / 职称" min-width="150">
          <template #default="{ row }">{{ row.department }} · {{ row.title }}</template>
        </el-table-column>
        <el-table-column prop="organization" label="所属机构" min-width="160" />
        <el-table-column label="擅长领域" min-width="190">
          <template #default="{ row }">{{ row.specialties.join('、') }}</template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <StatusTag :status="row.status" />
          </template>
        </el-table-column>
        <el-table-column prop="appliedAt" label="申请时间" width="150" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button text type="primary" size="small" @click="openReview(row)">
              {{ row.status === '待审核' ? '审核' : '查看' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <ExpertReviewDrawer
      v-model="drawerVisible"
      :expert="activeExpert"
      @approve="review('approve')"
      @reject="review('reject')"
    />
  </section>
</template>

<style scoped>
.admin-experts {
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
  width: 260px;
}

.toolbar__select {
  width: 140px;
}

.toolbar__count {
  font-size: 12px;
  color: var(--mb-text-muted);
}
</style>
