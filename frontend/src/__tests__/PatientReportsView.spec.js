import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { ElMessageBox } from 'element-plus'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientReportsView from '../views/patient/PatientReportsView.vue'
import router from '../router'
import { useAuthStore } from '../stores/auth'
import { useReportsStore } from '../stores/reports'
import { useBillingStore } from '../stores/billing'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

async function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  await useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })
  await router.push('/reports')
  await flushPromises()

  const wrapper = mount(PatientReportsView, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  await flushPromises()
  return { wrapper, pinia }
}

async function rowByTitle(wrapper, title) {
  await wrapper.find('.toolbar__search input').setValue(title)
  await flushPromises()
  return wrapper.find('.el-table__row')
}

function createApprovedAiReport(reportsStore, title = '待支付流程测试报告') {
  const report = reportsStore.addConsultationReport({
    patientId: 'P20260001',
    topic: title,
    department: '心血管内科',
    summary: '测试摘要',
    advice: ['测试建议'],
  })
  reportsStore.requestReviewer(report.reportId, 'D01')
  reportsStore.acceptReviewTask(report.reportId, 'D01', { actorName: '王医生' })
  reportsStore.approveReport(report.reportId, {
    actorId: 'D01',
    actorName: '王医生',
    comment: '审核通过',
  })
  return report
}

describe('患者端我的报告（统一报告与支付）', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('审核状态和支付状态独立展示', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.findAll('.stat-card')).toHaveLength(3)
    expect(wrapper.text()).toContain('报告总数')
    expect(wrapper.text()).toContain('待处理')
    expect(wrapper.text()).toContain('可查看')
    expect(wrapper.find('.el-table__header').text()).toContain('问诊开始时间 / 会诊时间')
    expect(wrapper.find('.el-table__header').text()).toContain('科室')
    expect(wrapper.find('.el-table__body').text()).toContain('2026-12-08 09:00')
    expect(wrapper.find('.el-table__body').text()).toContain('心血管内科')

    const paid = await rowByTitle(wrapper, 'AI 问诊报告 · 头晕乏力')
    expect(paid.text()).toContain('已支付，已解锁')
    expect(paid.text()).toContain('查看报告')

    const pending = await rowByTitle(wrapper, 'AI 问诊报告 · 胸闷气短')
    expect(pending.text()).toContain('待审核')
    expect(pending.text()).toContain('选择审核医生')
  })

  it('选择关联医生后生成待医生接受的审核任务', async () => {
    const { wrapper, pinia } = await mountView()
    const reportsStore = useReportsStore(pinia)

    const pendingRow = await rowByTitle(wrapper, 'AI 问诊报告 · 胸闷气短')
    await pendingRow
      .findAll('button')
      .find((item) => item.text() === '选择审核医生')
      .trigger('click')
    await flushPromises()

    const dialog = wrapper.find('.el-dialog')
    expect(dialog.exists()).toBe(true)
    expect(dialog.text()).toContain('从我的关联医生中选择')
    await dialog
      .findAll('button')
      .find((item) => item.text() === '确认选择')
      .trigger('click')
    await flushPromises()

    const report = reportsStore.getAllReports().find((item) => item.title.includes('胸闷气短'))
    expect(report.reviewerId).toBeTruthy()
    expect(reportsStore.getActiveReviewTask(report).status).toBe('pending_accept')
    expect(report.reviewTasks).toHaveLength(1)
  })

  it('审核通过后支付成功才开放完整报告，支付不改变审核状态', async () => {
    const { wrapper, pinia } = await mountView()
    const reportsStore = useReportsStore(pinia)
    const billingStore = useBillingStore(pinia)
    const report = createApprovedAiReport(reportsStore, '支付解锁测试报告')
    await flushPromises()

    expect(report.status).toBe('approved')
    const order = billingStore.getLatestOrderForReport(report.reportId)
    expect(order.status).toBe('pending')
    expect(billingStore.canViewReport(report, 'P20260001')).toBe(false)

    const row = await rowByTitle(wrapper, '支付解锁测试报告')
    expect(row.text()).toContain('待支付')
    await row
      .findAll('button')
      .find((item) => item.text() === '去支付')
      .trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('报告审核已通过，完成支付后开放完整内容')
    expect(drawer.text()).not.toContain('测试摘要')

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await drawer
      .findAll('button')
      .find((item) => item.text() === '模拟支付并解锁')
      .trigger('click')
    await flushPromises()
    expect(confirmSpy).toHaveBeenCalled()
    expect(order.status).toBe('paid')
    expect(report.status).toBe('approved')
    expect(billingStore.canViewReport(report, 'P20260001')).toBe(true)
    expect(wrapper.find('.el-drawer').text()).toContain('测试摘要')
    confirmSpy.mockRestore()
  })

  it('未审核通过时通过 query 也只能查看基本信息，不展示正文', async () => {
    const { wrapper } = await mountView()
    await router.push('/reports?reportId=RPT-MDT-MDT-20261207-01')
    await flushPromises()
    const drawer = wrapper.find('.el-drawer')
    expect(drawer.isVisible()).toBe(true)
    expect(drawer.text()).toContain('待审核')
    expect(drawer.text()).toContain('报告尚未完成审核与开放条件')
    expect(drawer.text()).not.toContain('医生审核意见')
  })

  it('报告列表分页展示，第二列为科室，MDT 首页显示会诊时间', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(4)
    expect(wrapper.find('.el-pagination').exists()).toBe(true)

    const mdtRow = await rowByTitle(wrapper, '胸闷待查多学科会诊报告')
    expect(mdtRow.text()).toContain('会诊时间')
    expect(mdtRow.text()).toContain('2026-12-07 09:40')
    expect(mdtRow.text()).toContain('心血管内科')

    await wrapper.find('.toolbar__search input').setValue('')
    await flushPromises()
    await wrapper.find('.btn-next').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
  })

  it('选择审核医生弹窗支持按科室筛选', async () => {
    const { wrapper, pinia } = await mountView()
    const reportsStore = useReportsStore(pinia)

    const pendingRow = await rowByTitle(wrapper, 'AI 问诊报告 · 胸闷气短')
    await pendingRow
      .findAll('button')
      .find((item) => item.text() === '选择审核医生')
      .trigger('click')
    await flushPromises()

    const dialog = wrapper.find('.el-dialog')
    expect(dialog.find('.reviewer-filter').exists()).toBe(true)
    const select = dialog.findComponent({ name: 'ElSelect' })
    select.vm.$emit('update:modelValue', '心血管内科')
    await flushPromises()
    expect(dialog.text()).toContain('王医生')
    expect(dialog.text()).not.toContain('孙主任')

    await dialog
      .findAll('button')
      .find((item) => item.text() === '确认选择')
      .trigger('click')
    await flushPromises()
    const report = reportsStore.getAllReports().find((item) => item.title.includes('胸闷气短'))
    expect(report.reviewerId).toBe('D01')
  })

  it('不能通过其他患者的 reportId 获取内容', async () => {
    const { wrapper, pinia } = await mountView()
    const reportsStore = useReportsStore(pinia)
    const other = reportsStore.getAllReports().find((item) => item.patientId === 'P20260002')
    expect(other).toBeTruthy()
    expect(reportsStore.getPatientReportById(other.reportId, 'P20260001')).toBeNull()
    await router.push(`/reports?reportId=${other.reportId}`)
    await flushPromises()
    expect(wrapper.find('.el-drawer').isVisible()).toBe(false)
  })
})
