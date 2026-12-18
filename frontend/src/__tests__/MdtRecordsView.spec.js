import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import MdtRecordsView from '../views/doctor/MdtRecordsView.vue'

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(MdtRecordsView, {
    global: {
      plugins: [pinia, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

async function searchRecord(wrapper, keyword) {
  await wrapper.find('.toolbar__search input').setValue(keyword)
  await flushPromises()
  return wrapper.find('.el-table__row')
}

describe('MdtRecordsView 会诊记录', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示统计卡、会诊纪要入口和原始对话入口', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.stat-card')).toHaveLength(3)
    expect(wrapper.findAll('.el-table__row')).toHaveLength(3)
    expect(wrapper.text()).toContain('会诊纪要')
    expect(wrapper.text()).toContain('原始对话')
    expect(wrapper.text()).toContain('MDT-20261207-02')
    expect(wrapper.text()).not.toContain('MDT-20261215-01')
    expect(wrapper.text()).not.toContain('待开始')
  })

  it('会诊纪要包含病例摘要、智能体意见与医生确认', async () => {
    const wrapper = mountView()
    await flushPromises()
    const row = await searchRecord(wrapper, 'MDT-20261207-01')
    const button = row.findAll('button').find((item) => item.text() === '会诊纪要')
    await button.trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('会诊纪要')
    expect(drawer.text()).toContain('AI 整理病例摘要')
    expect(drawer.text()).toContain('智能体分析意见')
    expect(drawer.text()).toContain('意见冲突及处理结果')
    expect(drawer.text()).toContain('最终综合建议')
    expect(drawer.text()).toContain('医生确认结果')
  })

  it('完整原始对话支持发言人筛选、关键词搜索并保留 ASR 原文和人工修正原文', async () => {
    const wrapper = mountView()
    await flushPromises()
    const row = await searchRecord(wrapper, 'MDT-20261207-01')
    const button = row.findAll('button').find((item) => item.text() === '原始对话')
    await button.trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('完整原始对话')
    expect(drawer.text()).toContain('ASR 原始转写')
    expect(drawer.text()).toContain('人工修正')
    expect(drawer.text()).toContain('原始识别文本（未被覆盖）')
    expect(drawer.text()).toContain('语音转写')
    expect(drawer.text()).toContain('王医生')

    const selects = drawer.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', '李主任')
    await flushPromises()
    const filtered = drawer.findAll('.raw-message')
    expect(filtered.length).toBeGreaterThan(0)
    expect(filtered.every((item) => item.text().includes('李主任'))).toBe(true)

    const keywordInput = drawer.find('.raw-toolbar .el-input input')
    await keywordInput.setValue('不存在的关键词')
    await flushPromises()
    expect(drawer.text()).toContain('当前筛选条件下暂无公开原始对话记录')
  })
})
