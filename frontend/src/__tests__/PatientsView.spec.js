import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientsView from '../views/doctor/PatientsView.vue'
import { patients } from '../mock/doctor/patients'

function mountView() {
  return mount(PatientsView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

async function openDetailOfFirstPatient(wrapper) {
  const firstRow = wrapper.findAll('.el-table__row')[0]
  const buttons = firstRow.findAll('button')
  await buttons[buttons.length - 1].trigger('click')
  await flushPromises()
}

describe('PatientsView 患者管理', () => {
  it('渲染页面标题、统计卡与第一页患者数据', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('患者管理')
    expect(wrapper.text()).toContain('管理患者基本资料、健康档案及历史诊疗记录')
    expect(wrapper.findAll('.stat-card')).toHaveLength(4)
    expect(wrapper.text()).toContain('患者总数')
    expect(wrapper.text()).toContain('正常患者')
    expect(wrapper.text()).toContain('重点关注')
    expect(wrapper.text()).toContain('待随访患者')

    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(8)
    expect(rows[0].text()).toContain(patients[0].name)
    expect(rows[0].text()).toContain(patients[0].id)
  })

  it('支持按姓名和患者编号实时搜索', async () => {
    const wrapper = mountView()
    await flushPromises()

    const search = wrapper.find('.toolbar__search input')

    await search.setValue('张明远')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).not.toContain('李秀兰')

    await search.setValue('P20260012')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('徐美玲')
  })

  it('支持按患者状态筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', '重点关注')
    await flushPromises()

    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(3)
    rows.forEach((row) => {
      expect(row.text()).toContain('重点关注')
    })
  })

  it('分页可以切换到第二页', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.el-table__row')).toHaveLength(8)

    await wrapper.find('.btn-next').trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.el-table__row')).toHaveLength(4)
    expect(wrapper.text()).toContain('徐美玲')
  })

  it('点击查看详情可以打开抽屉并切换四个 Tab', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openDetailOfFirstPatient(wrapper)

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain(patients[0].name)
    expect(drawer.text()).toContain(patients[0].id)
    expect(drawer.text()).toContain(patients[0].status)

    const tabs = drawer.findAll('.el-tabs__item')
    expect(tabs.map((tab) => tab.text())).toEqual([
      '基本信息',
      '健康档案',
      '历史病例',
      'AI 会诊记录',
    ])

    expect(drawer.text()).toContain('172 cm')

    await tabs[1].trigger('click')
    await flushPromises()
    expect(drawer.text()).toContain('既往病史')
    expect(drawer.text()).toContain('高血压（2018 年确诊）')
    expect(drawer.text()).toContain('青霉素过敏')

    await tabs[2].trigger('click')
    await flushPromises()
    expect(drawer.text()).toContain('胸闷待查')
    expect(drawer.text()).toContain('冠状动脉粥样硬化性心脏病？')

    await tabs[3].trigger('click')
    await flushPromises()
    expect(drawer.text()).toContain('MDT-20261205-01')
    expect(drawer.text()).toContain('分诊智能体')
    expect(drawer.text()).toContain('综合建议')
  })

  it('新增患者表单具备校验，提交后加入本地列表', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.page-header__actions button').trigger('click')
    await flushPromises()

    const saveButton = wrapper
      .findAll('.el-dialog__footer button')
      .find((button) => button.text() === '保存')
    expect(saveButton).toBeTruthy()

    // 空表单提交触发校验（Element Plus 的错误文案有 100ms 防抖）
    await saveButton.trigger('click')
    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('请输入患者姓名')
    })
    expect(wrapper.findAll('.el-table__row')).toHaveLength(8)

    await wrapper.find('input[placeholder="请输入患者姓名"]').setValue('测试患者')
    await wrapper.find('input[placeholder="请输入 11 位手机号"]').setValue('13900001111')
    await flushPromises()

    await saveButton.trigger('click')
    await vi.waitFor(() => {
      expect(wrapper.findAll('.el-table__row')[0].text()).toContain('测试患者')
    })

    const rows = wrapper.findAll('.el-table__row')
    expect(rows[0].text()).toContain('P20260013')
    expect(wrapper.findAll('.stat-card')[0].text()).toContain('13')
  })
})
