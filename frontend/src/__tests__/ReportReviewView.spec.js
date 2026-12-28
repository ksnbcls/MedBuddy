import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import ReportReviewView from '../views/doctor/ReportReviewView.vue'
import { useAuthStore } from '../stores/auth'
import { useReportsStore } from '../stores/reports'
import { useBillingStore } from '../stores/billing'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: 'wang.doctor', password: '123456' })
  const wrapper = mount(ReportReviewView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  return { wrapper, pinia }
}

function rowByTitle(wrapper, title) {
  return wrapper.findAll('.el-table__row').find((row) => row.text().includes(title))
}

function drawerButton(wrapper, label) {
  return wrapper
    .findAll('.report-review-drawer button, .el-drawer button')
    .find((button) => button.text() === label)
}

function createAiReport(store, title) {
  const report = store.addConsultationReport({
    patientId: 'P20260001',
    topic: title,
    department: '心血管内科',
    summary: 'AI 报告摘要',
    advice: ['AI 建议'],
  })
  return report
}

describe('医生端报告审核（AI 任务流程）', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('只展示分配给当前医生的 AI 报告，患者未选择的报告不进入医生队列', async () => {
    const { wrapper, pinia } = mountView()
    const reportsStore = useReportsStore(pinia)
    const selected = createAiReport(reportsStore, '已选择医生的审核报告')
    const unselected = createAiReport(reportsStore, '患者尚未选择医生的报告')
    reportsStore.requestReviewer(selected.reportId, 'D01')
    await flushPromises()

    expect(wrapper.findAll('.report-tab')).toHaveLength(2)
    expect(rowByTitle(wrapper, '已选择医生的审核报告')).toBeTruthy()
    expect(rowByTitle(wrapper, '患者尚未选择医生的报告')).toBeUndefined()
    expect(wrapper.text()).toContain('待接受任务')
    expect(wrapper.text()).not.toContain('认领报告')
  })

  it('接受审核任务并通过后生成支付订单', async () => {
    const { wrapper, pinia } = mountView()
    const reportsStore = useReportsStore(pinia)
    const billingStore = useBillingStore(pinia)
    const report = createAiReport(reportsStore, '接受并通过审核测试报告')
    reportsStore.requestReviewer(report.reportId, 'D01')
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await rowByTitle(wrapper, '接受并通过审核测试报告')
      .findAll('button')
      .find((button) => button.text() === '接受任务')
      .trigger('click')
    await flushPromises()

    expect(report.status).toBe('reviewing')
    expect(reportsStore.getActiveReviewTask(report).status).toBe('accepted')
    expect(confirmSpy).toHaveBeenCalledTimes(1)

    await drawerButton(wrapper, '审核通过').trigger('click')
    await flushPromises()

    expect(report.status).toBe('approved')
    expect(reportsStore.getActiveReviewTask(report)).toBeNull()
    const order = billingStore.getLatestOrderForReport(report.reportId)
    expect(order.status).toBe('pending')
    expect(order.amount).toBe(19.9)
    expect(order.priceSource).toBe('ai_platform_price')
    expect(confirmSpy).toHaveBeenCalledTimes(2)
    confirmSpy.mockRestore()
  })

  it('退回修改保留审核意见，重新提交后生成新的审核任务', async () => {
    const { wrapper, pinia } = mountView()
    const reportsStore = useReportsStore(pinia)
    const report = createAiReport(reportsStore, '退回与重新提交测试报告')
    reportsStore.requestReviewer(report.reportId, 'D01')
    reportsStore.acceptReviewTask(report.reportId, 'D01', { actorName: '王医生' })
    await flushPromises()

    await rowByTitle(wrapper, '退回与重新提交测试报告')
      .findAll('button')
      .find((button) => button.text() === '查看详情')
      .trigger('click')
    await flushPromises()

    const promptSpy = vi.spyOn(ElMessageBox, 'prompt').mockResolvedValue({ value: '请补充检查依据' })
    await drawerButton(wrapper, '退回修改').trigger('click')
    await flushPromises()
    expect(report.status).toBe('returned')
    expect(report.returnReason).toContain('检查依据')
    expect(report.reviewTasks[0].status).toBe('completed')
    expect(report.reviewTasks[0].outcome).toBe('returned')

    await drawerButton(wrapper, '重新提交审核').trigger('click')
    await flushPromises()
    expect(report.status).toBe('pending_review')
    expect(report.reviewTasks).toHaveLength(2)
    expect(reportsStore.getActiveReviewTask(report).status).toBe('pending_accept')
    promptSpy.mockRestore()
  })

  it('MDT 报告审核合并至最终意见确认，页面给出提示', async () => {
    const { wrapper } = mountView()
    await flushPromises()
    await wrapper.findAll('.report-tab')[1].trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('MDT 报告审核已合并到主治医生确认最终意见环节')
    expect(wrapper.text()).toContain('不再提供重复审核')
  })
})
