import { ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { useAuditStore } from './audit'

export const BILLING_STORE_KEY = 'medbuddy:billing-store-v1'
export const DEFAULT_AI_REPORT_PRICE = 19.9

export const ORDER_STATUS_LABELS = {
  pending: '待支付',
  paid: '已支付',
  closed: '已关闭',
  refunded: '已退款',
}

export const ORDER_STATUS_TYPES = {
  pending: 'warning',
  paid: 'success',
  closed: 'info',
  refunded: 'danger',
}

export const PRICE_SOURCE_LABELS = {
  ai_platform_price: 'AI 问诊平台统一价',
  mdt_confirmed_fee: 'MDT 患者确认金额',
}

function resolveStorage() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) return window.localStorage
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) return globalThis.localStorage
    return null
  } catch {
    return null
  }
}

function readJson(key, fallback) {
  try {
    const raw = resolveStorage()?.getItem(key)
    const parsed = raw ? JSON.parse(raw) : null
    return parsed ?? fallback
  } catch {
    return fallback
  }
}

function writeJson(key, value) {
  try {
    resolveStorage()?.setItem(key, JSON.stringify(value))
  } catch {
    // localStorage 不可用时保留内存状态
  }
}

function nowText() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

function roundMoney(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return 0
  return Math.round(number * 100) / 100
}

function seedOrders() {
  return [
    {
      id: 'ORD-202612-0001',
      orderNo: 'ORD-202612-0001',
      reportId: 'RPT-AI-PR-20261130-02',
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      reportTitle: 'AI 问诊报告 · 头晕乏力',
      amount: 19.9,
      currency: 'CNY',
      status: 'paid',
      priceSource: 'ai_platform_price',
      paymentChannel: '模拟支付',
      paymentTradeNo: 'MOCK-PAY-20261130-0001',
      createdAt: '2026-11-30 10:05',
      paidAt: '2026-11-30 10:20',
      closedAt: '',
      refundedAt: '',
      updatedAt: '2026-11-30 10:20',
    },
    {
      id: 'ORD-202612-0002',
      orderNo: 'ORD-202612-0002',
      reportId: 'RPT-AI-PR-20260918-03',
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      reportTitle: 'AI 问诊报告 · 咳嗽发热',
      amount: 19.9,
      currency: 'CNY',
      status: 'paid',
      priceSource: 'ai_platform_price',
      paymentChannel: '模拟支付',
      paymentTradeNo: 'MOCK-PAY-20260918-0002',
      createdAt: '2026-09-18 10:00',
      paidAt: '2026-09-18 10:15',
      closedAt: '',
      refundedAt: '',
      updatedAt: '2026-09-18 10:15',
    },
    {
      id: 'ORD-202612-0003',
      orderNo: 'ORD-202612-0003',
      reportId: 'RPT-MDT-PR-20261207-04',
      reportType: 'mdt_consultation',
      patientId: 'P20260001',
      reportTitle: '胸闷待查多学科会诊报告',
      amount: 199,
      currency: 'CNY',
      status: 'paid',
      priceSource: 'mdt_confirmed_fee',
      paymentChannel: '模拟支付',
      paymentTradeNo: 'MOCK-PAY-20261207-0003',
      createdAt: '2026-12-07 16:35',
      paidAt: '2026-12-07 16:52',
      closedAt: '',
      refundedAt: '',
      updatedAt: '2026-12-07 16:52',
    },
    {
      id: 'ORD-202612-0004',
      orderNo: 'ORD-202612-0004',
      reportId: 'RPT-MDT-CR-20261206-01',
      reportType: 'mdt_consultation',
      patientId: 'P20260010',
      reportTitle: '慢性肾病合并贫血会诊报告',
      amount: 199,
      currency: 'CNY',
      status: 'pending',
      priceSource: 'mdt_confirmed_fee',
      paymentChannel: '',
      paymentTradeNo: '',
      createdAt: '2026-12-06 16:20',
      paidAt: '',
      closedAt: '',
      refundedAt: '',
      updatedAt: '2026-12-06 16:20',
    },
    {
      id: 'ORD-202612-0005',
      orderNo: 'ORD-202612-0005',
      reportId: 'RPT-MDT-CR-20261205-02',
      reportType: 'mdt_consultation',
      patientId: 'P20260002',
      reportTitle: '肺结节随访多学科会诊报告',
      amount: 99,
      currency: 'CNY',
      status: 'refunded',
      priceSource: 'mdt_confirmed_fee',
      paymentChannel: '模拟支付',
      paymentTradeNo: 'MOCK-PAY-20261205-0005',
      createdAt: '2026-12-05 15:30',
      paidAt: '2026-12-05 15:45',
      closedAt: '',
      refundedAt: '2026-12-06 09:20',
      updatedAt: '2026-12-06 09:20',
    },
  ]
}

