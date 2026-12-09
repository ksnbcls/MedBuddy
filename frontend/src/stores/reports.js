import { ref, watch } from 'vue'
import { defineStore } from 'pinia'

export const GENERATED_REPORTS_KEY = 'medbuddy:consultation-reports'

function resolveStorage() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) return window.localStorage
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) return globalThis.localStorage
    return null
  } catch {
    return null
  }
}

function readReports() {
  try {
    const raw = resolveStorage()?.getItem(GENERATED_REPORTS_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function today() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

function nowText() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${today()} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

export const useReportsStore = defineStore('reports', () => {
  const generatedReports = ref(readReports())

  watch(
    generatedReports,
    (value) => {
      try {
        resolveStorage()?.setItem(GENERATED_REPORTS_KEY, JSON.stringify(value))
      } catch {
        // localStorage 不可用时仅保留内存状态
      }
    },
    { deep: true },
  )

  function getReportsForPatient(patientId) {
    return generatedReports.value.filter((item) => item.patientId === patientId)
  }

  function addConsultationReport({ patientId, topic, summary, advice = [] }) {
    const cleanTopic = String(topic ?? '').trim() || '健康咨询'
    const shortTopic =
      cleanTopic.length > 14 ? `${cleanTopic.slice(0, 14)}…` : cleanTopic

    const report = {
      id: `PR-${Date.now()}`,
      patientId,
      name: `AI 问诊报告 · ${shortTopic}`,
      type: '问诊报告',
      source: 'AI 多智能体问诊',
      date: today(),
      status: '待查看',
      summary:
        summary ||
        '本次问诊已完成，AI 多智能体已根据您描述的症状给出初步分析与就医方向建议。',
      aiAdvice:
        advice.length > 0
          ? advice
          : ['建议结合症状变化观察，必要时前往相应专科门诊就诊。'],
      doctorOpinion: '',
      followUp: [
        '如症状持续或加重，请及时前往医院就诊。',
        '本报告由 AI 辅助生成，需由医生面诊确认。',
      ],
      generated: true,
      createdAt: nowText(),
    }

    generatedReports.value.unshift(report)
    return report
  }

  return {
    generatedReports,
    getReportsForPatient,
    addConsultationReport,
  }
})
