import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientMdtCenterView from '../views/patient/PatientMdtCenterView.vue'
import router from '../router'
import { useAuthStore } from '../stores/auth'
import { useMdtStore } from '../stores/mdt'
import { useReportsStore } from '../stores/reports'
import { useBillingStore } from '../stores/billing'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })
  const wrapper = mount(PatientMdtCenterView, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  return { wrapper, pinia }
}

function switchTab(wrapper, label) {
  return wrapper
    .findAll('.mdt-tab')
    .find((item) => item.text().includes(label))
    .trigger('click')
}

function cardByTopic(wrapper, topic) {
  return wrapper.findAll('.mdt-card').find((item) => item.text().includes(topic))
}

describe('患者端会诊中心', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示邀请、待参加与历史会诊', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    expect(wrapper.findAll('.mdt-tab')).toHaveLength(3)
    expect(wrapper.text()).toContain('胸闷症状复查多学科会诊')
    expect(wrapper.text()).toContain('邀请留言')

    await switchTab(wrapper, '待参加会诊')
    await flushPromises()
    expect(wrapper.findAll('.mdt-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('进入会诊室')

    await switchTab(wrapper, '我的会诊')
    await flushPromises()
    expect(wrapper.text()).toContain('患者参与：已参加')
    expect(wrapper.text()).toContain('报告状态：暂无报告')
    expect(wrapper.text()).toContain('收费方案：¥88.00')
  })

  it('接受邀请前必须确认收费方案', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await cardByTopic(wrapper, '胸闷症状复查多学科会诊')
      .findAll('button')
      .find((item) => item.text() === '确认参加')
      .trigger('click')
    await flushPromises()

    const dialog = wrapper.find('.el-dialog')
    expect(dialog.exists()).toBe(true)
    expect(dialog.text()).toContain('¥88.00')
    expect(dialog.text()).toContain('我已阅读并确认本次会诊收费')
    expect(
      useMdtStore(pinia).getTask('PMDT-20261212-01').participation,
    ).toBe('invited')

    wrapper.findComponent({ name: 'ElCheckbox' }).vm.$emit('update:modelValue', true)
    await flushPromises()
    await dialog
      .findAll('button')
      .find((item) => item.text() === '确认参加')
      .trigger('click')
    await flushPromises()

    expect(
      useMdtStore(pinia).getTask('PMDT-20261212-01').participation,
    ).toBe('accepted')
    expect(useMdtStore(pinia).getTask('PMDT-20261212-01').feeConfirmedAmount).toBe(88)
    expect(wrapper.text()).toContain('已接受')
  })

  it('拒绝邀请时记录原因并更新状态', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()
    const promptSpy = vi
      .spyOn(ElMessageBox, 'prompt')
      .mockResolvedValue({ value: '时间冲突，无法参加' })

    await cardByTopic(wrapper, '胸闷症状复查多学科会诊')
      .findAll('button')
      .find((item) => item.text() === '拒绝')
      .trigger('click')
    await flushPromises()

    expect(promptSpy).toHaveBeenCalled()
    expect(useMdtStore(pinia).getTask('PMDT-20261212-01').declineReason).toContain('时间冲突')
    expect(wrapper.text()).toContain('暂无会诊邀请')
  })

  it('进入会诊室后更新为 joined 并跳转到会诊室路由', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()
    await switchTab(wrapper, '待参加会诊')

    const pushSpy = vi.spyOn(router, 'push').mockResolvedValue()
    await cardByTopic(wrapper, '血压与血脂联合管理会诊')
      .findAll('button')
      .find((item) => item.text() === '进入会诊室')
      .trigger('click')
    await flushPromises()

    expect(useMdtStore(pinia).getTask('PMDT-20261215-01').participation).toBe('joined')
    expect(pushSpy).toHaveBeenCalledWith('/mdt-room/MDT-20261215-01')
    pushSpy.mockRestore()
  })

  it('仅审核通过并支付的报告可查看，未签发报告禁用', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()
    const mdtStore = useMdtStore(pinia)
    const reportsStore = useReportsStore(pinia)
    const billingStore = useBillingStore(pinia)
    mdtStore.completeTask('MDT-20261205-01')
    const reportId = mdtStore.getTask('MDT-20261205-01').reportId
    reportsStore.startReview(reportId, { actorId: 'D01', actorName: '王医生' })
    reportsStore.approveReport(reportId, {
      actorId: 'D01',
      actorName: '王医生',
      comment: '同意签发',
    })
    reportsStore.publishReport(reportId, {
      actorId: 'D01',
      actorName: '王医生',
    })
    const order = billingStore.getLatestOrderForReport(reportId)
    billingStore.payOrder(order.id)
    reportsStore.markReportAccessGranted(reportId, order.paidAt, { actorName: '患者' })
    await switchTab(wrapper, '我的会诊')
    await flushPromises()

    const approved = cardByTopic(wrapper, '反复胸痛伴气短：冠心病风险评估')
    expect(approved.text()).toContain('已支付，已开放')
    const reportButton = approved
      .findAll('button')
      .find((item) => item.text() === '查看会诊报告')
    expect(reportButton.exists()).toBe(true)

    const pending = cardByTopic(wrapper, '肺结节随访方案会诊')
    expect(pending.text()).toContain('暂无报告')
    expect(
      pending.findAll('button').some((item) => item.text() === '查看会诊报告'),
    ).toBe(false)

    const pushSpy = vi.spyOn(router, 'push').mockResolvedValue()
    await reportButton.trigger('click')
    await flushPromises()
    expect(pushSpy).toHaveBeenCalledWith({
      path: '/reports',
      query: { reportId },
    })
    pushSpy.mockRestore()
  })

  it('不同患者的数据相互隔离', () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const store = useMdtStore(pinia)

    expect(store.getInvitations('P20260001')).toHaveLength(1)
    expect(store.getInvitations('P20260002')).toHaveLength(1)
    expect(store.getHistory('P20260002')).toHaveLength(0)
    expect(store.getHistory('P20260001')).toHaveLength(2)
  })
})
