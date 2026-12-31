import { describe, expect, it } from 'vitest'

import {
  agentDisplayName,
  consultationStatusLabel,
  formatDateTimeMinute,
  formatMessageTime,
  messageSenderLabel,
  patientConsultationErrorText,
  reportStatusLabel,
} from '@/utils/patientConsultationPresentation'

describe('患者问诊展示与错误映射', () => {
  it('问诊和报告状态使用后端实际枚举', () => {
    expect(consultationStatusLabel('ongoing')).toBe('进行中')
    expect(consultationStatusLabel('completed')).toBe('已完成')
    expect(consultationStatusLabel('cancelled')).toBe('已取消')
    expect(reportStatusLabel('pending_review')).toBe('待医生审核')
    expect(reportStatusLabel('returned')).toBe('已退回')
  })

  it('消息时间只展示后端时间的时分', () => {
    expect(formatMessageTime('2026-03-01T09:01:00')).toBe('09:01')
    expect(formatMessageTime('2026-03-01 09:01:00')).toBe('09:01')
  })

  it('问诊开始时间展示到分钟', () => {
    expect(formatDateTimeMinute('2026-03-01T09:01:59')).toBe('2026-03-01 09:01')
    expect(formatDateTimeMinute('2026-03-01 09:01:59')).toBe('2026-03-01 09:01')
    expect(formatDateTimeMinute(null)).toBe('—')
  })

  it('患者端只标记后端公开的消息发送者', () => {
    expect(messageSenderLabel('patient')).toBe('患者')
    expect(messageSenderLabel('main_agent')).toBe('AI 主智能体')
  })

  it('后端专科 Agent 名称映射为前端中文名称', () => {
    expect(agentDisplayName('guide_agent')).toBe('全科智能体')
    expect(agentDisplayName('cardiology_agent')).toBe('心血管智能体')
    expect(agentDisplayName('respiratory_agent')).toBe('呼吸智能体')
    expect(agentDisplayName('neurology_agent')).toBe('神经内科智能体')
    expect(agentDisplayName('pharmacy_agent')).toBe('用药安全智能体')
    expect(agentDisplayName('unknown_agent')).toBe('unknown_agent')
  })

  it.each([
    [401, '登录状态已失效，请重新登录'],
    [403, '当前账号没有患者问诊权限'],
    [404, '问诊不存在，或当前账号无权访问'],
    [422, '请求参数或消息内容不符合后端校验要求'],
  ])('HTTP %s 返回患者问诊统一错误', (status, expected) => {
    expect(patientConsultationErrorText({ apiStatus: status })).toBe(expected)
  })

  it('409 按发送、结束、取消上下文区分提示', () => {
    expect(patientConsultationErrorText({ apiStatus: 409 }, 'send')).toContain('刷新')
    expect(patientConsultationErrorText({ apiStatus: 409 }, 'complete')).toContain('信息尚不完整')
    expect(patientConsultationErrorText({ apiStatus: 409 }, 'cancel')).toContain('已完成问诊')
  })
})
