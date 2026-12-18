<script setup>
import { computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ORDER_STATUS_LABELS,
  ORDER_STATUS_TYPES,
  PRICE_SOURCE_LABELS,
  useBillingStore,
} from '@/stores/billing'
import { useReportsStore } from '@/stores/reports'
import { patients } from '@/mock/doctor/patients'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  orderId: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])
const billingStore = useBillingStore()
const reportsStore = useReportsStore()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const order = computed(() => billingStore.getOrderById(props.orderId))
const report = computed(() =>
  order.value ? reportsStore.getReportById(order.value.reportId) : null,
)
const patient = computed(() =>
  order.value ? patients.find((item) => item.id === order.value.patientId) : null,
)

function typeLabel(type) {
  return type === 'ai_consultation' ? 'AI 问诊报告' : 'MDT 会诊报告'
}

async function closePendingOrder() {
  if (!order.value) return
  try {
    await ElMessageBox.confirm(
      '关闭后患者不能继续支付该订单，报告和历史记录保留。需要时可重新生成订单。',
      '关闭未支付订单',
      { confirmButtonText: '确认关闭', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  if (billingStore.closeOrder(order.value.id, '管理员关闭未支付订单')) {
    ElMessage.success('订单已关闭，医疗报告与历史订单仍保留')
  } else {
    ElMessage.warning('当前订单状态不允许关闭')
  }
}

async function refundPaidOrder() {
  if (!order.value) return
  try {
    await ElMessageBox.confirm(
      '模拟退款后保留医疗报告和历史订单，但患者将失去完整报告访问权限。确定退款吗？',
      '模拟退款',
      { confirmButtonText: '确认退款', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  if (billingStore.refundOrder(order.value.id, '管理员模拟退款')) {
    ElMessage.success('退款完成，报告和历史订单保留，完整报告访问已关闭')
  } else {
    ElMessage.warning('当前订单状态不允许退款')
  }
}
</script>

<template>
  <el-drawer v-model="visible" class="order-detail-drawer" size="620px" :append-to-body="false">
    <template #header>
      <div v-if="order" class="drawer-head">
        <div>
          <h2>订单详情</h2>
          <span>{{ order.orderNo }}</span>
        </div>
        <el-tag :type="ORDER_STATUS_TYPES[order.status] ?? 'info'" effect="plain" round>
          {{ ORDER_STATUS_LABELS[order.status] ?? order.status }}
        </el-tag>
      </div>
      <h2 v-else>订单详情</h2>
    </template>

    <div v-if="order" class="drawer-body">
      <section>
        <h3>订单信息</h3>
        <el-descriptions :column="2" border>
          <el-descriptions-item label="订单编号">{{ order.orderNo }}</el-descriptions-item>
          <el-descriptions-item label="订单状态">
            {{ ORDER_STATUS_LABELS[order.status] ?? order.status }}
          </el-descriptions-item>
          <el-descriptions-item label="订单金额">
            ¥{{ Number(order.amount).toFixed(2) }} {{ order.currency }}
          </el-descriptions-item>
          <el-descriptions-item label="金额来源">
            {{ (PRICE_SOURCE_LABELS[order.priceSource] ?? order.priceSource) || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ order.createdAt || '—' }}</el-descriptions-item>
          <el-descriptions-item label="支付时间">{{ order.paidAt || '—' }}</el-descriptions-item>
          <el-descriptions-item v-if="order.closedAt" label="关闭时间">
            {{ order.closedAt }}
          </el-descriptions-item>
          <el-descriptions-item v-if="order.refundedAt" label="退款时间">
            {{ order.refundedAt }}
          </el-descriptions-item>
          <el-descriptions-item label="支付渠道">{{ order.paymentChannel || '—' }}</el-descriptions-item>
          <el-descriptions-item label="交易号">{{ order.paymentTradeNo || '—' }}</el-descriptions-item>
        </el-descriptions>
      </section>

      <section>
        <h3>报告信息</h3>
        <el-descriptions :column="2" border>
          <el-descriptions-item label="报告类型">
            {{ typeLabel(order.reportType) }}
          </el-descriptions-item>
          <el-descriptions-item label="报告编号">{{ order.reportId }}</el-descriptions-item>
          <el-descriptions-item label="报告标题" :span="2">
            {{ report?.title || order.reportTitle || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="报告审核状态">
            {{ report?.status || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="报告费用方案">
            <template v-if="order.reportType === 'mdt_consultation'">
              {{ report?.feeType === 'paid' ? `收费 ¥${Number(report.feeAmount || 0).toFixed(2)}` : '免费' }}
            </template>
            <template v-else>平台统一价</template>
          </el-descriptions-item>
        </el-descriptions>
      </section>

      <section>
        <h3>患者信息</h3>
        <el-descriptions :column="2" border>
          <el-descriptions-item label="患者姓名">
            {{ patient?.name || order.patientId }}
          </el-descriptions-item>
          <el-descriptions-item label="患者编号">{{ order.patientId }}</el-descriptions-item>
        </el-descriptions>
      </section>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="金额快照与报告留置"
        description="订单金额在下单时固定，平台调价不影响历史订单。退款或关闭订单不会删除医疗报告与其他历史订单。"
      />

      <div v-if="order.status === 'pending' || order.status === 'paid'" class="order-actions">
        <el-button v-if="order.status === 'pending'" type="warning" plain @click="closePendingOrder">
          关闭未支付订单
        </el-button>
        <el-button v-if="order.status === 'paid'" type="danger" plain @click="refundPaidOrder">
          模拟退款
        </el-button>
      </div>
    </div>
    <div v-else class="empty">暂无订单详情</div>
  </el-drawer>
</template>

<style scoped>
.drawer-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.drawer-head h2 {
  margin: 0;
  font-size: 17px;
  color: var(--mb-text);
}

.drawer-head span {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

h3 {
  margin: 0 0 8px;
  font-size: 14px;
  color: var(--mb-text);
}

.empty {
  padding: 24px 0;
  font-size: 13px;
  color: var(--mb-text-muted);
}

.order-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  padding-top: 14px;
  border-top: 1px solid var(--mb-border);
}
</style>
