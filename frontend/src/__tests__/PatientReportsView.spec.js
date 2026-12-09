import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientReportsView from '../views/patient/PatientReportsView.vue'
import { useAuthStore } from '../stores/auth'
import { useReportsStore } from '../stores/reports'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).login({ account: '13800002048', password: '123456' })

  return mount(PatientReportsView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('患者端我的报告', () => {
  it('展示问诊/会诊报告统计与报告列表', async () => {
    const wrapper = mountView()
    await flushPromises()

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(3)
    expect(cards[0].text()).toContain('报告总数')
    expect(cards[0].text()).toContain('5')
    expect(cards[1].text()).toContain('待查看报告')
    expect(cards[1].text()).toContain('2')
    expect(cards[2].text()).toContain('会诊报告')
    expect(cards[2].text()).toContain('2')

    const reportCards = wrapper.findAll('.report-card')
    expect(reportCards).toHaveLength(5)
    expect(reportCards[0].text()).toContain('AI 问诊报告 · 胸闷气短')
    expect(reportCards[0].text()).toContain('12-08')
    expect(reportCards[0].text()).toContain('问诊报告')
    expect(reportCards[0].text()).toContain('AI 多智能体问诊')
    expect(reportCards[0].text()).toContain('待查看')
  })

  it('支持按报告名称与摘要搜索', async () => {
    const wrapper = mountView()
    await flushPromises()

    const search = wrapper.find('.toolbar__search input')

    await search.setValue('咳嗽发热')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(1)

    await search.setValue('多学科')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(2)
  })

  it('支持按报告类型与报告状态筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    expect(selects.length).toBe(2)

    selects[0].vm.$emit('update:modelValue', '会诊报告')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(2)

    selects[0].vm.$emit('update:modelValue', '')
    selects[1].vm.$emit('update:modelValue', '待查看')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(2)
  })

  it('点击问诊报告展示摘要、AI 建议与后续建议', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.report-card').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('基本报告信息')
    expect(drawer.text()).toContain('报告摘要')
    expect(drawer.text()).toContain('AI 辅助建议')
    expect(drawer.text()).toContain('后续健康建议')
    expect(drawer.text()).toContain('不替代医生诊断')
    expect(drawer.text()).not.toContain('检查指标')
  })

  it('会诊报告展示参与专家与医生审核意见', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.findAll('.report-card')[3].trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('会诊报告')
    expect(drawer.text()).toContain('参与会诊专家')
    expect(drawer.text()).toContain('医生审核意见')
    expect(drawer.text()).toContain('王医生')
    expect(drawer.text()).toContain('多学科会诊')
  })

  it('展示结束问诊后生成的报告', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    useAuthStore(pinia).login({ account: '13800002048', password: '123456' })
    useReportsStore(pinia).addConsultationReport({
      patientId: 'P20260001',
      topic: '测试问诊症状',
      summary: '本次问诊生成的摘要。',
      advice: ['建议前往门诊复诊。'],
    })

    const wrapper = mount(PatientReportsView, {
      global: {
        plugins: [pinia, ElementPlus],
        components: { ...ElementPlusIconsVue },
      },
    })
    await flushPromises()

    const cards = wrapper.findAll('.report-card')
    expect(cards).toHaveLength(6)
    expect(cards[0].text()).toContain('AI 问诊报告 · 测试问诊症状')
    expect(wrapper.text()).toContain('共 6 份报告')
  })

  it('无匹配结果时展示空状态', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.toolbar__search input').setValue('不存在的报告')
    await flushPromises()

    expect(wrapper.findAll('.report-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('没有匹配的报告')
  })
})
