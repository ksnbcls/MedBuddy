/**
 * 患者端「我的报告」演示数据（虚构）
 * 包含 AI 问诊报告与多学科会诊报告，统一关联患者 P20260001。
 */

export const reportTypeOptions = ['问诊报告', '会诊报告']
export const reportStatusOptions = ['待查看', '已查看']

export const patientReports = [
  {
    id: 'PR-20261208-01',
    patientId: 'P20260001',
    name: 'AI 问诊报告 · 胸闷气短',
    type: '问诊报告',
    source: 'AI 多智能体问诊',
    date: '2026-12-08',
    status: '待查看',
    summary:
      '主诉反复胸闷、气短 2 周，活动后加重。会诊协调智能体调度心血管、呼吸与用药安全智能体分析，结合高血压病史与肺结节随访记录给出初步建议。',
    aiAdvice: [
      '建议尽快至心血管内科完善心电图与心脏超声，必要时评估冠脉 CTA。',
      '结合右肺上叶结节病史，建议按期复查胸部 CT。',
      '请携带近期血压记录，便于医生评估用药方案。',
    ],
    doctorOpinion: '',
    followUp: ['出现持续胸痛、明显呼吸困难时立即就医。'],
  },
  {
    id: 'PR-20261130-02',
    patientId: 'P20260001',
    name: 'AI 问诊报告 · 头晕乏力',
    type: '问诊报告',
    source: 'AI 多智能体问诊',
    date: '2026-11-30',
    status: '已查看',
    summary:
      '主诉间断头晕、乏力，结合高血压病史与睡眠情况，神经内科与心血管智能体建议监测血压、完善血常规。',
    aiAdvice: ['连续 3 天记录早晚血压。', '保证充足睡眠，必要时完善血常规检查。'],
    doctorOpinion: '建议继续家庭血压监测，如头晕加重或出现肢体无力及时就诊。',
    followUp: ['一周后复诊评估血压与症状变化。'],
  },
  {
    id: 'PR-20260918-03',
    patientId: 'P20260001',
    name: 'AI 问诊报告 · 咳嗽发热',
    type: '问诊报告',
    source: 'AI 多智能体问诊',
    date: '2026-09-18',
    status: '已查看',
    summary:
      '主诉咳嗽、低热三天，呼吸与用药安全智能体考虑上呼吸道感染，建议对症处理并观察体温。',
    aiAdvice: ['多饮水、注意休息。', '体温超过 38.5℃ 可使用对乙酰氨基酚。'],
    doctorOpinion: '症状符合上呼吸道感染，若持续高热或咳黄痰请及时复诊。',
    followUp: ['观察 3 天，症状无缓解及时就医。'],
  },
  {
    id: 'PR-20261207-04',
    patientId: 'P20260001',
    name: '胸闷待查多学科会诊报告',
    type: '会诊报告',
    source: '心血管内科 · 多学科会诊',
    date: '2026-12-07',
    status: '待查看',
    doctor: '王医生',
    reviewedAt: '2026-12-07 16:30',
    participants: ['王医生', '李主任', '赵主任'],
    summary:
      '针对反复胸闷、气短 2 周，多学科会诊综合心血管、影像与用药安全意见：建议优先完成冠脉 CTA，同时维持肺结节 6 个月随访。',
    aiAdvice: [
      '优先明确冠脉情况，完成 CTA 后再次评估。',
      '肺结节按计划 6 个月复查，暂不启动抗血小板治疗。',
    ],
    doctorOpinion:
      '同意会诊结论，建议先完成冠脉 CTA，携带近期血压记录至心血管内科门诊复诊。',
    followUp: [
      '2 周内复查血脂、血压，完成 CTA 后复诊。',
      '6 个月复查胸部 CT。',
      '出现胸痛加重或气短明显时及时就医。',
    ],
  },
  {
    id: 'PR-20260712-05',
    patientId: 'P20260001',
    name: '高血压管理多学科会诊报告',
    type: '会诊报告',
    source: '心血管内科 · 多学科会诊',
    date: '2026-07-12',
    status: '已查看',
    doctor: '王医生',
    reviewedAt: '2026-07-13 09:40',
    participants: ['王医生', '陈医生', '刘医生'],
    summary:
      '针对血压控制欠佳，会诊综合心血管与用药安全意见：调整降压方案，加强家庭血压监测并记录昼夜血压。',
    aiAdvice: ['每日早晚规范测量血压。', '减少钠盐摄入，控制体重，规律运动。'],
    doctorOpinion: '按调整后的方案规律服药，2 周后复诊评估降压效果。',
    followUp: ['2 周后心血管内科复诊。', '出现头晕、视物模糊时及时就医。'],
  },
]

export function getPatientReportById(reportId) {
  return patientReports.find((item) => item.id === reportId) ?? null
}
