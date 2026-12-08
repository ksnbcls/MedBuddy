import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientConsultationView from '../views/patient/PatientConsultationView.vue'

function mountView() {
  return mount(PatientConsultationView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('患者端 AI 智能问诊', () => {
  it('展示欢迎引导、快捷症状与患者信息', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('AI 多智能体辅助问诊')
    expect(wrapper.text()).toContain('不能代替医生诊断')
    expect(wrapper.findAll('.welcome__chips .quick-chip')).toHaveLength(4)
    expect(wrapper.text()).toContain('胸闷气短')
    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('P20260001')
    expect(wrapper.text()).toContain('青霉素过敏')
    expect(wrapper.text()).toContain('高血压 2 级')
    expect(wrapper.text()).toContain('待开始')
  })

  it('点击快捷症状后展示完整的多智能体讨论过程', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.welcome__chips .quick-chip').trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.msg--patient')).toHaveLength(1)

    await vi.waitFor(
      () => {
        expect(wrapper.findAll('.msg--main_agent')).toHaveLength(2)
      },
      { timeout: 5000 },
    )

    expect(wrapper.findAll('.msg')).toHaveLength(6)
    expect(wrapper.findAll('.msg--specialist_agent')).toHaveLength(3)
    expect(wrapper.text()).toContain('心血管智能体')
    expect(wrapper.text()).toContain('呼吸智能体')
    expect(wrapper.text()).toContain('用药安全智能体')
    expect(wrapper.text()).toContain('阶段性小结')
    expect(wrapper.text()).toContain('初步建议')
    expect(wrapper.text()).toContain('进行中')
    expect(wrapper.text()).toContain('当前主诉')
    expect(wrapper.text()).toContain('已调度智能体')
  })

  it('输入自定义症状后返回对应的专科建议', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper
      .find('.composer__input')
      .setValue('最近咳嗽、低热三天，咽喉有点痛。')
    await flushPromises()
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(wrapper.find('.composer__input').element.value).toBe('')

    await vi.waitFor(
      () => {
        expect(wrapper.findAll('.msg--main_agent')).toHaveLength(2)
      },
      { timeout: 5000 },
    )

    expect(wrapper.findAll('.msg')).toHaveLength(5)
    expect(wrapper.text()).toContain('上呼吸道感染')
    expect(wrapper.text()).toContain('呼吸智能体')
    expect(wrapper.text()).toContain('用药安全智能体')
    expect(wrapper.findAll('.msg--patient')).toHaveLength(1)
  })

  it('输入为空时发送按钮禁用且不产生消息', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.composer__send').attributes('disabled')).toBeDefined()

    await wrapper.find('.composer__input').setValue('   ')
    await wrapper.find('.composer__send').trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.msg')).toHaveLength(0)
    expect(wrapper.text()).toContain('AI 多智能体辅助问诊')
  })
})