export const useBillingStore = defineStore('billing', () => {
  const persisted = readJson(BILLING_STORE_KEY, null)
  const aiReportPrice = ref(
    Number.isFinite(Number(persisted?.aiReportPrice))
      ? roundMoney(persisted.aiReportPrice)
      : DEFAULT_AI_REPORT_PRICE,
  )
  const orders = ref(
    (persisted?.orders ?? seedOrders()).map((item) => ({ ...item })),
  )
  let sequence = orders.value.length

  watch(
    [aiReportPrice, orders],
    () => {
      writeJson(BILLING_STORE_KEY, {
        aiReportPrice: aiReportPrice.value,
        orders: orders.value,
      })
    },
    { deep: true },
  )

  function nextOrderNo() {
    sequence += 1
    const now = new Date()
    const pad = (value) => String(value).padStart(2, '0')
    return `ORD-${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${String(sequence).padStart(4, '0')}`
  }

  function getOrders() {
    return orders.value
  }

  function getOrderById(orderId) {
    return orders.value.find((item) => item.id === orderId) ?? null
  }

  function getOrdersForReport(reportId) {
    return orders.value
      .filter((item) => item.reportId === reportId)
      .slice()
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  }

  function getActiveOrderForReport(reportId) {
    return (
      orders.value.find(
        (item) =>
          item.reportId === reportId && ['pending', 'paid'].includes(item.status),
      ) ?? null
    )
  }

  function getLatestOrderForReport(reportId) {
    return getOrdersForReport(reportId)[0] ?? null
  }

  function getPaidOrderForReport(reportId) {
    return orders.value.find((item) => item.reportId === reportId && item.status === 'paid') ?? null
  }

  function setAiReportPrice(amount, actor = {}) {
    const next = roundMoney(amount)
    if (!Number.isFinite(next) || next <= 0) return false
    if (next === aiReportPrice.value) return true
    const before = aiReportPrice.value
    aiReportPrice.value = next
    useAuditStore().pushLog({
      module: '系统设置',
      action: '调整 AI 报告价格',
      target: `AI 问诊报告统一价格 ¥${before.toFixed(2)} → ¥${next.toFixed(2)}`,
      operator: actor.operator ?? '平台管理员',
      role: actor.role ?? '管理员',
      detail: '价格调整仅影响后续新生成的订单，历史订单金额保持不变。',
    })
    return true
  }

  function resetAiReportPrice(actor = {}) {
    return setAiReportPrice(DEFAULT_AI_REPORT_PRICE, actor)
  }

  function amountForReport(report) {
    if (!report) return 0
    const existing = getActiveOrderForReport(report.reportId) ?? getLatestOrderForReport(report.reportId)
    if (existing) return existing.amount
    if (report.reportType === 'ai_consultation') return aiReportPrice.value
    return roundMoney(report.feeAmount)
  }

  function isFreeMdtReport(report) {
    return (
      report?.reportType === 'mdt_consultation' &&
      (report.feeType !== 'paid' || roundMoney(report.feeAmount) <= 0)
    )
  }

  function paymentStateForReport(report) {
    if (!report) return 'not_created'
    if (isFreeMdtReport(report)) return 'free'
    const order = getLatestOrderForReport(report.reportId)
    return order?.status ?? 'not_created'
  }

  function paymentLabelForReport(report) {
    const state = paymentStateForReport(report)
    if (state === 'free') return '免费开放'
    if (state === 'paid') return '已支付，已解锁'
    if (state === 'pending') return '待支付'
    if (state === 'closed') return '订单已关闭'
    if (state === 'refunded') return '已退款，访问已关闭'
    return '尚未生成订单'
  }

  function createOrder({
    report,
    amount,
    priceSource = 'ai_platform_price',
    forceNew = false,
  } = {}) {
    if (!report?.reportId) return null
    const active = getActiveOrderForReport(report.reportId)
    if (active) return active

    const latest = getLatestOrderForReport(report.reportId)
    if (latest && !forceNew && ['closed', 'refunded'].includes(latest.status)) {
      return null
    }

    const finalAmount = roundMoney(amount ?? amountForReport(report))
    if (!Number.isFinite(finalAmount) || finalAmount <= 0) return null
    const now = nowText()
    const orderNo = nextOrderNo()
    const order = {
      id: orderNo,
      orderNo,
      reportId: report.reportId,
      reportType: report.reportType,
      patientId: report.patientId,
      reportTitle: report.title,
      amount: finalAmount,
      currency: 'CNY',
      status: 'pending',
      priceSource,
      paymentChannel: '',
      paymentTradeNo: '',
      createdAt: now,
      paidAt: '',
      closedAt: '',
      refundedAt: '',
      updatedAt: now,
    }
    orders.value.unshift(order)
    useAuditStore().pushLog({
      module: '支付订单',
      action: '创建订单',
      target: `${order.orderNo} · ${report.title}`,
      operator: '系统',
      role: '系统',
      detail: `报告 ${report.reportId}，金额 ¥${finalAmount.toFixed(2)}，金额来源：${PRICE_SOURCE_LABELS[priceSource] ?? priceSource}`,
    })
    return order
  }

  function ensureOrderForReport(report, { forceNew = false, priceSource } = {}) {
    if (!report) return null
    if (report.reportType === 'mdt_consultation' && isFreeMdtReport(report)) return null
    const active = getActiveOrderForReport(report.reportId)
    if (active) return active
    const latest = getLatestOrderForReport(report.reportId)
    if (latest && ['paid'].includes(latest.status)) return latest
    if (latest && ['pending'].includes(latest.status)) return latest
    if (latest && ['closed', 'refunded'].includes(latest.status) && !forceNew) return null
    const amount =
      report.reportType === 'ai_consultation'
        ? aiReportPrice.value
        : roundMoney(report.feeAmount)
    return createOrder({
      report,
      amount,
      priceSource:
        priceSource ??
        (report.reportType === 'ai_consultation' ? 'ai_platform_price' : 'mdt_confirmed_fee'),
      forceNew,
    })
  }

  function payOrder(orderId) {
    const order = getOrderById(orderId)
    if (!order) return null
    if (order.status === 'paid') return order
    if (order.status !== 'pending') return null
    const now = nowText()
    order.status = 'paid'
    order.paidAt = now
    order.updatedAt = now
    order.paymentChannel = order.paymentChannel || '模拟支付'
    order.paymentTradeNo = order.paymentTradeNo || `MOCK-PAY-${Date.now()}`
    useAuditStore().pushLog({
      module: '支付订单',
      action: '模拟支付成功',
      target: `${order.orderNo} · ${order.reportTitle}`,
      operator: '患者',
      role: '患者',
      detail: `支付金额 ¥${Number(order.amount).toFixed(2)}，支付成功后开放报告。`,
    })
    return order
  }

  function closeOrder(orderId, reason = '') {
    const order = getOrderById(orderId)
    if (!order || order.status !== 'pending') return false
    const now = nowText()
    order.status = 'closed'
    order.closedAt = now
    order.updatedAt = now
    useAuditStore().pushLog({
      module: '支付订单',
      action: '关闭订单',
      target: `${order.orderNo} · ${order.reportTitle}`,
      operator: '系统',
      role: '系统',
      detail: reason || '未支付订单关闭，报告保留但患者不能查看完整内容。',
    })
    return true
  }

  function refundOrder(orderId, reason = '') {
    const order = getOrderById(orderId)
    if (!order || order.status !== 'paid') return false
    const now = nowText()
    order.status = 'refunded'
    order.refundedAt = now
    order.updatedAt = now
    useAuditStore().pushLog({
      module: '支付订单',
      action: '模拟退款',
      target: `${order.orderNo} · ${order.reportTitle}`,
      operator: '管理员',
      role: '管理员',
      detail: reason || '退款后保留医疗报告和历史支付记录，同时关闭完整报告访问。',
    })
    return true
  }

  function canViewReport(report, patientId) {
    if (!report || report.patientId !== patientId) return false
    if (!['approved', 'published'].includes(report.status)) return false
    if (report.reportType === 'ai_consultation') {
      return Boolean(getPaidOrderForReport(report.reportId))
    }
    if (isFreeMdtReport(report)) return true
    return Boolean(getPaidOrderForReport(report.reportId))
  }

  function getOrderCounts() {
    return orders.value.reduce(
      (result, item) => {
        result.total += 1
        result[item.status] = (result[item.status] ?? 0) + 1
        return result
      },
      { total: 0 },
    )
  }

  return {
    aiReportPrice,
    orders,
    getOrders,
    getOrderById,
    getOrdersForReport,
    getActiveOrderForReport,
    getLatestOrderForReport,
    getPaidOrderForReport,
    setAiReportPrice,
    resetAiReportPrice,
    amountForReport,
    paymentStateForReport,
    paymentLabelForReport,
    isFreeMdtReport,
    createOrder,
    ensureOrderForReport,
    payOrder,
    closeOrder,
    refundOrder,
    canViewReport,
    getOrderCounts,
  }
})
