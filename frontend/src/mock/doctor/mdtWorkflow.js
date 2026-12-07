/**
 * 医生端 AI 辅助会诊 · 会诊阶段与阶段性总结演示数据（虚构）
 * 仅用于界面演示，不含真实模型调用。
 */

export const STAGES = [
  { key: 1, label: '病例整理与任务分配' },
  { key: 2, label: '专科独立分析' },
  { key: 3, label: '多方讨论与互动' },
  { key: 4, label: '阶段性总结' },
  { key: 5, label: '综合意见与医生确认' },
]

export const workflowSeed = {
  'MDT-20261207-01': {
    summaries: [],
    dispatches: [],
  },
  'MDT-20261207-02': {
    summaries: [
      {
        id: 'S-20261207-02-1',
        version: 1,
        createdAt: '2026-12-07 10:38',
        status: '已确认',
        confirmedAt: '2026-12-07 10:44',
        content: {
          overview:
            '围绕慢性肾脏病合并高血压患者的用药调整展开，肾内科与用药安全智能体参与分析，医生已完成讨论。',
          consensus: [
            '避免使用肾毒性药物，监测肌酐、尿蛋白与血钾。',
            '小剂量利尿剂可在监测下试用 3 天。',
          ],
          disagreements: ['利尿剂试用时机存在分歧，最终采用小剂量、短期观察方案。'],
          openQuestions: ['3 天后复查肌酐与血钾，若恶化如何处理？'],
          nextSteps: ['门诊复查肾功能与电解质，必要时调整降压方案。'],
        },
      },
    ],
    dispatches: [
      {
        id: 'DSP-20261207-02-1',
        specialists: ['肾内科智能体', '用药安全智能体'],
        reason: '阶段总结中待解决问题：小剂量利尿剂试用安全性',
        status: '已完成',
        createdAt: '2026-12-07 10:30',
      },
    ],
  },
}

/** 每个任务的阶段总结模板；重新生成时依次取下一版内容 */
export const summaryTemplates = {
  'MDT-20261207-01': [
    {
      overview:
        '本次会诊围绕 54 岁男性反复胸闷、气短 2 周展开，心内科、呼吸内科与影像科医生已完成初步讨论，心血管与影像智能体给出独立分析。',
      consensus: [
        '胸部 CT 提示右肺上叶 6 mm 磨玻璃结节，倾向良性，建议随访。',
        '活动后胸闷需排除冠脉狭窄，建议完善冠脉 CTA。',
        '目前降压方案可维持，暂不启动抗血小板治疗。',
      ],
      disagreements: ['心血管智能体倾向尽早 CTA，影像智能体建议先随访结节，检查优先级存在分歧。'],
      openQuestions: [
        'CTA 与 6 个月随访的先后顺序如何安排？',
        '若 CTA 提示中度狭窄，是否需要提前造影？',
      ],
      nextSteps: ['先完成冠脉 CTA，再安排 6 个月胸部 CT 随访。', '两周内复查血脂与血压，评估降压方案。'],
    },
    {
      overview:
        '在初版总结基础上补充了心血管智能体的补充意见，讨论仍聚焦冠脉评估与肺结节随访两项任务。',
      consensus: [
        '医生同意将冠脉 CTA 作为下一阶段优先检查。',
        '肺结节维持 6 个月复查计划，若稳定可延长至 12 个月。',
        '暂不启动抗血小板治疗，继续观察症状变化。',
      ],
      disagreements: ['关于 CTA 后是否立即造影仍存在分歧，需结合检查结果判断。'],
      openQuestions: ['CTA 结果提示中度狭窄时，造影指征如何把握？'],
      nextSteps: ['完成 CTA 后再次讨论造影指征。', '维持 6 个月肺结节随访计划并记录依据。'],
    },
  ],
}

export function getWorkflowSeed(taskId) {
  return workflowSeed[taskId] ?? { summaries: [], dispatches: [] }
}

export function getSummaryTemplate(taskId, index) {
  const templates = summaryTemplates[taskId]
  if (!templates?.length) return null
  return templates[index % templates.length]
}
