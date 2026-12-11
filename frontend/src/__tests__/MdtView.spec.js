import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { ElMessageBox } from 'element-plus'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import MdtView from '../views/doctor/MdtView.vue'
import { useMdtStore } from '../stores/mdt'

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

function findDrawer(wrapper, title) {
  return wrapper.findAll('.el-drawer').find((item) => item.text().includes(title))
}

async function openAndGenerateSummary(wrapper) {
  await wrapper.find('.mdt-summary-trigger').trigger('click')
  await flushPromises()

  const drawer = findDrawer(wrapper, '阶段性总结')
  await drawer
    .findAll('button')
    .find((item) => item.text() === '生成阶段性总结')
    .trigger('click')
  await flushPromises()
}

async function generateFinalOpinionForTask(wrapper) {
  await openAndGenerateSummary(wrapper)
  await findDrawer(wrapper, '阶段性总结')
    .findAll('button')
    .find((item) => item.text() === '关闭')
    .trigger('click')
  await flushPromises()

  await wrapper.find('.mdt-final-trigger').trigger('click')
  await flushPromises()
  await findDrawer(wrapper, '最终综合意见')
    .findAll('button')
    .find((item) => item.text() === '生成最终综合意见')
    .trigger('click')
  await flushPromises()
}

describe('MdtView 会诊室', () => {
  it('渲染视频会诊区与附件入口', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.mdt-video').exists()).toBe(true)
    expect(wrapper.text()).toContain('视频会诊')
    expect(wrapper.text()).toContain('已连接（模拟）')
    expect(wrapper.findAll('.mdt-video-thumb').length).toBeGreaterThan(0)
    expect(wrapper.findAll('.mdt-video__controls button')).toHaveLength(4)
    expect(wrapper.findAll('.attach-btn')).toHaveLength(2)

    await wrapper.get('[aria-label="关闭麦克风"]').trigger('click')
    expect(wrapper.get('[aria-label="打开麦克风"]').exists()).toBe(true)

    await wrapper
      .findAll('.mdt-video__controls button')
      .find((item) => item.text() === '结束会议')
      .trigger('click')
    expect(wrapper.text()).toContain('视频会议已结束')
  })

  it('渲染任务列表、讨论消息、患者信息与参与医生', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.mdt-taskbar').exists()).toBe(true)
    expect(wrapper.findAllComponents({ name: 'ElOption' })).toHaveLength(2)
    expect(wrapper.find('.mdt-chat__topic, .mdt-chat__title h2').text()).toContain(
      '反复胸痛伴气短',
    )
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(8)

    const firstMessage = wrapper.findAll('.mdt-msg')[0]
    expect(firstMessage.text()).toContain('王医生')
    expect(firstMessage.text()).toContain('心血管内科')
    expect(firstMessage.text()).toContain('09:40')

    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('P20260001')
    expect(wrapper.text()).toContain('间断性胸闷')
    expect(wrapper.findAll('.doctor-item')).toHaveLength(4)
    expect(wrapper.text()).toContain('李主任')
    expect(wrapper.text()).toContain('呼吸内科')
  })

  it('切换会诊任务后展示对应的讨论与患者', async () => {
    const wrapper = mountView()
    await flushPromises()

    await selectTask(wrapper, 1)
    await flushPromises()

    expect(wrapper.text()).toContain('慢性肾脏病合并高血压的用药调整')
    expect(wrapper.text()).toContain('周志强')
    expect(wrapper.text()).toContain('P20260005')
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(7)
    expect(wrapper.findAll('.doctor-item')).toHaveLength(3)
    expect(wrapper.text()).toContain('已完成')
    expect(wrapper.find('.mdt-end').exists()).toBe(false)
    expect(wrapper.text()).toContain('会诊已结束，仅可查看历史消息')
    expect(wrapper.findAll('.mdt-msg__reply')).toHaveLength(0)
    expect(wrapper.find('.ai-workflow').exists()).toBe(false)
    expect(wrapper.findAll('.mdt-msg')[0].text()).toContain('肌酐较上次升高')
  })

  it('展示 AI 主智能体与专科智能体分析面板', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('会诊协调智能体')
    expect(wrapper.text()).toContain('病例整理 · 专科调度 · 流程协调 · 结果汇总')
    expect(wrapper.text()).toContain('汇总心血管、影像与呼吸专科意见')
    expect(wrapper.text()).toContain('结构化病例摘要')
    expect(wrapper.text()).toContain('已完成的调度任务')
    expect(wrapper.text()).toContain('当前协调状态')
    expect(wrapper.findAll('.agent-item')).toHaveLength(3)

    const detail = wrapper.find('.agent-detail')
    expect(detail.text()).toContain('专业分析意见')
    expect(detail.text()).toContain('冠脉 CTA')
    expect(detail.text()).toContain('分析依据')
    expect(detail.text()).toContain('需要进一步关注的问题')
  })

  it('切换专科智能体展示对应的独立分析结果', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.findAll('.agent-item')[1].trigger('click')
    await flushPromises()

    const detail = wrapper.find('.agent-detail')
    expect(detail.text()).toContain('右肺上叶 6 mm 磨玻璃结节')
    expect(detail.text()).toContain('结节直径小于 8 mm')
    expect(detail.text()).toContain('6 个月复查间隔是否足够')
    expect(detail.text()).not.toContain('冠脉 CTA')
  })

  it('切换会诊任务后 AI 面板内容同步更新', async () => {
    const wrapper = mountView()
    await flushPromises()

    await selectTask(wrapper, 1)
    await flushPromises()

    expect(wrapper.findAll('.agent-item')).toHaveLength(2)
    expect(wrapper.text()).toContain('肌酐升高伴尿微量白蛋白增多')
    expect(wrapper.text()).toContain('会诊已结束，AI 协作结果已归档')
    expect(wrapper.find('.agent-detail').text()).toContain('肌酐较上次升高')
    expect(wrapper.text()).not.toContain('右肺上叶 6 mm 磨玻璃结节')
  })

  it('讨论区区分医生、主智能体与专科智能体三类消息', async () => {
    const wrapper = mountView()
    await flushPromises()

    const messages = wrapper.findAll('.mdt-msg')
    expect(messages).toHaveLength(8)
    expect(messages.filter((item) => item.classes().includes('mdt-msg--doctor'))).toHaveLength(6)
    expect(wrapper.findAll('.mdt-msg--main_agent')).toHaveLength(1)
    expect(wrapper.findAll('.mdt-msg--specialist_agent')).toHaveLength(1)

    const main = wrapper.find('.mdt-msg--main_agent')
    expect(main.text()).toContain('会诊协调智能体')
    expect(main.text()).toContain('AI · 主智能体')
    expect(main.text()).toContain('已汇总三位专科意见')

    const specialist = wrapper.find('.mdt-msg--specialist_agent')
    expect(specialist.text()).toContain('心血管智能体')
    expect(specialist.text()).toContain('AI · 专科智能体')
    expect(specialist.text()).toContain('补充心血管专科意见')
    expect(main.text()).not.toEqual(specialist.text())
  })

  it('医生回复主智能体后收到模拟追问回复', async () => {
    const wrapper = mountView()
    await flushPromises()

    const mainMessage = wrapper.find('.mdt-msg--main_agent')
    const replyButton = mainMessage.findAll('button').find((button) => button.text() === '回复')
    await replyButton.trigger('click')
    await flushPromises()

    expect(wrapper.find('.mdt-composer__reply').text()).toContain('回复 @会诊协调智能体')

    await wrapper.find('.mdt-composer__input').setValue('请优先安排 CTA 检查。')
    await wrapper.find('.mdt-composer__send').trigger('click')
    await flushPromises()

    const messages = wrapper.findAll('.mdt-msg')
    expect(messages).toHaveLength(10)

    const aiReply = messages[messages.length - 1]
    expect(aiReply.classes()).toContain('mdt-msg--main_agent')
    expect(aiReply.text()).toContain('同步到专科意见汇总')
    expect(aiReply.text()).toContain('回复 @王医生')
  })

  it('医生追问专科智能体后收到对应专业的模拟回复', async () => {
    const wrapper = mountView()
    await flushPromises()

    const specialistMessage = wrapper.find('.mdt-msg--specialist_agent')
    const replyButton = specialistMessage
      .findAll('button')
      .find((button) => button.text() === '回复')
    await replyButton.trigger('click')
    await flushPromises()

    expect(wrapper.find('.mdt-composer__reply').text()).toContain('回复 @心血管智能体')

    await wrapper.find('.mdt-composer__input').setValue('如果 CTA 结果正常，还需要造影吗？')
    await wrapper.find('.mdt-composer__send').trigger('click')
    await flushPromises()

    const messages = wrapper.findAll('.mdt-msg')
    const aiReply = messages[messages.length - 1]
    expect(aiReply.classes()).toContain('mdt-msg--specialist_agent')
    expect(aiReply.text()).toContain('心血管智能体')
    expect(aiReply.text()).toContain('仍建议优先完成冠脉 CTA')
  })

  it('展示五个会诊阶段及当前进度', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.mdt-stage')).toHaveLength(5)
    expect(wrapper.findAll('.mdt-stage--done')).toHaveLength(2)
    expect(wrapper.findAll('.mdt-stage--active')).toHaveLength(1)
    expect(wrapper.findAll('.mdt-stage--pending')).toHaveLength(2)
    expect(wrapper.find('.mdt-stage--active').text()).toContain('多方讨论与互动')

    await selectTask(wrapper, 1)
    await flushPromises()

    expect(wrapper.findAll('.mdt-stage--done')).toHaveLength(5)
    expect(wrapper.findAll('.mdt-stage--active')).toHaveLength(0)
  })

  it('可生成阶段性总结并推进到总结阶段', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.mdt-summary-trigger').trigger('click')
    await flushPromises()

    let drawer = findDrawer(wrapper, '阶段性总结')
    expect(drawer.text()).toContain('尚未生成阶段性总结')

    await drawer
      .findAll('button')
      .find((item) => item.text() === '生成阶段性总结')
      .trigger('click')
    await flushPromises()

    drawer = findDrawer(wrapper, '阶段性总结')
    expect(drawer.text()).toContain('当前讨论概况')
    expect(drawer.text()).toContain('AI 生成 · 待医生确认')
    expect(drawer.text()).toContain('心血管智能体倾向尽早 CTA')
    expect(wrapper.find('.mdt-stage--active').text()).toContain('阶段性总结')
  })

  it('重新生成总结会保留历史版本且内容可切换', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openAndGenerateSummary(wrapper)

    await findDrawer(wrapper, '阶段性总结')
      .findAll('button')
      .find((item) => item.text() === '重新生成')
      .trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.summary-version')).toHaveLength(2)
    expect(findDrawer(wrapper, '阶段性总结').text()).toContain('初版总结基础上')

    await wrapper.findAll('.summary-version')[0].trigger('click')
    await flushPromises()
    expect(findDrawer(wrapper, '阶段性总结').text()).toContain('本次会诊围绕 54 岁男性')
    expect(findDrawer(wrapper, '阶段性总结').text()).not.toContain('初版总结基础上')
  })

  it('医生确认总结后进入综合意见阶段', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openAndGenerateSummary(wrapper)

    await findDrawer(wrapper, '阶段性总结')
      .findAll('button')
      .find((item) => item.text() === '确认总结')
      .trigger('click')
    await flushPromises()

    const drawer = findDrawer(wrapper, '阶段性总结')
    expect(drawer.text()).toContain('AI 生成 · 已确认')
    expect(drawer.text()).toContain('确认时间')
    expect(wrapper.find('.mdt-stage--active').text()).toContain('综合意见与医生确认')
    expect(
      drawer.findAll('button').find((item) => item.text() === '重新生成').attributes('disabled'),
    ).toBeDefined()
  })

  it('不同会诊任务的阶段性总结相互独立', async () => {
    const wrapper = mountView()
    await flushPromises()

    await selectTask(wrapper, 1)
    await flushPromises()
    await wrapper.find('.mdt-summary-trigger').trigger('click')
    await flushPromises()

    const drawer = findDrawer(wrapper, '阶段性总结')
    expect(drawer.text()).toContain('慢性肾脏病合并高血压患者的用药调整')
    expect(drawer.text()).toContain('肾内科与用药安全智能体')
    expect(drawer.text()).toContain('AI 生成 · 已确认')
    expect(drawer.findAll('button').some((item) => item.text() === '确认总结')).toBe(false)
    expect(
      drawer.findAll('button').find((item) => item.text() === '重新生成').attributes('disabled'),
    ).toBeDefined()
  })

  it('待解决问题可触发专科补充分析并在完成后返回讨论', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openAndGenerateSummary(wrapper)
    await findDrawer(wrapper, '阶段性总结')
      .findAll('button')
      .find((item) => item.text() === '关闭')
      .trigger('click')
    await flushPromises()

    const dispatchButton = wrapper.find('.ai-action--dispatch')
    expect(dispatchButton.exists()).toBe(true)
    await dispatchButton.trigger('click')
    await flushPromises()

    let dispatchItems = wrapper.findAll('.dispatch-item')
    const dispatchItem = dispatchItems[dispatchItems.length - 1]
    expect(dispatchItem.text()).toContain('心血管智能体')
    expect(dispatchItem.text()).toContain('进行中')
    expect(dispatchItem.text()).toContain('CTA 与 6 个月随访')

    await dispatchItem
      .findAll('button')
      .find((item) => item.text() === '完成调度并返回讨论')
      .trigger('click')
    await flushPromises()

    dispatchItems = wrapper.findAll('.dispatch-item')
    expect(dispatchItems[dispatchItems.length - 1].text()).toContain('已完成')
    expect(wrapper.find('.mdt-stage--active').text()).toContain('多方讨论与互动')
    expect(wrapper.text()).toContain('返回医生讨论')
  })

  it('条件不足时禁止生成最终综合意见并给出提示', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('需先完成阶段性总结')
    expect(wrapper.find('.ai-action--final').attributes('disabled')).toBeDefined()

    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()

    const drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('尚未生成最终综合意见')
    expect(
      drawer.findAll('button').find((item) => item.text() === '生成最终综合意见').attributes('disabled'),
    ).toBeDefined()
  })

  it('可生成最终综合意见并展示六个部分', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openAndGenerateSummary(wrapper)
    await findDrawer(wrapper, '阶段性总结')
      .findAll('button')
      .find((item) => item.text() === '关闭')
      .trigger('click')
    await flushPromises()

    expect(wrapper.find('.ai-action--final').attributes('disabled')).toBeUndefined()

    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()

    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '生成最终综合意见')
      .trigger('click')
    await flushPromises()

    const drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('AI 生成 · 待医生审核')
    ;['病例摘要', '专科分析意见', '医生讨论意见', '综合分析与建议', '尚存分歧与风险', '后续建议'].forEach(
      (title) => expect(drawer.text()).toContain(title),
    )
    expect(drawer.text()).toContain('MDT-20261207-01')
    expect(drawer.text()).toContain('生成时间')
    expect(drawer.text()).toContain('来源：会诊协调智能体')
  })

  it('重新生成最终综合意见会保留历史版本', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openAndGenerateSummary(wrapper)
    await findDrawer(wrapper, '阶段性总结')
      .findAll('button')
      .find((item) => item.text() === '关闭')
      .trigger('click')
    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()
    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '生成最终综合意见')
      .trigger('click')
    await flushPromises()

    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '重新生成')
      .trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.final-version')).toHaveLength(2)
    expect(findDrawer(wrapper, '最终综合意见').text()).toContain(
      '在阶段性总结与医生补充讨论基础上更新',
    )

    await wrapper.findAll('.final-version')[0].trigger('click')
    await flushPromises()
    expect(findDrawer(wrapper, '最终综合意见').text()).toContain('综合专科与医生意见')
    expect(findDrawer(wrapper, '最终综合意见').text()).not.toContain(
      '在阶段性总结与医生补充讨论基础上更新',
    )
  })

  it('关闭后重新打开可继续查看最终综合意见', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openAndGenerateSummary(wrapper)
    await findDrawer(wrapper, '阶段性总结')
      .findAll('button')
      .find((item) => item.text() === '关闭')
      .trigger('click')
    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()
    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '生成最终综合意见')
      .trigger('click')
    await flushPromises()

    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '关闭')
      .trigger('click')
    await flushPromises()

    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()

    const drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('病例摘要')
    expect(drawer.findAll('.final-version')).toHaveLength(1)
  })

  it('已结束会诊仅可查看已有综合意见且不能重新生成', async () => {
    const wrapper = mountView()
    await flushPromises()

    await selectTask(wrapper, 1)
    await flushPromises()

    expect(wrapper.find('.ai-workflow').exists()).toBe(false)

    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()

    const drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('慢性肾脏病 3 期')
    expect(drawer.text()).toContain('AI 生成 · 待医生审核')
    expect(drawer.text()).not.toContain('右肺上叶 6 mm')
    expect(
      drawer.findAll('button').find((item) => item.text() === '重新生成').attributes('disabled'),
    ).toBeDefined()
    expect(drawer.findAll('button').some((item) => item.text().includes('归档'))).toBe(false)
    expect(drawer.findAll('button').some((item) => item.text() === '确认')).toBe(false)
  })

  it('发送消息后显示在讨论区末尾', async () => {
    const wrapper = mountView()
    await flushPromises()

    const input = wrapper.find('.mdt-composer__input')
    await input.setValue('补充：建议同步复查心电图与心肌酶。')
    await flushPromises()

    await wrapper.find('.mdt-composer__send').trigger('click')
    await flushPromises()

    const messages = wrapper.findAll('.mdt-msg')
    expect(messages).toHaveLength(9)
    expect(messages[messages.length - 1].text()).toContain('建议同步复查心电图与心肌酶')
    expect(input.element.value).toBe('')
  })

  it('输入为空时发送按钮禁用', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('.mdt-composer__send').attributes('disabled')).toBeDefined()
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(8)

    await wrapper.find('.mdt-composer__input').setValue('   ')
    await wrapper.find('.mdt-composer__send').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(8)
  })

  it('回复消息时展示回复对象并带入新消息', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.findAll('.mdt-msg__reply')[0].trigger('click')
    await flushPromises()

    expect(wrapper.find('.mdt-composer__reply').text()).toContain('回复 @王医生')

    await wrapper.find('.mdt-composer__input').setValue('同意，建议先完善冠脉 CTA。')
    await wrapper.find('.mdt-composer__send').trigger('click')
    await flushPromises()

    const messages = wrapper.findAll('.mdt-msg')
    const lastMessage = messages[messages.length - 1]
    expect(lastMessage.text()).toContain('回复 @王医生')
    expect(lastMessage.text()).toContain('同意，建议先完善冠脉 CTA')
    expect(wrapper.find('.mdt-composer__reply').exists()).toBe(false)
  })

  it('展示患者公开消息与补充资料，并支持医生公开回复', async () => {
    const wrapper = mountView()
    await flushPromises()
    const store = useMdtStore()

    store.sendPatientMessage('MDT-20261207-01', 'P20260001', '最近活动后仍有些胸闷。')
    store.addPatientSupplement('MDT-20261207-01', 'P20260001', {
      symptoms: '活动后胸闷，休息后缓解。',
      change: '近两天发作次数减少。',
      attachmentName: '血压记录.pdf',
    })
    await flushPromises()

    await wrapper.find('.patient-comm-btn').trigger('click')
    await flushPromises()
    const drawer = wrapper
      .findAll('.el-drawer')
      .find((item) => item.text().includes('患者沟通'))
    expect(drawer.text()).toContain('最近活动后仍有些胸闷')
    expect(drawer.text()).toContain('患者')

    await wrapper
      .findAll('.comm-tab')
      .find((item) => item.text().includes('补充资料'))
      .trigger('click')
    await flushPromises()
    expect(drawer.text()).toContain('活动后胸闷，休息后缓解')
    expect(drawer.text()).toContain('近两天发作次数减少')
    expect(drawer.text()).toContain('血压记录.pdf')

    await wrapper
      .findAll('.comm-tab')
      .find((item) => item.text().includes('患者交流'))
      .trigger('click')
    await wrapper.find('.comm-reply textarea').setValue('请继续记录血压，如胸闷加重及时告知。')
    await wrapper.find('.comm-reply button').trigger('click')
    await flushPromises()

    const patientVisible = store.getPublicMessages('MDT-20261207-01', 'P20260001')
    expect(patientVisible.some((item) => item.content.includes('请继续记录血压'))).toBe(true)
    expect(
      patientVisible.find((item) => item.content.includes('请继续记录血压'))?.messageType,
    ).toBe('doctor_public')
  })

  it('患者补充资料按会诊任务隔离，无资料时展示空状态', async () => {
    const wrapper = mountView()
    await flushPromises()
    const store = useMdtStore()

    store.addPatientSupplement('MDT-20261207-02', 'P20260005', {
      symptoms: '双下肢水肿。',
    })
    await flushPromises()

    await wrapper.find('.patient-comm-btn').trigger('click')
    await wrapper
      .findAll('.comm-tab')
      .find((item) => item.text().includes('补充资料'))
      .trigger('click')
    await flushPromises()

    expect(wrapper.find('.el-drawer').text()).not.toContain('双下肢水肿')
    expect(
      wrapper
        .findAll('.el-drawer')
        .find((item) => item.text().includes('患者沟通'))
        .text(),
    ).toContain('暂未提交补充资料')
  })

  it('展示患者参与状态并同步患者的拒绝原因', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('患者已接受')

    const store = useMdtStore()
    const task = store.getTask('MDT-20261207-01')
    store.setParticipation(task.id, 'declined')
    task.declineReason = '时间冲突，无法参加'
    await flushPromises()

    expect(wrapper.text()).toContain('患者已拒绝')
    expect(wrapper.text()).toContain('拒绝原因：时间冲突，无法参加')

    store.setParticipation(task.id, 'joined')
    await flushPromises()
    expect(wrapper.text()).toContain('患者已进入会诊室')
  })

  it('发起会诊：选择患者与医生后创建新任务并自动切换', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.mdt-taskbar__create').trigger('click')
    await flushPromises()

    const submit = wrapper
      .findAll('.el-dialog__footer button')
      .find((button) => button.text() === '确认发起')

    await submit.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('请选择患者')

    const selects = wrapper.find('.el-dialog').findAllComponents({ name: 'ElSelect' })
    expect(selects.length).toBeGreaterThanOrEqual(2)
    selects[0].vm.$emit('update:modelValue', 'P20260003')
    selects[1].vm.$emit('update:modelValue', ['D02', 'D03'])

    await wrapper.find('input[placeholder="请输入会诊主题"]').setValue('糖尿病随访方案讨论')
    await wrapper
      .find('input[placeholder="例如：明确胸痛病因与后续随访方案"]')
      .setValue('明确血糖控制目标与随访计划')
    await wrapper
      .find('textarea[placeholder="请简要描述主诉、现病史与检查结果"]')
      .setValue('患者血糖控制欠佳，需讨论下一步检查与用药方案。')
    await wrapper
      .find('input[placeholder="例如：2026-12-20 15:00"]')
      .setValue('2026-12-20 15:00')
    await flushPromises()

    await submit.trigger('click')
    await flushPromises()
    await flushPromises()

    expect(wrapper.find('.mdt-taskbar').text()).toContain('王建国')
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(1)
    const created = useMdtStore()
      .tasks.find((item) => item.topic === '糖尿病随访方案讨论')
    expect(created?.participation).toBe('invited')
    expect(created?.scheduledAt).toBe('2026-12-20 15:00')
    expect(wrapper.text()).toContain('发起会诊：明确血糖控制目标与随访计划')
    expect(wrapper.text()).toContain('糖尿病随访方案讨论')
    expect(wrapper.findAll('.doctor-item')).toHaveLength(3)
    expect(wrapper.text()).toContain('李主任')
    expect(wrapper.text()).toContain('赵主任')
    expect(wrapper.find('.mdt-end').exists()).toBe(true)
    expect(wrapper.text()).toContain('该会诊尚未调度专科智能体')

    const stages = wrapper.findAll('.mdt-stage')
    expect(stages).toHaveLength(5)
    expect(wrapper.find('.mdt-stage--active').text()).toContain('病例整理')

    await wrapper.find('.ai-action--intake').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('已完成病例整理')
    expect(wrapper.text()).toContain('待分配专科智能体')
    expect(wrapper.find('.mdt-stage--active').text()).toContain('专科独立分析')
  })

  it('结束会诊需要二次确认，结束后禁止发送并保留历史消息', async () => {
    const wrapper = mountView()
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')

    await wrapper.find('.mdt-end').trigger('click')
    await flushPromises()
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalledTimes(1)
    expect(confirmSpy.mock.calls[0][0]).toContain('无法继续发送消息')

    expect(wrapper.text()).toContain('会诊已结束，仅可查看历史消息')
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(8)
    expect(wrapper.find('.mdt-composer__input').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.mdt-composer__send').attributes('disabled')).toBeDefined()
    expect(wrapper.findAll('.mdt-msg__reply')).toHaveLength(0)
    expect(wrapper.find('.mdt-end').exists()).toBe(false)
    expect(wrapper.find('.mdt-chat__status').text()).toContain('已完成')
    expect(wrapper.text()).toContain('结束于')

    confirmSpy.mockRestore()
  })

  it('医生可编辑六部分并保存审核版本，AI 原始版本完整保留', async () => {
    const wrapper = mountView()
    await flushPromises()

    await generateFinalOpinionForTask(wrapper)

    let drawer = findDrawer(wrapper, '最终综合意见')
    await drawer.findAll('button').find((item) => item.text() === '编辑审核').trigger('click')
    await flushPromises()

    drawer = findDrawer(wrapper, '最终综合意见')
    const inputs = drawer.findAll('.final-edit-input')
    expect(inputs).toHaveLength(6)

    await inputs[0].setValue('医生审核后的病例摘要。')
    await inputs[3].setValue('医生审核后的综合分析。')
    await drawer.findAll('button').find((item) => item.text() === '保存修改').trigger('click')
    await flushPromises()

    drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('医生审核后的病例摘要。')
    expect(drawer.text()).toContain('AI 生成 · 审核中')
    expect(drawer.text()).toContain('审核医生：王医生')

    await drawer.findAll('.final-tab').find((item) => item.text() === 'AI 原始版本').trigger('click')
    await flushPromises()

    const aiView = findDrawer(wrapper, '最终综合意见')
    expect(aiView.text()).toContain('患者男性，54 岁，因“反复胸闷')
    expect(aiView.text()).not.toContain('医生审核后的病例摘要。')
  })

  it('审核完成后二次确认最终意见，确认后禁止修改', async () => {
    const wrapper = mountView()
    await flushPromises()

    await generateFinalOpinionForTask(wrapper)
    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '编辑审核')
      .trigger('click')
    await flushPromises()
    await findDrawer(wrapper, '最终综合意见')
      .findAll('.final-edit-input')[0]
      .setValue('确认前的审核摘要。')
    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '保存修改')
      .trigger('click')
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')

    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '确认最终意见')
      .trigger('click')
    await flushPromises()
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalledTimes(1)

    let drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('AI 生成 · 已确认')
    expect(drawer.text()).toContain('确认医生：王医生')
    expect(drawer.text()).toContain('版本 1')
    expect(drawer.findAll('button').some((item) => item.text() === '编辑审核')).toBe(false)
    expect(drawer.findAll('button').some((item) => item.text() === '重新生成')).toBe(false)
    expect(drawer.findAll('.final-edit-input')).toHaveLength(0)

    await drawer.findAll('button').find((item) => item.text() === '关闭').trigger('click')
    await flushPromises()
    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()
    drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('AI 生成 · 已确认')

    confirmSpy.mockRestore()
  })

  it('未确认最终意见时不能归档', async () => {
    const wrapper = mountView()
    await flushPromises()

    await selectTask(wrapper, 1)
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm')

    await wrapper.find('.mdt-archive').trigger('click')
    await flushPromises()

    expect(confirmSpy).not.toHaveBeenCalled()
    expect(wrapper.find('.mdt-chat__status').text()).toContain('已完成')
    expect(wrapper.find('.mdt-chat__status').text()).not.toContain('已归档')

    confirmSpy.mockRestore()
  })

  it('已结束会诊可审核确认并归档，归档后全部只读且记录保留', async () => {
    const wrapper = mountView()
    await flushPromises()

    await selectTask(wrapper, 1)
    await flushPromises()

    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()
    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '编辑审核')
      .trigger('click')
    await flushPromises()
    await findDrawer(wrapper, '最终综合意见')
      .findAll('.final-edit-input')[0]
      .setValue('归档前的医生审核摘要。')
    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '保存修改')
      .trigger('click')
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')

    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '确认最终意见')
      .trigger('click')
    await flushPromises()
    await flushPromises()

    await findDrawer(wrapper, '最终综合意见')
      .findAll('button')
      .find((item) => item.text() === '关闭')
      .trigger('click')
    await flushPromises()

    await wrapper.find('.mdt-archive').trigger('click')
    await flushPromises()
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalledTimes(2)
    expect(wrapper.find('.mdt-chat__status').text()).toContain('已归档')
    expect(wrapper.text()).toContain('归档于')
    expect(wrapper.text()).toContain('会诊已归档，仅可查看完整历史记录')
    expect(wrapper.find('.mdt-archive').exists()).toBe(false)
    expect(wrapper.find('.ai-workflow').exists()).toBe(false)
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(7)

    await wrapper.find('.mdt-final-trigger').trigger('click')
    await flushPromises()

    const drawer = findDrawer(wrapper, '最终综合意见')
    expect(drawer.text()).toContain('该会诊已归档，最终综合意见只读')
    expect(drawer.text()).toContain('归档前的医生审核摘要。')
    expect(drawer.findAll('button').some((item) => item.text() === '编辑审核')).toBe(false)
    expect(drawer.findAll('button').some((item) => item.text() === '确认最终意见')).toBe(false)
    expect(drawer.findAll('button').some((item) => item.text().includes('归档'))).toBe(false)

    await drawer.findAll('button').find((item) => item.text() === '关闭').trigger('click')
    await flushPromises()
    await selectTask(wrapper, 0)
    await flushPromises()
    await selectTask(wrapper, 1)
    await flushPromises()

    expect(wrapper.text()).toContain('已归档')
    expect(wrapper.findAll('.mdt-msg')).toHaveLength(7)

    confirmSpy.mockRestore()
  })
})
