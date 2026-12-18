import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import MdtView from '../views/doctor/MdtView.vue'
import { useMdtStore } from '../stores/mdt'
import { useReportsStore } from '../stores/reports'
import { buildMdtCollaboration } from '../mock/doctor/mdtCollaboration'
import { getFinalOpinionSeed } from '../mock/doctor/mdtFinalOpinions'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(MdtView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

function selectTask(wrapper, index) {
  const select = wrapper.findComponent({ name: 'ElSelect' })
  const option = wrapper.findAllComponents({ name: 'ElOption' })[index]
  select.vm.$emit('update:modelValue', option.props('value'))
  select.vm.$emit('change', option.props('value'))
  return flushPromises()
}

describe('MdtView 会诊室（当前 AI 协作流程）', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('渲染视频会诊区、任务选择、消息、患者信息与附件入口', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.mdt-video').exists()).toBe(true)
    expect(wrapper.text()).toContain('视频会诊')
    expect(wrapper.text()).toContain('已连接（模拟）')
    expect(wrapper.findAll('.mdt-video__controls button')).toHaveLength(4)
    expect(wrapper.find('.mdt-video__end').text()).toContain('结束会诊')
    expect(wrapper.findAll('.attach-btn')).toHaveLength(2)
    expect(wrapper.findAll('.mdt-msg').length).toBeGreaterThan(0)
    expect(wrapper.find('.mdt-taskbar').exists()).toBe(true)
    expect(wrapper.findAllComponents({ name: 'ElOption' })).toHaveLength(2)
    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('患者信息')
    expect(wrapper.text()).toContain('会诊收费方案')
    expect(wrapper.text()).not.toContain('阶段性总结')
    expect(wrapper.find('.mdt-summary-trigger').exists()).toBe(false)
    expect(wrapper.find('.mdt-final-trigger').exists()).toBe(false)
  })

  it('结束会诊后不生成报告，视频区移除并进入等待 AI 工作区', async () => {
    const wrapper = mountView()
    await flushPromises()
    const reportsStore = useReportsStore()
    const before = reportsStore.getAllReports().length
    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')

    await wrapper.find('.mdt-video__end').trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(wrapper.find('.mdt-video').exists()).toBe(false)
    expect(wrapper.find('.mdt-ai-workspace').exists()).toBe(true)
    expect(wrapper.text()).toContain('会诊已结束，等待 AI 分析')
    expect(reportsStore.getAllReports().length).toBe(before)
    expect(useMdtStore().getTask('MDT-20261207-01').collaborationStatus).toBe('pending')
    expect(wrapper.text()).not.toContain('阶段性总结')
    confirmSpy.mockRestore()
  })

  it('切换已完成会诊后直接展示 AI 协作结果与最终意见审核入口', async () => {
    const wrapper = mountView()
    await flushPromises()

    await selectTask(wrapper, 1)
    await flushPromises()

    expect(wrapper.find('.mdt-video').exists()).toBe(false)
    expect(wrapper.find('.mdt-ai-workspace').exists()).toBe(true)
    expect(wrapper.text()).toContain('AI 分析完成，等待医生审核')
    expect(wrapper.text()).toContain('审核 / 修改最终意见')
    expect(wrapper.text()).toContain('公开讨论记录')
    expect(wrapper.text()).toContain('会诊收费方案')
    expect(wrapper.text()).toContain('已确认收费方案')
  })

  it('刷新页面后从 Store 恢复会诊工作区和最终意见', async () => {
    const firstPinia = createPinia()
    setActivePinia(firstPinia)
    const firstStore = useMdtStore(firstPinia)
    const task = firstStore.getTask('MDT-20261207-02')
    const seed = getFinalOpinionSeed('MDT-20261207-02')[0]
    const restoredOpinion = {
      ...seed,
      id: 'FO-REFRESH-RESTORE',
      status: '审核中',
      reviewContent: null,
      content: {
        ...seed.content,
        analysis: '刷新后仍保留的最终综合意见',
      },
    }
    firstStore.setDoctorWorkspace([
      {
        ...task,
        finalOpinions: [restoredOpinion],
        collaborationStatus: 'awaiting_review',
        aiStep: 4,
        aiRound: 1,
        stage: 5,
        messages: task.messages ?? [],
        aiAnalysis: buildMdtCollaboration(task.id, task, 1),
      },
    ])
    await nextTick()

    const secondPinia = createPinia()
    setActivePinia(secondPinia)
    const wrapper = mount(MdtView, {
      global: {
        plugins: [secondPinia, ElementPlus],
        components: { ...ElementPlusIconsVue },
      },
    })
    await flushPromises()

    expect(wrapper.find('.mdt-ai-workspace').exists()).toBe(true)
    expect(wrapper.text()).toContain('刷新后仍保留的最终综合意见')
    expect(wrapper.text()).toContain('编辑审核')
    expect(wrapper.text()).toContain('确认最终意见')
  })

  it('发起会诊时可选择免费/收费方案并写入统一 Store', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper
      .findAll('button')
      .find((item) => item.text().includes('发起会诊'))
      .trigger('click')
    await flushPromises()
    const dialog = wrapper.find('.el-dialog')
    expect(dialog.text()).toContain('收费方式')
    expect(dialog.text()).toContain('免费会诊')

    await dialog.find('input[placeholder="请输入会诊主题"]').setValue('新会诊测试主题')
    await dialog
      .find('input[placeholder="例如：明确胸痛病因与后续随访方案"]')
      .setValue('测试会诊目的')
    await dialog
      .find('textarea[placeholder="请简要描述主诉、现病史与检查结果"]')
      .setValue('测试病情摘要')
    await dialog.find('input[placeholder="例如：2026-12-20 15:00"]').setValue('2026-12-22 15:00')

    const selects = dialog.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', 'P20260001')
    selects[1].vm.$emit('update:modelValue', 'paid')
    selects[2].vm.$emit('update:modelValue', ['D02'])
    await flushPromises()

    const numberInput = dialog.findComponent({ name: 'ElInputNumber' })
    numberInput.vm.$emit('update:modelValue', 299)
    await flushPromises()

    await dialog
      .findAll('button')
      .find((item) => item.text() === '确认发起')
      .trigger('click')
    await flushPromises()

    const tasks = useMdtStore().tasks
    const created = tasks.find((item) => item.topic === '新会诊测试主题')
    expect(created).toBeTruthy()
    expect(created.feeType).toBe('paid')
    expect(created.feeAmount).toBe(299)
    expect(created.feeConfirmedAt).toBe('')
    expect(wrapper.text()).toContain('新会诊测试主题')
  })
})
