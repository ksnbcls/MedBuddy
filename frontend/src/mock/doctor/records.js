/**
 * 医生端会诊记录演示数据（虚构，未接入后端）
 * 通过 patientId 关联 mock/doctor/patients.js
 */

export const recordStatusOptions = ['进行中', '已完成']

export const records = [
  {
    id: 'MDT-20261205-01',
    patientId: 'P20260001',
    topic: '反复胸痛伴气短：冠心病风险评估',
    agents: ['分诊智能体', '心血管智能体', '用药安全智能体'],
    startedAt: '2026-12-05 14:00',
    status: '已完成',
    chiefComplaint: '反复胸闷、气短 2 周，活动后加重，休息后可缓解。',
    timeline: [
      { time: '14:00', title: '病例摘要生成', detail: '分诊智能体整理主诉、既往史与近期检查结果。' },
      { time: '14:02', title: '资料解读', detail: '心血管智能体解读胸部 CT 与血脂、血压记录。' },
      { time: '14:05', title: '多智能体意见汇总', detail: '汇总三条分析意见并标注置信度与依据。' },
      { time: '14:08', title: '冲突识别与消解', detail: '识别到检查时机分歧，采用先完善 CTA 的折中方案。' },
      { time: '14:10', title: '生成综合建议', detail: '输出随访周期、复查项目与用药注意事项。' },
    ],
    opinions: [
      {
        agent: '心血管智能体',
        opinion: '建议尽早完善冠状动脉 CTA，明确前降支是否存在显著狭窄。',
        confidence: '较高',
      },
      {
        agent: '影像智能体',
        opinion: '现有胸部 CT 未见明显冠脉钙化，可先完成 CTA 再决定是否造影。',
        confidence: '中等',
      },
      {
        agent: '用药安全智能体',
        opinion: '当前降压方案可维持，暂不叠加抗血小板药物，避免出血风险。',
        confidence: '较高',
      },
    ],
    conflict: {
      hasConflict: true,
      summary: '心血管智能体倾向尽快冠脉造影，影像与用药智能体建议先完善无创检查。',
      resolution: '折中处理：先完成冠脉 CTA，2 周内复查血脂与血压，再决定是否造影。',
    },
    recommendation:
      '完善冠脉 CTA，2 周内复查血脂与血压；维持现有降压方案，暂不加用抗血小板药物。',
    doctorConfirm: {
      status: '已确认',
      opinion: '同意会诊建议，已向患者说明检查安排与随访计划。',
      confirmedAt: '2026-12-05 15:20',
    },
  },
  {
    id: 'MDT-20261206-02',
    patientId: 'P20260005',
    topic: '慢性肾脏病合并高血压的用药调整',
    agents: ['肾内科智能体', '心血管智能体', '用药安全智能体'],
    startedAt: '2026-12-06 10:30',
    status: '进行中',
    chiefComplaint: '双下肢轻度水肿、乏力 3 天，血压控制不稳。',
    timeline: [
      { time: '10:30', title: '病例摘要生成', detail: '肾内科智能体汇总肾功能、尿蛋白与用药记录。' },
      { time: '10:33', title: '多智能体意见汇总', detail: '汇总肾功能保护与降压方案两条分析意见。' },
      { time: '10:36', title: '等待医生确认', detail: '综合建议已生成，等待医生确认后归档。' },
    ],
    opinions: [
      {
        agent: '肾内科智能体',
        opinion: '肌酐较上次升高，建议避免肾毒性药物并 2 周后复查。',
        confidence: '较高',
      },
      {
        agent: '心血管智能体',
        opinion: '血压波动明显，可考虑调整降压药服用时间。',
        confidence: '中等',
      },
      {
        agent: '用药安全智能体',
        opinion: '当前方案未发现明确相互作用，注意监测血钾。',
        confidence: '较高',
      },
    ],
    conflict: {
      hasConflict: false,
      summary: '各智能体意见方向一致，未发现明显冲突。',
      resolution: '无需额外处理。',
    },
    recommendation: '避免肾毒性药物，监测肌酐、尿蛋白与血钾，2 周后复诊评估。',
    doctorConfirm: {
      status: '待确认',
      opinion: '',
      confirmedAt: '',
    },
  },
  {
    id: 'MDT-20261204-01',
    patientId: 'P20260010',
    topic: '乳腺结节随访策略与甲功管理',
    agents: ['影像智能体', '内分泌智能体', '乳腺外科智能体'],
    startedAt: '2026-12-04 10:00',
    status: '进行中',
    chiefComplaint: '乳房胀痛伴易疲劳 1 月，甲状腺功能减退规律服药。',
    timeline: [
      { time: '10:00', title: '病例摘要生成', detail: '影像智能体汇总乳腺超声与既往结节记录。' },
      { time: '10:04', title: '意见汇总', detail: '内分泌与乳腺外科智能体分别给出随访与复查建议。' },
      { time: '10:07', title: '冲突处理中', detail: '复查间隔存在分歧，等待医生裁决。' },
    ],
    opinions: [
      {
        agent: '影像智能体',
        opinion: '结节 BI-RADS 3 类，形态稳定，建议 6 个月复查超声。',
        confidence: '较高',
      },
      {
        agent: '乳腺外科智能体',
        opinion: '患者有胀痛症状，可缩短至 3 个月复查并加做钼靶。',
        confidence: '中等',
      },
      {
        agent: '内分泌智能体',
        opinion: '甲功控制尚可，左甲状腺素剂量暂不调整。',
        confidence: '较高',
      },
    ],
    conflict: {
      hasConflict: true,
      summary: '影像智能体建议 6 个月复查，乳腺外科智能体建议 3 个月复查并加做钼靶。',
      resolution: '处理中：等待医生结合患者意愿确定复查间隔。',
    },
    recommendation: '复查间隔暂定 3 个月，复查项目为乳腺超声，是否加做钼靶待医生确认。',
    doctorConfirm: {
      status: '待确认',
      opinion: '',
      confirmedAt: '',
    },
  },
  {
    id: 'MDT-20261128-02',
    patientId: 'P20260002',
    topic: '甲状腺结节性质评估',
    agents: ['影像智能体', '内分泌智能体'],
    startedAt: '2026-11-28 15:30',
    status: '已完成',
    chiefComplaint: '偶有咽部异物感，甲状腺结节病史 3 年。',
    timeline: [
      { time: '15:30', title: '病例摘要生成', detail: '影像智能体整理历次超声结果与结节变化。' },
      { time: '15:33', title: '意见汇总', detail: '两位智能体一致认为结节倾向良性。' },
      { time: '15:36', title: '生成综合建议', detail: '建议 6–12 个月复查超声，无需穿刺。' },
      { time: '15:40', title: '医生确认', detail: '医生确认随访方案并归档。' },
    ],
    opinions: [
      {
        agent: '影像智能体',
        opinion: '结节 8 mm，形态规则、边界清晰，TI-RADS 3 类，倾向良性。',
        confidence: '较高',
      },
      {
        agent: '内分泌智能体',
        opinion: '甲功未见异常，建议 6–12 个月复查超声即可。',
        confidence: '较高',
      },
    ],
    conflict: {
      hasConflict: false,
      summary: '两位智能体意见一致，未发现冲突。',
      resolution: '无需处理。',
    },
    recommendation: '6–12 个月后复查甲状腺超声，暂无需穿刺活检。',
    doctorConfirm: {
      status: '已确认',
      opinion: '同意随访建议，已告知患者复查时间。',
      confirmedAt: '2026-11-28 16:10',
    },
  },
]

export function getRecordById(recordId) {
  return records.find((record) => record.id === recordId) ?? null
}
