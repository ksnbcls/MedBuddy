/**
 * MedBuddy 医生端 MDT AI 协作模拟数据
 *
 * 注意：
 * - 本文件只用于前端状态流转和界面演示；
 * - 所有讨论、冲突、修正和最终意见均为模拟数据，不代表真实模型推理；
 * - 真实接入 AI 服务后，应由后端返回结构化分析结果，而不是使用本文件。
 */

import { getAiPanel } from './mdtAi'
import { getFinalOpinionTemplate } from './mdtFinalOpinions'
import { getSummaryTemplate } from './mdtWorkflow'

export const COLLAB_STATUS_LABELS = {
  idle: '会诊进行中',
  pending: '会诊已结束，等待 AI 分析',
  analyzing: 'AI 正在分析',
  awaiting_review: 'AI 分析完成，等待医生审核',
  revising: '医生要求重新讨论',
  confirmed: '医生已确认',
  archived: '报告已归档',
}

export const AI_COLLAB_STEPS = [
  { key: 1, label: '病例整理' },
  { key: 2, label: '专科独立分析' },
  { key: 3, label: '多方讨论' },
  { key: 4, label: '综合总结' },
  { key: 5, label: '医生审核' },
  { key: 6, label: '报告归档' },
]

function fallbackSpecialists(task) {
  return [
    {
      id: 'A-GENERAL',
      name: '全科智能体',
      specialty: '全科医学',
      status: '分析完成',
      opinion: `围绕“${task.topic ?? '本次会诊'}”整理患者主诉和会诊交流记录，建议先明确主要症状、检查结果与随访计划。`,
      evidence: [task.chiefComplaint || '会诊主诉待补充'],
      questions: ['是否需要补充近期检查结果？', '是否需要明确复诊时间？'],
    },
    {
      id: 'A-SAFETY',
      name: '用药安全智能体',
      specialty: '临床药学',
      status: '分析完成',
      opinion: '建议核对当前用药与拟用药物之间的相互作用，并关注肝肾功能和过敏史。',
      evidence: ['需核对患者当前用药清单', '需关注药物剂量与肾功能'],
      questions: ['是否需要调整现有药物剂量？'],
    },
  ]
}

function fallbackSummary(task) {
  return {
    overview: `本次会诊围绕${task.topic ?? '患者病情'}展开，模拟主智能体已完成病例资料整理，并汇总专科讨论要点。`,
    consensus: [
      '结合现有会诊资料，需进一步明确主要症状与检查结果的关联。',
      '建议由主治医生确认后续检查和随访安排。',
    ],
    disagreements: ['各专科对检查优先级的判断存在分歧，需要医生结合患者实际情况裁决。'],
    openQuestions: ['是否需要补充近期检查结果？', '随访和复诊时间如何安排？'],
    nextSteps: ['由主治医生确认最终检查与随访方案。'],
  }
}

function fallbackFinal(task, specialists, summary) {
  const specialistOpinions = specialists.map(
    (agent) => `${agent.name}：${agent.opinion}`,
  )
  return {
    caseSummary:
      task.chiefComplaint ||
      task.reason ||
      `患者因“${task.topic ?? '病情待明确'}”参加本次 MDT 会诊。`,
    specialistOpinions,
    doctorDiscussion: [
      '主治医生：请结合各专科意见，关注主要风险与需要进一步明确的问题。',
      '主治医生：请形成可执行的检查、治疗和随访建议，并在确认前进行人工审核。',
    ],
    analysis:
      summary.consensus?.length > 0
        ? summary.consensus.join('；')
        : '综合现有会诊资料，建议由主治医生结合患者实际情况确认检查与随访方案。',
    risks: [
      '当前内容为模拟协作结果，不能替代医生面诊和真实检查。',
      '如信息不完整，可能影响诊断与治疗建议的准确性。',
    ],
    followUp: summary.nextSteps?.length ? summary.nextSteps : ['按主治医生确认的方案进行随访。'],
  }
}

/**
 * 生成一次 AI 协作模拟结果。
 *
 * @param {string} taskId 会诊 taskId
 * @param {object} task 当前会诊任务
 * @returns {object} 协作过程、讨论、冲突、共识和 AI 原始意见
 */
