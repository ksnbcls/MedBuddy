import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientDoctorsView from '../views/patient/PatientDoctorsView.vue'
import { useAuthStore } from '../stores/auth'
import { useDoctorRelationsStore } from '../stores/doctorRelations'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })

  const wrapper = mount(PatientDoctorsView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })

  return { wrapper, pinia }
}

function switchTab(wrapper, label) {
  const tab = wrapper.findAll('.doctor-tab').find((item) => item.text().includes(label))
  return tab.trigger('click')
}

function cardByDoctor(wrapper, name) {
  return wrapper.findAll('.doctor-card').find((item) => item.text().includes(name))
}

describe('患者端我的医生', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示已关联医生、申请与邀请数量', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    const tabs = wrapper.findAll('.doctor-tab')
    expect(tabs).toHaveLength(4)
    expect(tabs[0].text()).toContain('我的医生')
    expect(tabs[1].text()).toContain('查找医生')
    expect(tabs[2].text()).toContain('我的申请')
    expect(tabs[3].text()).toContain('医生邀请')

    expect(wrapper.findAll('.doctor-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('王医生')
    expect(wrapper.text()).toContain('孙主任')
    expect(wrapper.text()).toContain('关联于')

    await switchTab(wrapper, '我的申请')
    await flushPromises()
    expect(wrapper.findAll('.doctor-card')).toHaveLength(4)
    expect(wrapper.text()).toContain('陈医生')
    expect(wrapper.text()).toContain('待审核')

    await switchTab(wrapper, '医生邀请')
    await flushPromises()
    expect(wrapper.text()).toContain('赵主任')
    expect(wrapper.text()).toContain('接受邀请')
  })

  it('支持按姓名、编号和科室查找医生', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await switchTab(wrapper, '查找医生')
    await flushPromises()
    expect(wrapper.findAll('.doctor-card')).toHaveLength(8)

    const search = wrapper.find('.search-toolbar__input input')
    await search.setValue('李主任')
    await flushPromises()
    expect(wrapper.findAll('.doctor-card')).toHaveLength(1)

    await search.setValue('D03')
    await flushPromises()
    expect(wrapper.findAll('.doctor-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('赵主任')

    await search.setValue('')
    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', '心血管内科')
    await flushPromises()
    expect(wrapper.findAll('.doctor-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('王医生')
  })

  it('没有搜索结果时展示空状态', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    await switchTab(wrapper, '查找医生')
    await wrapper.find('.search-toolbar__input input').setValue('不存在的医生')
    await flushPromises()

    expect(wrapper.findAll('.doctor-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('没有找到匹配的医生')
  })

  it('可以申请添加医生并显示待审核状态', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '查找医生')
    await wrapper.find('.search-toolbar__input input').setValue('李主任')
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    const card = cardByDoctor(wrapper, '李主任')
    await card.findAll('button').find((item) => item.text() === '申请添加').trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    const relation = useDoctorRelationsStore(pinia).latestForDoctor('P20260001', 'D02')
    expect(relation.status).toBe('pending')
    expect(relation.initiator).toBe('patient')

    const updatedCard = cardByDoctor(wrapper, '李主任')
    expect(updatedCard.text()).toContain('审核中')
    expect(updatedCard.findAll('button').some((item) => item.text() === '申请添加')).toBe(false)

    confirmSpy.mockRestore()
  })

  it('可以撤销自己发起的待审核申请', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '我的申请')
    const card = cardByDoctor(wrapper, '陈医生')
    expect(card.text()).toContain('撤销申请')

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await card.findAll('button').find((item) => item.text() === '撤销申请').trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()

    expect(useDoctorRelationsStore(pinia).relations.find((item) => item.id === 'R-20261208-01').status).toBe(
      'cancelled',
    )
    expect(cardByDoctor(wrapper, '陈医生').text()).toContain('您已撤销该申请')
  })

  it('可以接受医生邀请并加入我的医生', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '医生邀请')
    const card = cardByDoctor(wrapper, '赵主任')
    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await card.findAll('button').find((item) => item.text() === '接受邀请').trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(useDoctorRelationsStore(pinia).relations.find((item) => item.id === 'R-20261209-01').status).toBe(
      'accepted',
    )
    expect(wrapper.findAll('.doctor-card')).toHaveLength(3)
    expect(wrapper.text()).toContain('赵主任')
    expect(wrapper.text()).toContain('关联于')
  })

  it('可以拒绝医生邀请', async () => {
    const { wrapper, pinia } = mountView()
    await flushPromises()

    await switchTab(wrapper, '医生邀请')
    const card = cardByDoctor(wrapper, '赵主任')
    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    await card.findAll('button').find((item) => item.text() === '拒绝').trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(useDoctorRelationsStore(pinia).relations.find((item) => item.id === 'R-20261209-01').status).toBe(
      'rejected',
    )
    expect(cardByDoctor(wrapper, '赵主任').text()).toContain('已拒绝邀请')
  })

  it('可以查看医生详细资料', async () => {
    const { wrapper } = mountView()
    await flushPromises()

    const card = cardByDoctor(wrapper, '王医生')
    await card.findAll('button').find((item) => item.text() === '查看资料').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('王医生')
    expect(drawer.text()).toContain('D01')
    expect(drawer.text()).toContain('心血管内科')
    expect(drawer.text()).toContain('擅长领域')
  })
})
