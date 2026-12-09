import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import AdminUsersView from '../views/admin/AdminUsersView.vue'

function mountView() {
  return mount(AdminUsersView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

function dialogSave(wrapper) {
  return wrapper
    .findAll('.el-dialog__footer button')
    .find((item) => item.text() === '保存')
}

describe('管理端用户管理', () => {
  it('展示用户列表并支持搜索与筛选', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.el-table__row')).toHaveLength(8)
    expect(wrapper.text()).toContain('张明远')
    expect(wrapper.text()).toContain('共 12 位用户')

    const search = wrapper.find('.toolbar__search input')
    await search.setValue('王医生')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
    expect(wrapper.text()).toContain('U1002')

    await search.setValue('')
    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', '医生')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(3)

    selects[0].vm.$emit('update:modelValue', '')
    selects[1].vm.$emit('update:modelValue', '禁用')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(2)
  })

  it('打开用户详情抽屉', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.el-table__body .el-button').trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('张明远')
    expect(drawer.text()).toContain('U1001')
    expect(drawer.text()).toContain('138****2048')
  })

  it('新增用户后列表同步更新', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('.toolbar__create').trigger('click')
    await flushPromises()

    await wrapper.find('input[placeholder="请输入姓名"]').setValue('测试用户')
    await wrapper.find('input[placeholder="请输入 11 位手机号"]').setValue('13912345678')
    await wrapper.find('input[placeholder="选填，用于演示"]').setValue('test@medbuddy.demo')
    await dialogSave(wrapper).trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('测试用户')
    expect(wrapper.text()).toContain('共 13 位用户')
  })

  it('禁用用户需要二次确认并更新状态', async () => {
    const wrapper = mountView()
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    const firstRow = wrapper.findAll('.el-table__row')[0]
    const disableButton = firstRow.findAll('.el-button').find((item) => item.text() === '禁用')
    await disableButton.trigger('click')
    await flushPromises()

    expect(confirmSpy).toHaveBeenCalled()
    expect(firstRow.text()).toContain('禁用')

    confirmSpy.mockRestore()
  })
})
