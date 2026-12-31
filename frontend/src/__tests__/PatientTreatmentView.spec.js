import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientTreatmentView from '../views/patient/PatientTreatmentView.vue'
import router from '../router'
import { listAiConsultations } from '@/api/aiConsultations'
import { useAuthStore } from '../stores/auth'
import { clearStoredSession, writeStoredSession } from '@/utils/auth'

vi.mock('@/api/aiConsultations', () => ({
  listAiConsultations: vi.fn(),
}))

const mountedWrappers = []

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

function patientConsultation(overrides = {}) {
  return {
    id: 101,
    consultationNo: 'AIC-20260301-ABC001',
    title: '胸痛问诊',
    chiefComplaint: '胸痛两天，活动后加重',
    status: 'completed',
    riskLevel: 'moderate',
    lastSequenceNo: 4,
    shouldSuggestEnd: true,
    informationGaps: [],
    startedAt: '2026-03-01T09:05:26',
    endedAt: '2026-03-01T09:35:12',
    createdAt: '2026-03-01T09:05:26',
    updatedAt: '2026-03-01T09:35:12',
    ...overrides,
  }
}

function mountTreatment(pinia) {
  const wrapper = mount(PatientTreatmentView, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  mountedWrappers.push(wrapper)
  return wrapper
}

async function mountPreview() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).loginPreview({ account: '13800002048', password: '123456' })
  await router.push('/my-treatment')
  return { pinia, wrapper: mountTreatment(pinia) }
}

function mountApiSession(pinia = createPinia()) {
  setActivePinia(pinia)
  writeStoredSession({
    version: 2,
    mode: 'api',
    tokenType: 'Bearer',
    token: 'signed-patient-token',
    expiresAt: Date.now() + 3600000,
    user: {
      accountId: 101,
      account: '13800002048',
      name: '张明远',
      role: 'patient',
      patientId: 501,
      doctorId: null,
    },
  })
  const authStore = useAuthStore(pinia)
  authStore.restore()
  return { pinia, authStore }
}

function tab(wrapper, label) {
  return wrapper.findAll('.care-tab').find((item) => item.text().includes(label))
}

beforeEach(async () => {
  window.localStorage.clear()
  clearStoredSession()
  listAiConsultations.mockReset()
  setActivePinia(createPinia())
  await router.replace('/login')
})

afterEach(() => {
  while (mountedWrappers.length) mountedWrappers.pop().unmount()
  vi.restoreAllMocks()
  window.localStorage.clear()
  clearStoredSession()
})

describe('患者端我的诊疗', () => {
  it('默认展示问诊记录，开始时间精确到分钟', async () => {
    listAiConsultations.mockResolvedValue({
      items: [patientConsultation()],
      page: 1,
      pageSize: 8,
      total: 1,
    })
    const { pinia } = mountApiSession()
    await router.push('/my-treatment')
    const wrapper = mountTreatment(pinia)
    await flushPromises()

    expect(wrapper.text()).toContain('我的诊疗')
    expect(wrapper.findAll('.care-tab')).toHaveLength(2)
    expect(wrapper.text()).not.toContain('病例记录')
    expect(wrapper.find('.care-tab--active').text()).toContain('问诊记录')
    expect(listAiConsultations).toHaveBeenCalledWith({ page: 1, pageSize: 8 })
    expect(wrapper.find('.record-card').text()).toContain('胸痛问诊')
    expect(wrapper.find('.record-card').text()).not.toContain('AIC-20260301-ABC001')
    expect(wrapper.find('.record-card').text()).not.toContain('中风险')
    expect(wrapper.find('.record-card__time').text()).toContain('问诊开始')
    expect(wrapper.find('.record-card__time').text()).toContain('2026-03-01 09:05')
    expect(wrapper.text()).not.toContain('2026-03-01 09:05:26')

    const pushSpy = vi.spyOn(router, 'push').mockResolvedValue()
    await wrapper.find('.record-card__action').trigger('click')
    await flushPromises()
    expect(pushSpy).toHaveBeenCalledWith({
      name: 'consultation',
      query: { consultationId: '101' },
    })
    pushSpy.mockRestore()
  })

  it('会诊中心页签保留会诊邀请、待参加与历史会诊', async () => {
    const { wrapper } = await mountPreview()
    await flushPromises()

    await tab(wrapper, '会诊中心').trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.mdt-tab')).toHaveLength(3)
    expect(wrapper.text()).toContain('会诊邀请')
    expect(wrapper.text()).toContain('待参加会诊')
    expect(wrapper.text()).toContain('我的会诊')
    expect(wrapper.text()).toContain('胸闷症状复查多学科会诊')
  })

  it('旧的会诊中心地址进入会诊页签，旧的我的病例地址回到问诊记录', async () => {
    const { wrapper } = await mountPreview()
    await router.push('/mdt-center')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/my-treatment')
    expect(router.currentRoute.value.query.tab).toBe('mdt')
    await wrapper.vm.$nextTick()

    await router.push('/my-cases')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/my-treatment')
    expect(router.currentRoute.value.query.tab).toBeUndefined()
    expect(wrapper.find('.care-tab--active').text()).toContain('问诊记录')
  })
})
