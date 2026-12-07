import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import MdtRecordsView from '../views/doctor/MdtRecordsView.vue'

function mountView() {
  return mount(MdtRecordsView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

async function openDetailOfRow(wrapper, rowIndex) {
  const row = wrapper.findAll('.el-table__row')[rowIndex]
  const buttons = row.findAll('button')
  await buttons[buttons.length - 1].trigger('click')
  await flushPromises()
}

describe('MdtRecordsView 会诊记录', () => {
  it('渲染统计卡与第一页会诊记录', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('会诊记录')
    expect(wrapper.text()).toContain('查看历史会诊过程')

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(3)
    expect(cards[0].text()).toContain('会诊总数')
    expect(cards[0].text()).toContain('4')
    expect(cards[1].text()).toContain('已完成')
    expect(cards[1].text()).toContain('2')
    expect(cards[2].text()).toContain('进行中')
    expect(cards[2].text()).toContain('2')

    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(3)
    expect(rows[0].text()).toContain('MDT-20261205-01')
    expect(rows[0].text()).toContain('张明远')
    expect(rows[0].text()).toContain('心血管智能体')
    expect(rows[0].text()).toContain('已完成')
  })

  it('支持关键词搜索（编号 / 主题 / 患者）', async () => {
    const wrapper = mountView()
    await flushPromises()

    const search = wrapper.find('.toolbar__search input')

    await search.setValue('周志强')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('MDT-20261206-02')

    await search.setValue('甲状腺')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('MDT-20261128-02')
  })

  it('支持按会诊状态筛选与分页', async () => {
    const wrapper = mountView()
    await flushPromises()

    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', '已完成')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(2)

    wrapper.findComponent({ name: 'ElSelect' }).vm.$emit('update:modelValue', '')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(3)

    await wrapper.find('.btn-next').trigger('click')
    await flushPromises()
    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(1)
    expect(rows[0].text()).toContain('MDT-20261128-02')
  })

  it('详情抽屉展示患者、时间线、冲突与确认结果', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openDetailOfRow(wrapper, 0)

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('反复胸痛伴气短：冠心病风险评估')
    expect(drawer.text()).toContain('张明远')
    expect(drawer.text()).toContain('P20260001')
    expect(drawer.text()).toContain('分诊智能体')
    expect(drawer.text()).toContain('会诊过程时间线')
    expect(drawer.findAll('.el-timeline-item')).toHaveLength(5)
    expect(drawer.text()).toContain('病例摘要生成')
    expect(drawer.text()).toContain('意见冲突及处理结果')
    expect(drawer.text()).toContain('存在意见分歧')
    expect(drawer.text()).toContain('最终综合建议')
    expect(drawer.text()).toContain('医生确认结果')
    expect(drawer.text()).toContain('已确认')
  })

  it('进行中的会诊展示等待医生确认', async () => {
    const wrapper = mountView()
    await flushPromises()

    await openDetailOfRow(wrapper, 1)

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('周志强')
    expect(drawer.text()).toContain('P20260005')
    expect(drawer.text()).toContain('进行中')
    expect(drawer.text()).toContain('等待医生确认')
    expect(drawer.findAll('.el-timeline-item')).toHaveLength(3)
  })
})
