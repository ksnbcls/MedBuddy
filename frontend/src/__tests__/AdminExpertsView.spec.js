import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import AdminExpertsView from '../views/admin/AdminExpertsView.vue'

function mountView() {
  return mount(AdminExpertsView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('管理端专家管理', () => {
  it('展示专家列表并支持状态筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.el-table__row')).toHaveLength(8)
    expect(wrapper.text()).toContain('李主任')
    expect(wrapper.text()).toContain('待审核')

    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', '待审核')
    await flushPromises()

    expect(wrapper.findAll('.el-table__row')).toHaveLength(3)
  })

  it('通过审核后更新专家状态', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.el-table__body .el-button').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('李主任')
    expect(drawer.text()).toContain('通过审核')

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    const approveButton = drawer
      .findAll('button')
      .find((item) => item.text() === '通过审核')
    await approveButton.trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(wrapper.findAll('.el-table__row')[0].text()).toContain('已入驻')

    confirmSpy.mockRestore()
  })
})
