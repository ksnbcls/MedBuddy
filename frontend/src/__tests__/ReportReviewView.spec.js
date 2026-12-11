import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import ReportReviewView from '../views/doctor/ReportReviewView.vue'
import { useReportsStore } from '../stores/reports'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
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

function findDrawerButton(wrapper, label) {
  return wrapper
    .findAll('.report-review-drawer button, .el-drawer button')
    .find((button) => button.text() === label)
}

describe('医生端统一报告审核', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示 AI 问诊与 MDT 会诊两个 Tab，并按类型隔离', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    const tabs = wrapper.findAll('.report-tab')
    expect(tabs).toHaveLength(2)
    expect(tabs[0].text()).toContain('AI 问诊报告')
    expect(tabs[1].text()).toContain('MDT 会诊报告')
    expect(wrapper.findAll('.stat-card')).toHaveLength(4)

    const aiTitles = wrapper.findAll('.report-title').map((item) => item.text())
    expect(aiTitles.some((title) => title.includes('AI 问诊报告'))).toBe(true)

    await tabs[1].trigger('click')
    await flushPromises()
    const mdtTitles = wrapper.findAll('.report-title').map((item) => item.text())
    expect(mdtTitles.some((title) => title.includes('多学科会诊报告'))).toBe(true)
    expect(mdtTitles.some((title) => title.includes('AI 问诊报告'))).toBe(false)
    expect(wrapper.text()).toContain('会诊任务')
  })

  it('支持状态筛选并动态计算统计', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    const select = wrapper.findAllComponents({ name: 'ElSelect' })[0]
    select.vm.$emit('update:modelValue', 'pending_review')
    await flushPromises()

    const rows = wrapper.findAll('.el-table__row')
    expect(rows.length).toBeGreaterThan(0)
    rows.forEach((row) => expect(row.text()).toContain('待审核'))
  })

  it('只展示当前医生报告与公共报告，并支持认领', async () => {
    const { wrapper, pinia } = mountView()
    const store = useReportsStore(pinia)
    const otherReport = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      reviewerId: 'D02',
      sourceId: 'CONSULT-OTHER',
      title: '其他医生的报告',
      content: { summary: '其他医生负责' },
    })
    await flushPromises()

    expect(wrapper.text()).not.toContain('其他医生的报告')
    expect(otherReport.reviewerId).toBe('D02')

    const publicRow = wrapper.findAll('.el-table__row').find((row) => row.text().includes('公共队列'))
    expect(publicRow).toBeTruthy()
    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await publicRow
      .findAll('button')
      .find((button) => button.text() === '认领报告')
      .trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(wrapper.text()).not.toContain('公共队列')
    confirmSpy.mockRestore()
  })

  it('完成开始审核、编辑、通过和签发，发布后只读', async () => {
    const { wrapper, pinia } = mountView()
    const store = useReportsStore(pinia)
    const report = store.createReport({
      reportType: 'ai_consultation',
      patientId: 'P20260001',
      reviewerId: 'D01',
      sourceId: 'CONSULT-FLOW',
      title: '流程测试 AI 报告',
      content: { summary: '原始总结', advice: ['原始建议'], conclusion: '原始结论' },
    })
    await flushPromises()

    await rowByTitle(wrapper, '流程测试 AI 报告')
      .findAll('button')
      .find((button) => button.text() === '查看详情')
      .trigger('click')
    await flushPromises()

    await findDrawerButton(wrapper, '开始审核').trigger('click')
    await flushPromises()
    expect(report.status).toBe('reviewing')

    await findDrawerButton(wrapper, '编辑报告').trigger('click')
    await flushPromises()
    const summaryInput = wrapper.find('.edit-form textarea')
    await summaryInput.setValue('医生修改后的总结')
    await findDrawerButton(wrapper, '保存修改').trigger('click')
    await flushPromises()
    expect(report.version).toBe(2)
    expect(report.content.summary).toBe('医生修改后的总结')

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await findDrawerButton(wrapper, '审核通过').trigger('click')
    await flushPromises()
    expect(report.status).toBe('approved')

    await findDrawerButton(wrapper, '签发发布').trigger('click')
    await flushPromises()
    expect(report.status).toBe('published')
    expect(report.publishedAt).toBeTruthy()
    expect(findDrawerButton(wrapper, '编辑报告')).toBeUndefined()
    expect(wrapper.text()).toContain('报告已发布，内容只读')
    expect(confirmSpy).toHaveBeenCalledTimes(2)
  })

  it('退回必须填写原因，修改后可重新提交并保留历史', async () => {
    const { wrapper, pinia } = mountView()
    const store = useReportsStore(pinia)
    const report = store.createReport({
      reportType: 'mdt_consultation',
      patientId: 'P20260001',
      doctorId: 'D01',
      reviewerId: 'D01',
      sourceId: 'MDT-RETURN-TEST',
      title: '退回流程 MDT 报告',
      content: { summary: '原始总结' },
    })
    await flushPromises()

    await wrapper.findAll('.report-tab')[1].trigger('click')
    await flushPromises()
    await rowByTitle(wrapper, '退回流程 MDT 报告')
      .findAll('button')
      .find((button) => button.text() === '查看详情')
      .trigger('click')
    await flushPromises()
    await findDrawerButton(wrapper, '开始审核').trigger('click')
    await flushPromises()

    const promptSpy = vi
      .spyOn(ElMessageBox, 'prompt')
      .mockResolvedValue({ value: '需要补充检查依据' })
    await findDrawerButton(wrapper, '退回修改').trigger('click')
    await flushPromises()
    expect(promptSpy).toHaveBeenCalled()
    expect(report.status).toBe('returned')
    expect(report.returnReason).toContain('补充检查依据')

    await findDrawerButton(wrapper, '编辑报告').trigger('click')
    await wrapper.find('.edit-form textarea').setValue('修订后的总结')
    await findDrawerButton(wrapper, '保存修改').trigger('click')
    await flushPromises()
    expect(report.version).toBe(2)

    await findDrawerButton(wrapper, '重新提交审核').trigger('click')
    await flushPromises()
    expect(report.status).toBe('pending_review')
    expect(report.history.map((item) => item.action)).toContain('returned')
    expect(report.history.map((item) => item.action)).toContain('resubmitted')
  })

  it('已发布报告只读，且展示统一报告来源与历史', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await wrapper.findAll('.report-tab')[1].trigger('click')
    await flushPromises()

    const publishedRow = wrapper.findAll('.el-table__row').find((row) => row.text().includes('已发布'))
    expect(publishedRow).toBeTruthy()
    await publishedRow
      .findAll('button')
      .find((button) => button.text() === '查看详情')
      .trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('来源记录')
    expect(drawer.text()).toContain('版本与操作历史')
    expect(drawer.text()).toContain('已发布')
    expect(findDrawerButton(wrapper, '编辑报告')).toBeUndefined()
    expect(findDrawerButton(wrapper, '签发发布')).toBeUndefined()
  })
})
