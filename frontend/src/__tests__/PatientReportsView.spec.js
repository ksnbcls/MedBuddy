import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientReportsView from '../views/patient/PatientReportsView.vue'

function mountView() {
  return mount(PatientReportsView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('患者端检查报告', () => {
  it('展示报告统计与报告列表', async () => {
    const wrapper = mountView()
    await flushPromises()

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(3)
    expect(cards[0].text()).toContain('报告总数')
    expect(cards[0].text()).toContain('5')
    expect(cards[1].text()).toContain('待查看报告')
    expect(cards[1].text()).toContain('2')
    expect(cards[2].text()).toContain('异常指标')
    expect(cards[2].text()).toContain('9')

    const reportCards = wrapper.findAll('.report-card')
    expect(reportCards).toHaveLength(5)
    expect(reportCards[0].text()).toContain('胸部 CT 影像报告')
    expect(reportCards[0].text()).toContain('12-05')
    expect(reportCards[0].text()).toContain('影像检查')
    expect(reportCards[0].text()).toContain('医学影像科')
    expect(reportCards[0].text()).toContain('待查看')
  })

  it('支持按报告名称与检查项目搜索', async () => {
    const wrapper = mountView()
    await flushPromises()

    const search = wrapper.find('.toolbar__search input')

    await search.setValue('胸部 CT')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('CT-20261205-018')

    await search.setValue('总胆固醇')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('血脂四项检验报告')
  })

  it('支持按报告类型与报告状态筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    expect(selects.length).toBe(2)

    selects[0].vm.$emit('update:modelValue', '影像检查')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(2)

    selects[0].vm.$emit('update:modelValue', '')
    selects[1].vm.$emit('update:modelValue', '待查看')
    await flushPromises()
    expect(wrapper.findAll('.report-card')).toHaveLength(2)
  })

  it('点击报告打开详情抽屉并展示完整内容', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.report-card').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('基本检查信息')
    expect(drawer.text()).toContain('检查指标')
    expect(drawer.text()).toContain('右肺上叶结节')
    expect(drawer.text()).toContain('AI 辅助解读')
    expect(drawer.text()).toContain('仅供参考')
    expect(drawer.text()).toContain('医生审核意见')
    expect(drawer.text()).toContain('赵主任')
    expect(drawer.text()).toContain('后续健康建议')
  })

  it('异常指标在详情表格中突出显示', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.findAll('.report-card')[1].trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.findAll('.indicator-row--abnormal')).toHaveLength(3)
    expect(drawer.text()).toContain('总胆固醇')
    expect(drawer.text()).toContain('偏高')
    expect(wrapper.findAll('.report-card')[1].text()).toContain('3 项异常')
  })

  it('无匹配结果时展示空状态', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.toolbar__search input').setValue('不存在的检查项目')
    await flushPromises()

    expect(wrapper.findAll('.report-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('没有匹配的报告')
  })
})
