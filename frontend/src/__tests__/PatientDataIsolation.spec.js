import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientHomeView from '../views/patient/PatientHomeView.vue'
import PatientCasesView from '../views/patient/PatientCasesView.vue'
import PatientReportsView from '../views/patient/PatientReportsView.vue'
import PatientProfileView from '../views/patient/PatientProfileView.vue'
import router from '../router'
import { useAuthStore } from '../stores/auth'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

let authStore

function mountView(component) {
  const pinia = createPinia()
  setActivePinia(pinia)
  authStore = useAuthStore(pinia)
  authStore.registerPatient({
    phone: '13700002222',
    password: 'abc123',
    code: '123456',
  })

  return mount(component, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
}

describe('新注册患者的数据隔离', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('新患者首页不展示张明远的健康档案与就诊记录', async () => {
    const wrapper = mountView(PatientHomeView)
    await flushPromises()

    expect(wrapper.text()).toContain('患者2222')
    expect(wrapper.text()).not.toContain('张明远')
    expect(wrapper.text()).not.toContain('青霉素过敏')
    expect(wrapper.text()).toContain('暂无就诊记录')
    expect(wrapper.text()).toContain('暂无复诊安排')
    expect(wrapper.findAll('.pending-item')).toHaveLength(0)
  })

  it('新患者病例页显示零统计与空状态', async () => {
    const wrapper = mountView(PatientCasesView)
    await flushPromises()

    expect(wrapper.findAll('.case-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('暂无病例记录')
    expect(wrapper.text()).toContain('病例总数')
    expect(authStore.currentPatientProfile.id).not.toBe('P20260001')
  })

  it('新患者报告页显示零统计与空状态', async () => {
    const wrapper = mountView(PatientReportsView)
    await flushPromises()

    expect(wrapper.findAll('.report-card')).toHaveLength(0)
    expect(wrapper.text()).toContain('暂无报告')
    expect(wrapper.text()).toContain('报告总数')
  })

  it('新患者个人中心展示独立资料与空健康档案', async () => {
    const wrapper = mountView(PatientProfileView)
    await flushPromises()

    expect(wrapper.text()).toContain('患者2222')
    expect(wrapper.text()).not.toContain('张明远')
    expect(wrapper.text()).not.toContain('青霉素过敏')
    expect(wrapper.text()).toContain('暂无记录')
    expect(wrapper.text()).toContain('未设置')
    expect(wrapper.text()).toContain(authStore.currentPatientProfile.id)
  })
})