export function buildMdtCollaboration(taskId, task = {}) {
  const round = Math.max(1, Number(task.aiRound) || 1)
  const panel = getAiPanel(taskId)
  const specialists =
    panel?.specialists?.length > 0
      ? panel.specialists.map((agent) => ({
          id: agent.id,
          name: agent.name,
          specialty: agent.specialty,
          status: '分析完成',
          opinion: agent.opinion,
          evidence: [...(agent.evidence ?? [])],
          questions: [...(agent.questions ?? [])],
        }))
      : fallbackSpecialists(task)
  const coordinator = {
    name: panel?.coordinator?.name ?? '会诊协调智能体',
    role: panel?.coordinator?.role ?? '病例整理 · 专科调度 · 讨论协调 · 结果汇总',
  }
  const summary = getSummaryTemplate(taskId, round - 1) ?? fallbackSummary(task)
  const finalReport =
    getFinalOpinionTemplate(taskId, round - 1) ?? fallbackFinal(task, specialists, summary)
  const firstAgent = specialists[0]
  const secondAgent = specialists[1] ?? specialists[0]
  const conflict =
    summary.disagreements?.[0] ??
    '各专科对检查优先级和随访节奏的判断存在差异，需要进一步讨论。'

  const turns = [
    {
      id: `CASE-${taskId}-${round}`,
      stage: 1,
      kind: 'case',
      from: { id: 'COORD', name: coordinator.name },
      to: null,
      content: summary.overview,
      createdAt: `${round} 轮 · 病例整理`,
    },
    ...specialists.map((agent, index) => ({
      id: `SPEC-${taskId}-${round}-${agent.id}`,
      stage: 2,
      kind: 'analysis',
      from: { id: agent.id, name: agent.name },
      to: null,
      content: agent.opinion,
      evidence: [...agent.evidence],
      questions: [...agent.questions],
      createdAt: `${round} 轮 · 专科独立分析${index + 1}`,
    })),
    {
      id: `DISCUSS-${taskId}-${round}-1`,
      stage: 3,
      kind: 'challenge',
      from: { id: firstAgent.id, name: firstAgent.name },
      to: { id: secondAgent.id, name: secondAgent.name },
      content: `对“${secondAgent.name}”的方案提出保留意见：${conflict}`,
      createdAt: `${round} 轮 · 多方讨论 1`,
    },
    {
      id: `DISCUSS-${taskId}-${round}-2`,
      stage: 3,
      kind: 'revision',
      from: { id: secondAgent.id, name: secondAgent.name },
      to: { id: firstAgent.id, name: firstAgent.name },
      content: `接受部分质疑，修正意见：在风险可控的前提下先完善 ${firstAgent.name} 关注的检查，再根据结果决定后续方案。`,
      createdAt: `${round} 轮 · 多方讨论 2`,
    },
    {
      id: `DISCUSS-${taskId}-${round}-3`,
      stage: 3,
      kind: 'support',
      from: { id: 'COORD', name: coordinator.name },
      to: { id: secondAgent.id, name: secondAgent.name },
      content: `已记录双方分歧和修正意见，建议将该问题纳入最终综合意见并由主治医生确认。`,
      createdAt: `${round} 轮 · 多方讨论 3`,
    },
    {
      id: `CONSENSUS-${taskId}-${round}`,
      stage: 4,
      kind: 'consensus',
      from: { id: 'COORD', name: coordinator.name },
      to: null,
      content: summary.consensus?.length
        ? summary.consensus.join('；')
        : '已形成阶段性共识，等待主治医生确认。',
      createdAt: `${round} 轮 · 综合总结`,
    },
  ]

  return {
    taskId,
    round,
    simulated: true,
    notice: '模拟 AI 协作过程，非真实模型推理记录。',
    coordinator: {
      ...coordinator,
      status: '协作中',
      currentTask: '整理病例、调度专科智能体并归纳讨论共识',
      summary: [
        task.chiefComplaint || '患者主诉待补充',
        `会诊主题：${task.topic ?? 'MDT 会诊'}`,
        '按病例整理、专科分析、多方讨论、综合总结顺序生成模拟协作结果。',
      ],
      dispatched: ['完成病例结构化整理', '调度专科智能体', '记录讨论分歧与修正'],
      coordination: '等待主治医生审核最终意见。',
    },
    agents: [
      {
        id: 'COORD',
        name: coordinator.name,
        specialty: '会诊协调',
        role: '主智能体',
        status: '协作中',
      },
      ...specialists.map((agent) => ({
        id: agent.id,
        name: agent.name,
        specialty: agent.specialty,
        role: '专科智能体',
        status: '分析完成',
      })),
    ],
    specialists,
    turns,
    conflicts: [
      {
        topic: '检查优先级与讨论分歧',
        agents: [firstAgent.name, secondAgent.name],
        detail: conflict,
        resolution: '通过多方讨论形成修正意见，最终提交主治医生确认。',
      },
    ],
    consensus: [...(summary.consensus ?? [])],
    openQuestions: [...(summary.openQuestions ?? [])],
    finalReport: {
      ...finalReport,
      specialistOpinions: [...(finalReport.specialistOpinions ?? [])],
      doctorDiscussion: [...(finalReport.doctorDiscussion ?? [])],
      risks: [...(finalReport.risks ?? [])],
      followUp: [...(finalReport.followUp ?? [])],
    },
  }
}
