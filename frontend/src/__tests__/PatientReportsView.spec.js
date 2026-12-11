import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import PatientReportsView from '../views/patient/PatientReportsView.vue'
import router from '../router'
import { useAuthStore } from '../stores/auth'
import { useReportsStore } from '../stores/reports'

if (typeof window !== 'undefined') {
  window.scrollTo = () => {}
}

async function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useAuthStore(pinia).login({ account: '13800002048', password: '123456' })
  await router.push('/reports')
  await flushPromises()

  const wrapper = mount(PatientReportsView, {
    global: {
      plugins: [pinia, router, ElementPlus],
      components: { ...ElementPlusIconsVue },
    },
  })
  await flushPromises()
  return { wrapper, pinia }
}

function rowByTitle(wrapper, title) {
  return wrapper.findAll('.el-table__row').find((row) => row.text().includes(title))
}

describe('患者端我的报告（统一报告 Store）', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('展示患者自己的 AI 与 MDT 报告及发布状态', async () => {
    const { wrapper } = await mountView()

    const cards = wrapper.findAll('.stat-card')
    expect(cards).toHaveLength(3)
    expect(cards[0].text()).toContain('报告总数')
    expect(cards[1].text()).toContain('已发布')
    expect(cards[2].text()).toContain('处理中')

    const rows = wrapper.findAll('.el-table__row')
    expect(rows.length).toBeGreaterThanOrEqual(5)
    expect(wrapper.text()).toContain('AI 问诊报告')
    expect(wrapper.text()).toContain('MDT 会诊报告')
    expect(wrapper.text()).toContain('已发布')
    expect(wrapper.text()).toContain('签发后可查看')
  })

  it('只有已发布报告展示查看入口', async () => {
    const { wrapper } = await mountView()

    const pendingRow = rowByTitle(wrapper, 'AI 问诊报告 · 胸闷气短')
    expect(pendingRow.text()).toContain('报告审核中')
    expect(
      pendingRow.findAll('button').some((item) => item.text() === '查看报告'),
    ).toBe(false)

    const publishedRow = rowByTitle(wrapper, 'AI 问诊报告 · 头晕乏力')
    expect(publishedRow.text()).toContain('已发布')
    expect(
      publishedRow.findAll('button').some((item) => item.text() === '查看报告'),
    ).toBe(true)
  })

  it('支持类型与状态筛选', async () => {
    const { wrapper } = await mountView()

    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    selects[0].vm.$emit('update:modelValue', 'mdt_consultation')
    await flushPromises()
    wrapper.findAll('.el-table__row').forEach((row) => {
      expect(row.text()).toContain('MDT 会诊报告')
    })

    selects[0].vm.$emit('update:modelValue', '')
    selects[1].vm.$emit('update:modelValue', 'published')
    await flushPromises()
    wrapper.findAll('.el-table__row').forEach((row) => {
      expect(row.text()).toContain('已发布')
    })
  })

  it('打开已发布报告展示完整内容，未发布报告不加载正文', async () => {
    const { wrapper } = await mountView()

    await rowByTitle(wrapper, 'AI 问诊报告 · 头晕乏力')
      .findAll('button')
      .find((item) => item.text() === '查看报告')
      .trigger('click')
    await flushPromises()

    const drawer = wrapper.find('.el-drawer')
    expect(drawer.text()).toContain('报告摘要')
    expect(drawer.text()).toContain('签发医生')
    expect(drawer.text()).toContain('医生建议')
    expect(drawer.text()).not.toContain('退回修改原因')
    expect(drawer.text()).not.toContain('审核历史')

    expect(
      rowByTitle(wrapper, 'AI 问诊报告 · 胸闷气短')
        .findAll('button')
        .some((item) => item.text() === '查看报告'),
    ).toBe(false)
  })

  it('通过 query reportId 打开已发布报告，未发布 reportId 安全失败', async () => {
    const { wrapper } = await mountView()

    await router.push('/reports?reportId=RPT-MDT-PR-20260712-05')
    await flushPromises()
    expect(wrapper.find('.el-drawer').text()).toContain('高血压管理多学科会诊报告')

    await router.push('/reports?reportId=RPT-MDT-MDT-20261207-01')
    await flushPromises()
    expect(wrapper.find('.el-drawer').isVisible()).toBe(false)
  })

  it('患者不能通过其他患者 reportId 获取内容', async () => {
    const { wrapper, pinia } = await mountView()
    const store = useReportsStore(pinia)
    const otherPatientReport = store
      .getAllReports()
      .find((item) => item.patientId === 'P20260002')

    expect(otherPatientReport).toBeTruthy()
    expect(
      store.getPublishedReportById(otherPatientReport.reportId, 'P20260001'),
    ).toBeNull()

    await router.push(`/reports?reportId=${otherPatientReport.reportId}`)
    await flushPromises()
    expect(wrapper.find('.el-drawer').isVisible()).toBe(false)
  })

  it('无匹配结果时展示空状态', async () => {
    const { wrapper } = await mountView()
    await wrapper.find('.toolbar__search input').setValue('不存在的报告')
    await flushPromises()

    expect(wrapper.findAll('.el-table__row')).toHaveLength(0)
    expect(wrapper.text()).toContain('暂无报告')
  })
})
