import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import ReportReviewView from '../views/doctor/ReportReviewView.vue'
import { reports } from '../mock/doctor/reports'

function mountView() {
  return mount(ReportReviewView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

async function openDetailOfRow(wrapper, rowIndex) {
  const row = wrapper.findAll('.el-table__row')[rowIndex]
  const buttons = row.findAll('button')
  await buttons[buttons.length - 1].trigger('click')
  await flushPromises()
}

function findDrawerButton(wrapper, label) {
  return wrapper.findAll('.el-drawer button').find((button) => button.text() === label)
}

async function reviewWith(wrapper, decision, opinion) {
  await wrapper.find('.el-drawer textarea').setValue(opinion)
  await flushPromises()
  await findDrawerButton(wrapper, decision).trigger('click')
  await flushPromises()
}

describe('ReportReviewView 会诊报告', () => {
  it('渲染统计卡与第一页会诊报告列表', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('会诊报告')
    expect(wrapper.text()).toContain('审核会诊报告、综合意见与后续建议')

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(4)
    expect(cards[0].text()).toContain('会诊报告总数')
    expect(cards[0].text()).toContain('5')
    expect(cards[1].text()).toContain('待审核')
    expect(cards[1].text()).toContain('2')
    expect(cards[2].text()).toContain('已通过')
    expect(cards[3].text()).toContain('已驳回')

    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(4)
    expect(rows[0].text()).toContain('CR-20261207-01')
    expect(rows[0].text()).toContain('张明远')
    expect(rows[0].text()).toContain('MDT-20261207-01')
    expect(rows[0].text()).toContain('待审核')
  })

  it('支持关键词搜索（编号 / 名称 / 患者）', async () => {
    const wrapper = mountView()
    await flushPromises()

    const search = wrapper.find('.toolbar__search input')

    await search.setValue('肺结节')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('CR-20261205-02')

    await search.setValue('CR-20261207-02')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('慢性肾病水肿多学科会诊报告')
  })

  it('支持按审核状态筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', '待审核')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(2)

    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', '已驳回')
    await flushPromises()
    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(1)
    expect(rows[0].text()).toContain('CR-20261204-01')
  })

  it('点击查看详情打开抽屉并展示会诊报告内容', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openDetailOfRow(wrapper, 0)

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('胸闷待查多学科会诊报告')
    expect(drawer.text()).toContain('张明远')
    expect(drawer.text()).toContain('主诉及会诊摘要')
    expect(drawer.text()).toContain('参与专家')
    expect(drawer.text()).toContain('专科智能体意见')
    expect(drawer.text()).toContain('医生讨论要点')
    expect(drawer.text()).toContain('综合会诊结论')
    expect(drawer.text()).toContain('风险提示')
    expect(drawer.text()).toContain('随访建议')
    expect(drawer.text()).toContain('审核意见')
    expect(drawer.text()).not.toContain('检查结果')
  })

  it('填写意见后可审核通过，统计与详情同步更新', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openDetailOfRow(wrapper, 0)
    await reviewWith(wrapper, '审核通过', '会诊结论与临床相符，同意签发。')

    await vi.waitFor(() => {
      expect(wrapper.find('.el-drawer').text()).toContain('已完成审核')
    })

    const drawerText = wrapper.find('.el-drawer').text()
    expect(drawerText).toContain('已通过')
    expect(drawerText).toContain('会诊结论与临床相符，同意签发。')

    expect(wrapper.findAll('.stat-card')[1].text()).toContain('1')
    expect(wrapper.findAll('.stat-card')[2].text()).toContain('3')
    expect(findDrawerButton(wrapper, '审核通过')).toBeUndefined()
  })

  it('填写意见后可审核驳回，统计同步更新', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openDetailOfRow(wrapper, 1)
    await reviewWith(wrapper, '审核驳回', '缺少 eGFR 记录，请补充后重新提交会诊。')

    await vi.waitFor(() => {
      expect(wrapper.find('.el-drawer').text()).toContain('已完成审核')
    })

    const drawerText = wrapper.find('.el-drawer').text()
    expect(drawerText).toContain('已驳回')
    expect(drawerText).toContain('缺少 eGFR 记录')

    expect(wrapper.findAll('.stat-card')[3].text()).toContain('2')
    expect(wrapper.findAll('.stat-card')[1].text()).toContain('1')
  })

  it('审核意见为空时不能提交', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openDetailOfRow(wrapper, 0)
    await findDrawerButton(wrapper, '审核通过').trigger('click')
    await flushPromises()

    expect(wrapper.find('.el-drawer').text()).toContain('请填写审核意见后再提交')
    expect(wrapper.findAll('.stat-card')[1].text()).toContain('2')
    expect(findDrawerButton(wrapper, '审核通过')).toBeTruthy()
  })

  it('已审核报告禁止重复审核', async () => {
    const wrapper = mountView()
    await flushPromises()

    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', '已通过')
    await flushPromises()

    await openDetailOfRow(wrapper, 0)

    const drawerText = wrapper.find('.el-drawer').text()
    expect(drawerText).toContain('已完成审核')
    expect(drawerText).toContain('不可重复审核')
    expect(findDrawerButton(wrapper, '审核通过')).toBeUndefined()
    expect(findDrawerButton(wrapper, '审核驳回')).toBeUndefined()
    expect(reports.find((item) => item.id === 'CR-20261206-01').status).toBe('已通过')
  })
})
