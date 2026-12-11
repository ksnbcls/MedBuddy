import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientsView from '../views/doctor/PatientsView.vue'
import { currentDoctorId } from '../mock/doctor/mdtRooms'
import { useDoctorRelationsStore } from '../stores/doctorRelations'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mount(PatientsView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  return { wrapper, pinia }
}

function switchTab(wrapper, label) {
  return wrapper
    .findAll('.patient-tab')
    .find((item) => item.text().includes(label))
    .trigger('click')
}

function rowByPatient(wrapper, name) {
  return wrapper.findAll('.el-table__row').find((row) => row.text().includes(name))
}

describe('PatientsView 患者管理（医患关联）', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('我的患者仅展示已关联患者', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    const tabs = wrapper.findAll('.patient-tab')
    expect(tabs[0].text()).toContain('我的患者')
    expect(tabs[1].text()).toContain('查找患者')
    expect(tabs[2].text()).toContain('关联申请')

    expect(wrapper.findAll('.stat-card')).toHaveLength(4)
    expect(wrapper.text()).toContain('我的患者')
    expect(wrapper.findAll('.el-table__row')).toHaveLength(3)
    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('李秀兰')
    expect(wrapper.text()).toContain('刘桂芳')
    expect(wrapper.text()).toContain('已关联')
    expect(wrapper.text()).not.toContain('王建国')
  })

  it('支持按姓名和编号查找患者', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await switchTab(wrapper, '查找患者')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(12)

    const search = wrapper.find('.toolbar__search input')
    await search.setValue('王建国')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)

    await search.setValue('P20260005')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('周志强')
  })

  it('可以搜索患者并发送关联邀请', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '查找患者')
    await wrapper.find('.toolbar__search input').setValue('周志强')
    await flushPromises()

    const promptSpy = vi.spyOn(ElMessageBox, 'prompt').mockResolvedValue({ value: '欢迎加入随访' })
    await rowByPatient(wrapper, '周志强')
      .findAll('button')
      .find((item) => item.text() === '邀请关联')
      .trigger('click')
    await flushPromises()

    expect(promptSpy).toHaveBeenCalled()
    const relation = useDoctorRelationsStore(pinia).latestForDoctor('P20260005', currentDoctorId)
    expect(relation.status).toBe('pending')
    expect(relation.initiator).toBe('doctor')
    expect(relation.message).toBe('欢迎加入随访')

    expect(rowByPatient(wrapper, '周志强').text()).toContain('待审核')
    expect(rowByPatient(wrapper, '周志强').text()).toContain('邀请待处理')
  })

  it('可以接收患者申请并加入我的患者', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '关联申请')
    await flushPromises()
    expect(wrapper.text()).toContain('收到的申请')
    expect(wrapper.text()).toContain('王建国')
    expect(wrapper.text()).toContain('近期血糖控制欠佳')

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await rowByPatient(wrapper, '王建国')
      .findAll('button')
      .find((item) => item.text() === '接受')
      .trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(
      useDoctorRelationsStore(pinia).relations.find((item) => item.id === 'R-20261210-01').status,
    ).toBe('accepted')

    await switchTab(wrapper, '我的患者')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(4)
    expect(wrapper.text()).toContain('王建国')
  })

  it('可以拒绝患者申请', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '关联申请')
    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await rowByPatient(wrapper, '王建国')
      .findAll('button')
      .find((item) => item.text() === '拒绝')
      .trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(
      useDoctorRelationsStore(pinia).relations.find((item) => item.id === 'R-20261210-01').status,
    ).toBe('rejected')
    expect(rowByPatient(wrapper, '王建国').text()).toContain('已拒绝')
  })

  it('可以撤销自己发出的待处理邀请', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '关联申请')
    expect(wrapper.text()).toContain('我发出的邀请')
    expect(wrapper.text()).toContain('陈晓梅')

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await rowByPatient(wrapper, '陈晓梅')
      .findAll('button')
      .find((item) => item.text() === '撤销邀请')
      .trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(
      useDoctorRelationsStore(pinia).relations.find((item) => item.id === 'R-20261210-02').status,
    ).toBe('cancelled')
    expect(rowByPatient(wrapper, '陈晓梅').text()).toContain('已撤销')
  })

  it('重复邀请不会创建新的关联记录', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '查找患者')
    await wrapper.find('.toolbar__search input').setValue('陈晓梅')
    await flushPromises()

    expect(rowByPatient(wrapper, '陈晓梅').text()).toContain('邀请待处理')
    expect(
      rowByPatient(wrapper, '陈晓梅')
        .findAll('button')
        .some((item) => item.text() === '邀请关联'),
    ).toBe(false)

    const before = useDoctorRelationsStore(pinia).relations.length
    useDoctorRelationsStore(pinia).invitePatient({
      doctorId: currentDoctorId,
      patientId: 'P20260004',
    })
    expect(useDoctorRelationsStore(pinia).relations).toHaveLength(before)
  })

  it('不同医生之间的患者与申请数据相互隔离', () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const store = useDoctorRelationsStore(pinia)

    expect(store.getAcceptedPatients(currentDoctorId)).toHaveLength(3)
    expect(store.getAcceptedPatients('D02')).toHaveLength(0)
    expect(store.getReceivedApplications('D02')).toHaveLength(0)
    expect(store.getOutgoingInvitations('D02')).toHaveLength(0)
  })

  it('保留患者详情查看，且不再提供新增患者入口', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    expect(wrapper.text()).not.toContain('新增患者')

    await rowByPatient(wrapper, '张明远')
      .findAll('button')
      .find((item) => item.text() === '查看详情')
      .trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('张明远')
    expect(drawer.text()).toContain('P20260001')
  })
})
