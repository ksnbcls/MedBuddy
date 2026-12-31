import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientMdtRoomView from '../views/patient/PatientMdtRoomView.vue'
import router from '../router'
import { useAuthStore } from '../stores/auth'
import { useMdtStore } from '../stores/mdt'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
  window.requestAnimationFrame = (callback) => callback()
}

async function mountRoom(taskId = 'MDT-20261207-01') {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })
  await router.push(`/mdt-room/${taskId}`)
  await flushPromises()

  const wrapper = mount(PatientMdtRoomView, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  await flushPromises()
  return { wrapper, pinia }
}

describe('患者端 MDT 会诊室', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('通过 taskId 打开会诊室，accepted 状态进入后变为 joined 且不重复创建任务', async () => {
    const { wrapper, pinia } = await mountRoom('MDT-20261207-01')
    const store = useMdtStore(pinia)
    const before = store.tasks.length

    expect(wrapper.text()).toContain('反复胸痛伴气短：冠心病风险评估')
    expect(wrapper.text()).toContain('会诊信息')
    expect(wrapper.text()).toContain('视频会诊')
    expect(wrapper.text()).toContain('会诊交流')
    expect(wrapper.text()).toContain('王医生')
    expect(store.getTask('MDT-20261207-01').participation).toBe('joined')
    expect(store.tasks).toHaveLength(before)
  })

  it('非当前患者不能进入其他患者的会诊室', async () => {
    const { wrapper } = await mountRoom('MDT-20261213-02')
    await flushPromises()

    expect(wrapper.text()).toContain('无权进入该会诊室')
    expect(wrapper.text()).not.toContain('甲状腺结节复查多学科会诊')
  })

  it('展示医生公开消息并隐藏 AI 内部消息', async () => {
    const { wrapper, pinia } = await mountRoom('MDT-20261207-01')
    const store = useMdtStore(pinia)

    expect(wrapper.text()).toContain('患者胸部 CT 提示右肺上叶')
    expect(wrapper.text()).toContain('如果结节 6 个月复查稳定')

    store.publicMessages.push(
      {
        id: 'AI-INTERNAL-1',
        taskId: 'MDT-20261207-01',
        senderRole: 'ai',
        senderName: '主智能体',
        content: '这是 AI 内部推理，不应展示给患者',
        messageType: 'ai_internal',
        visibility: 'doctor',
        createdAt: '2026-12-07 09:50',
      },
      {
        id: 'AI-PENDING-1',
        taskId: 'MDT-20261207-01',
        senderRole: 'ai',
        senderName: '专科智能体',
        content: '这是等待医生确认的内容',
        messageType: 'ai_public_pending',
        visibility: 'doctor',
        createdAt: '2026-12-07 09:51',
      },
    )
    await flushPromises()

    expect(wrapper.text()).not.toContain('AI 内部推理')
    expect(wrapper.text()).not.toContain('等待医生确认的内容')
  })

  it('同步显示医生公开回复且按 taskId 隔离消息', async () => {
    const { wrapper, pinia } = await mountRoom('MDT-20261207-01')
    const store = useMdtStore(pinia)

    store.addDoctorPublicMessage('MDT-20261207-01', {
      doctorId: 'D01',
      name: '王医生',
      department: '心血管内科',
      content: '请继续记录血压，如有胸闷加重及时告知。',
    })
    store.addDoctorPublicMessage('MDT-20261207-02', {
      doctorId: 'D01',
      name: '王医生',
      department: '心血管内科',
      content: '这是其他会诊任务的消息。',
    })
    await flushPromises()

    expect(wrapper.text()).toContain('请继续记录血压')
    expect(wrapper.text()).not.toContain('其他会诊任务的消息')
  })

  it('患者可以发送公开消息', async () => {
    const { wrapper, pinia } = await mountRoom('MDT-20261207-01')
    await wrapper.find('.chat-composer textarea').setValue('最近活动后仍有些胸闷。')
    await wrapper.find('.chat-composer button').trigger('click')
    await flushPromises()

    const message = useMdtStore(pinia)
      .getPublicMessages('MDT-20261207-01', 'P20260001')
      .find((item) => item.content === '最近活动后仍有些胸闷。')
    expect(message?.messageType).toBe('patient_public')
    expect(wrapper.text()).toContain('最近活动后仍有些胸闷')
  })

  it('患者提交补充资料后关联当前 taskId', async () => {
    const { wrapper, pinia } = await mountRoom('MDT-20261207-01')

    await wrapper.findAll('.chat-head button').find((item) => item.text() === '补充资料').trigger('click')
    await flushPromises()
    const dialog = wrapper.find('.el-dialog')
    await dialog.find('textarea').setValue('近两天胸闷次数减少，但仍有活动后气短。')
    await dialog.findAll('.el-dialog__footer button').find((item) => item.text() === '提交').trigger('click')
    await flushPromises()

    const supplements = useMdtStore(pinia).getPatientSupplements('MDT-20261207-01', 'P20260001')
    expect(supplements).toHaveLength(1)
    expect(supplements[0].symptoms).toContain('胸闷次数减少')
    expect(supplements[0].taskId).toBeTruthy()
  })

  it('患者退出只离开会诊室，不结束会诊任务', async () => {
    const { wrapper, pinia } = await mountRoom('MDT-20261207-01')
    const store = useMdtStore(pinia)
    const pushSpy = vi.spyOn(router, 'push').mockResolvedValue()

    await wrapper.findAll('.video-controls button').find((item) => item.text() === '退出会诊').trigger('click')
    await flushPromises()

    expect(store.getTask('MDT-20261207-01').participation).toBe('accepted')
    expect(store.getTask('MDT-20261207-01').taskStatus).toBe('in_progress')
    expect(pushSpy).toHaveBeenCalledWith('/my-treatment?tab=mdt')
    pushSpy.mockRestore()
  })

  it('医生结束会诊后患者端显示已结束并禁止继续发送', async () => {
    const { wrapper, pinia } = await mountRoom('MDT-20261207-01')
    useMdtStore(pinia).completeTask('MDT-20261207-01')
    await flushPromises()

    expect(wrapper.text()).toContain('会诊已结束')
    expect(wrapper.find('.chat-composer textarea').attributes('disabled')).toBeDefined()
  })
})
