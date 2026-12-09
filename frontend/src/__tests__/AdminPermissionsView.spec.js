import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import AdminPermissionsView from '../views/admin/AdminPermissionsView.vue'

function mountView() {
  return mount(AdminPermissionsView, {
    global: {
      plugins: [ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('管理端角色与权限', () => {
  it('展示三个角色与权限矩阵', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.role-tab')).toHaveLength(3)
    expect(wrapper.text()).toContain('患者')
    expect(wrapper.text()).toContain('医生/专家')
    expect(wrapper.text()).toContain('管理员')
    expect(wrapper.findAll('.el-table__row')).toHaveLength(10)
    expect(wrapper.findAll('.el-checkbox')).toHaveLength(50)
  })

  it('管理员角色默认拥有全部权限，取消勾选后同步变化', async () => {
    const wrapper = mountView()
    await flushPromises()

    await wrapper.findAll('.role-tab')[2].trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.el-checkbox.is-checked')).toHaveLength(50)

    await wrapper.findAll('.el-checkbox input')[0].setValue(false)
    await flushPromises()

    expect(wrapper.findAll('.el-checkbox.is-checked')).toHaveLength(49)
  })

  it('提供恢复默认与保存入口', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('恢复默认')
    expect(wrapper.text()).toContain('保存权限')
    expect(wrapper.text()).toContain('不会提交后端')
  })
})
