<script setup>
import { computed, ref, watch } from 'vue'
import { Search } from '@element-plus/icons-vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatCard from '@/components/common/StatCard.vue'
import OrderDetailDrawer from '@/components/admin/OrderDetailDrawer.vue'
import { patients } from '@/mock/doctor/patients'
import {
  ORDER_STATUS_LABELS,
  ORDER_STATUS_TYPES,
  useBillingStore,
} from '@/stores/billing'

const billingStore = useBillingStore()
const patientMap = new Map(patients.map((item) => [item.id, item]))

const keyword = ref('')
const typeFilter = ref('')
const statusFilter = ref('')
const dateRange = ref([])
const currentPage = ref(1)
const pageSize = 10
const drawerVisible = ref(false)
const activeOrderId = ref('')

const typeOptions = [
  { value: 'ai_consultation', label: 'AI 问诊报告' },
  { value: 'mdt_consultation', label: 'MDT 会诊报告' },
]

const statusOptions = Object.entries(ORDER_STATUS_LABELS).map(([value, label]) => ({
  value,
  label,
}))

const allOrders = computed(() =>
  billingStore.getOrders().map((order) => ({
    ...order,
    patientName: patientMap.get(order.patientId)?.name ?? order.patientId,
  })),
)

const filteredOrders = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const [start, end] = Array.isArray(dateRange.value) ? dateRange.value : []
  return allOrders.value.filter((order) => {
    const matchesKeyword =
      !kw ||
      order.orderNo.toLowerCase().includes(kw) ||
      order.reportId.toLowerCase().includes(kw) ||
      order.patientId.toLowerCase().includes(kw) ||
      order.patientName.toLowerCase().includes(kw) ||
      order.reportTitle.toLowerCase().includes(kw)
    const matchesType = !typeFilter.value || order.reportType === typeFilter.value
    const matchesStatus = !statusFilter.value || order.status === statusFilter.value
    const date = String(order.createdAt || '').slice(0, 10)
    const matchesDate = (!start || date >= start) && (!end || date <= end)
    return matchesKeyword && matchesType && matchesStatus && matchesDate
  })
})

const pagedOrders = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredOrders.value.slice(start, start + pageSize)
})

watch([keyword, typeFilter, statusFilter, dateRange], () => {
  currentPage.value = 1
})

const stats = computed(() => {
  const count = (status) => allOrders.value.filter((item) => item.status === status).length
  const totalAmount = allOrders.value
    .filter((item) => item.status === 'paid')
    .reduce((sum, item) => sum + Number(item.amount || 0), 0)
  return [
    {
      key: 'total',
      label: '订单总数',
      value: allOrders.value.length,
      unit: '笔',
      trend: '含历史订单',
      icon: 'Tickets',
      tone: 'slate',
    },
    {
      key: 'paid',
      label: '已支付',
      value: count('paid'),
      unit: '笔',
      trend: `累计 ¥${totalAmount.toFixed(2)}`,
      icon: 'CircleCheck',
      tone: 'teal',
    },
    {
      key: 'pending',
      label: '待支付',
      value: count('pending'),
      unit: '笔',
      trend: '等待患者完成支付',
      icon: 'Clock',
      tone: 'amber',
    },
    {
      key: 'refunded',
      label: '已退款',
      value: count('refunded'),
      unit: '笔',
      trend: '报告保留，访问关闭',
      icon: 'RefreshLeft',
      tone: 'violet',
    },
  ]
})

function typeLabel(type) {
  return type === 'ai_consultation' ? 'AI 问诊报告' : 'MDT 会诊报告'
}

function statusLabel(status) {
  return ORDER_STATUS_LABELS[status] ?? status
}

function openDetail(order) {
  activeOrderId.value = order.id
  drawerVisible.value = true
}

function resetFilters() {
  keyword.value = ''
  typeFilter.value = ''
  statusFilter.value = ''
  dateRange.value = []
}
</script>

<template>
  <section class="admin-orders mb-page">
    <PageHeader title="支付订单" description="查看 AI 问诊报告与 MDT 会诊报告支付订单、金额快照与支付记录">
      <template #actions>
        <el-tag type="warning" effect="plain" round>演示数据</el-tag>
      </template>
    </PageHeader>

    <section class="order-stats">
      <StatCard
        v-for="item in stats"
        :key="item.key"
        :title="item.label"
        :value="item.value"
        :unit="item.unit"
        :trend="item.trend"
        :icon="item.icon"
        :tone="item.tone"
      />
    </section>

    <section class="mb-panel panel">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索订单号 / 报告编号 / 患者"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-select v-model="typeFilter" class="toolbar__select" placeholder="全部报告类型" clearable>
          <el-option
            v-for="item in typeOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-select v-model="statusFilter" class="toolbar__select" placeholder="全部订单状态" clearable>
          <el-option
            v-for="item in statusOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-date-picker
          v-model="dateRange"
          class="toolbar__date"
          type="daterange"
          value-format="YYYY-MM-DD"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
        />
        <el-button text type="primary" @click="resetFilters">重置</el-button>
        <span class="toolbar__count">共 {{ filteredOrders.length }} 笔订单</span>
      </div>

      <el-table :data="pagedOrders" row-key="id" empty-text="暂无匹配的支付订单">
        <el-table-column prop="orderNo" label="订单编号" min-width="180" />
        <el-table-column label="患者" width="95">
          <template #default="{ row }">{{ row.patientName }}</template>
        </el-table-column>
        <el-table-column label="报告类型" width="120">
          <template #default="{ row }">{{ typeLabel(row.reportType) }}</template>
        </el-table-column>
        <el-table-column prop="reportId" label="报告编号" min-width="180" />
        <el-table-column label="订单金额" width="105">
          <template #default="{ row }">¥{{ Number(row.amount).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="订单状态" width="105">
          <template #default="{ row }">
            <el-tag :type="ORDER_STATUS_TYPES[row.status] ?? 'info'" size="small" effect="plain" round>
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="createdAt" label="创建时间" width="145" />
        <el-table-column label="支付时间" width="145">
          <template #default="{ row }">{{ row.paidAt || '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDetail(row)">
              查看详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="filteredOrders.length" class="pagination">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredOrders.length"
          layout="total, prev, pager, next"
          background
        />
      </div>
    </section>

    <OrderDetailDrawer v-model="drawerVisible" :order-id="activeOrderId" />
  </section>
</template>

<style scoped>
.admin-orders {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}

.order-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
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
  width: 160px;
}

.toolbar__date {
  width: 260px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

@media (max-width: 1320px) {
  .order-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1080px) {
  .toolbar__count {
    margin-left: 0;
  }
}
</style>
