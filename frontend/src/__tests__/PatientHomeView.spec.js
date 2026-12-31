import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientHomeView from '../views/patient/PatientHomeView.vue'
import router from '../router'
import { useAuthStore } from '../stores/auth'

// jsdom 未实现 scrollTo，路由的 scrollBehavior 会触发该调用
if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })

  return mount(PatientHomeView, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('患者端首页', () => {
  it('展示欢迎区、健康状态与患者姓名', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('需关注')
    expect(wrapper.text()).toContain('血压与血脂需持续管理')
    expect(wrapper.text()).toContain('首页')
  })

  it('展示四项健康概览统计', async () => {
    const wrapper = mountView()
    await flushPromises()

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(4)
    expect(cards[0].text()).toContain('最近就诊')
    expect(cards[1].text()).toContain('待复诊')
    expect(cards[2].text()).toContain('未读报告')
    expect(cards[3].text()).toContain('用药提醒')
    expect(cards[1].text()).toContain('2026-12-15')
  })

  it('快捷入口链接到患者端对应页面', async () => {
    const wrapper = mountView()
    await flushPromises()

    const hrefs = wrapper.findAll('a').map((item) => item.attributes('href'))
    expect(hrefs).toContain('/consultation')
    expect(hrefs).toContain('/my-treatment')
    expect(hrefs).toContain('/reports')
    expect(hrefs).not.toContain('/my-cases')
    expect(hrefs).not.toContain('/my-treatment?tab=cases')
  })

  it('展示慢性疾病、过敏史与基础健康指标', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('高血压 2 级')
    expect(wrapper.text()).toContain('高脂血症')
    expect(wrapper.text()).toContain('青霉素过敏')
    expect(wrapper.text()).toContain('172 cm')
    expect(wrapper.text()).toContain('78 kg')
    expect(wrapper.text()).toContain('A 型')
    expect(wrapper.text()).toContain('既往病史')
  })

  it('展示最近就诊记录与复诊提醒时间线', async () => {
    const wrapper = mountView()
    await flushPromises()

    const items = wrapper.findAll('.el-timeline-item')
    expect(items).toHaveLength(3)
    expect(wrapper.text()).toContain('复诊提醒 · 血压与血脂复查')
    expect(wrapper.text()).toContain('报告提醒 · 会诊报告待查看')
    expect(wrapper.text()).toContain('门诊就诊 · 胸闷待查')
    expect(wrapper.text()).toContain('2026-12-15')
    expect(wrapper.text()).toContain('查看全部')
  })
})
