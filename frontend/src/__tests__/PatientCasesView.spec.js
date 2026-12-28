import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientCasesView from '../views/patient/PatientCasesView.vue'
import { useAuthStore } from '../stores/auth'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })

  return mount(PatientCasesView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('患者端我的病例', () => {
  it('展示病例统计与病例列表', async () => {
    const wrapper = mountView()
    await flushPromises()

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(4)
    expect(cards[0].text()).toContain('病例总数')
    expect(cards[0].text()).toContain('5')
    expect(cards[1].text()).toContain('待复诊')
    expect(cards[2].text()).toContain('随访中')
    expect(cards[3].text()).toContain('已结案')

    const caseCards = wrapper.findAll('.case-card')
    expect(caseCards).toHaveLength(4)
    expect(wrapper.find('.el-pagination').exists()).toBe(true)
    expect(caseCards[0].text()).toContain('胸闷待查（冠心病待排）')
    expect(caseCards[0].text()).toContain('12-05')
    expect(caseCards[0].text()).toContain('2026')
    expect(caseCards[0].text()).toContain('心血管内科')
    expect(caseCards[0].text()).toContain('王医生')
    expect(caseCards[0].text()).toContain('随访中')
  })

  it('病例列表按页展示，可切换到下一页', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.case-card')).toHaveLength(4)
    await wrapper.find('.btn-next').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('.case-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('高血压 2 级')
  })

  it('支持按诊断、科室或医生搜索', async () => {
    const wrapper = mountView()
    await flushPromises()

    const search = wrapper.find('.toolbar__search input')

    await search.setValue('骨科')
    await flushPromises()
    expect(wrapper.findAll('.case-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('腰肌劳损')

    await search.setValue('高血压')
    await flushPromises()
    expect(wrapper.findAll('.case-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('高血压 2 级')

    await search.setValue('王医生')
    await flushPromises()
    expect(wrapper.findAll('.case-card')).toHaveLength(3)
  })

  it('支持按病例状态与就诊类型筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    expect(selects.length).toBe(2)

    selects[0].vm.$emit('update:modelValue', '待复诊')
    await flushPromises()
    expect(wrapper.findAll('.case-card')).toHaveLength(1)

    selects[0].vm.$emit('update:modelValue', '')
    selects[1].vm.$emit('update:modelValue', '复诊')
    await flushPromises()
    expect(wrapper.findAll('.case-card')).toHaveLength(2)
  })

  it('点击病例卡片打开详情抽屉并展示完整内容', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.case-card').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('胸闷待查（冠心病待排）')
    expect(drawer.text()).toContain('基本就诊信息')
    expect(drawer.text()).toContain('主要症状')
    expect(drawer.text()).toContain('诊断结果')
    expect(drawer.text()).toContain('治疗方案')
    expect(drawer.text()).toContain('用药建议')
    expect(drawer.text()).toContain('硝苯地平控释片')
    expect(drawer.text()).toContain('随访记录')
    expect(drawer.text()).toContain('2026-12-15')
  })

  it('无匹配结果时展示空状态', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.toolbar__search input').setValue('不存在的诊断')
    await flushPromises()

    expect(wrapper.findAll('.case-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('没有匹配的病例')
  })
})
