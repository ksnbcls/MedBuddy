/**
 * 医生端「会诊报告」演示数据（虚构，未接入后端）
 * 报告由会诊记录与最终综合意见生成，通过 mdtId 关联会诊任务。
 */

export const reportStatusOptions = ['待审核', '已通过', '已驳回']

export const reports = [
  {
    id: 'CR-20261207-01',
    mdtId: 'MDT-20261207-01',
    name: '胸闷待查多学科会诊报告',
    patientId: 'P20260001',
    department: '心血管内科',
    participants: ['王医生', '李主任', '赵主任', '陈医生'],
    submittedAt: '2026-12-07 11:20',
    priority: '高',
    status: '待审核',
    chiefComplaint: '反复胸闷、气短 2 周，活动后加重。',
    caseSummary:
      '患者男性 54 岁，反复胸闷、气短 2 周，活动后加重，休息可缓解；既往高血压 8 年，右肺上叶 6 mm 磨玻璃结节，青霉素过敏。',
    specialistOpinions: [
      {
        agent: '心血管智能体',
        opinion: '结合活动后胸闷与高血压病史，考虑冠心病可能，建议优先完善冠脉 CTA。',
      },
      {
        agent: '影像智能体',
        opinion: '右肺上叶结节小于 8 mm、边界清晰，影像学倾向良性，建议 6 个月复查。',
      },
      {
        agent: '用药安全智能体',
        opinion: '当前降压与调脂方案无明显相互作用，注意监测血压与肝功能。',
      },
    ],
    doctorDiscussion: [
      '王医生：需要同时评估心肺两方面风险，优先明确冠脉情况。',
      '李主任：肺结节可先随访，建议 6 个月复查胸部 CT。',
      '赵主任：同意补充冠脉 CTA，影像随访方案保持不变。',
    ],
    conclusion:
      '综合专科与医生意见，建议先完成冠脉 CTA 明确冠脉狭窄程度，同时维持肺结节 6 个月随访计划；暂不启动抗血小板治疗，待 CTA 结果后再评估。',
    risks: [
      'CTA 与结节随访的先后顺序尚未完全统一，需医生最终确认。',
      '患者青霉素过敏，后续如需抗感染治疗需调整用药。',
    ],
    followUp: [
      '2 周内复查血脂、血压，完成 CTA 后再次评估。',
      '6 个月复查胸部 CT，稳定后可延长至 12 个月。',
      '出现胸痛加重或气短明显时及时复诊。',
    ],
    reviewOpinion: '',
    reviewedAt: '',
  },
  {
    id: 'CR-20261207-02',
    mdtId: 'MDT-20261207-02',
    name: '慢性肾病水肿多学科会诊报告',
    patientId: 'P20260005',
    department: '肾内科',
    participants: ['王医生', '孙主任', '刘医生'],
    submittedAt: '2026-12-07 10:46',
    priority: '中',
    status: '待审核',
    chiefComplaint: '双下肢轻度水肿、乏力 3 天。',
    caseSummary:
      '患者女性 61 岁，慢性肾脏病 3 期、高血压病史，近期出现双下肢轻度水肿与乏力，肌酐较前升高，尿微量白蛋白 42 mg/L。',
    specialistOpinions: [
      {
        agent: '肾内科智能体',
        opinion: '肌酐升高伴尿微量白蛋白增多，考虑慢性肾脏病进展，建议避免肾毒性药物并复查肾功能。',
      },
      {
        agent: '用药安全智能体',
        opinion: '现有降压与降糖方案无明显相互作用，需根据肾功能调整经肾排泄药物剂量。',
      },
    ],
    doctorDiscussion: [
      '王医生：血压波动明显，需重新评估利尿剂与降压方案。',
      '孙主任：可以小剂量试用利尿剂，同时记录每日出入量。',
      '刘医生：试用期间监测血钾与肌酐，出现异常及时停药。',
    ],
    conclusion:
      '建议避免肾毒性药物，小剂量利尿剂短期试用并密切监测肌酐、血钾与出入量，暂不调整降糖方案。',
    risks: ['肌酐可能继续上升，需警惕急性肾损伤。', '利尿剂可能导致电解质紊乱。'],
    followUp: ['3 天后复查肌酐、血钾与尿量。', '肾内科门诊随访，必要时调整降压方案。'],
    reviewOpinion: '',
    reviewedAt: '',
  },
  {
    id: 'CR-20261206-01',
    mdtId: 'MDT-20261206-01',
    name: '慢性肾病合并贫血会诊报告',
    patientId: 'P20260010',
    department: '肾内科',
    participants: ['孙主任', '刘医生'],
    submittedAt: '2026-12-06 15:30',
    priority: '中',
    status: '已通过',
    chiefComplaint: '乏力、面色苍白 1 月余。',
    caseSummary:
      '患者女性 58 岁，慢性肾脏病 4 期，近期乏力加重，血红蛋白 92 g/L，铁蛋白偏低。',
    specialistOpinions: [
      { agent: '肾内科智能体', opinion: '考虑肾性贫血，建议完善铁代谢并评估促红素使用指征。' },
      { agent: '血液科智能体', opinion: '小细胞低色素性贫血，需先纠正铁缺乏。' },
    ],
    doctorDiscussion: [
      '孙主任：先补铁治疗，2 周后复查血常规与铁代谢。',
      '刘医生：注意监测血压与容量负荷。',
    ],
    conclusion: '肾性贫血合并铁缺乏，建议规范补铁治疗，2 周后复查血常规与铁代谢，必要时启动促红素。',
    risks: ['铁剂可能引起胃肠道不适。', '贫血加重可能影响心功能。'],
    followUp: ['2 周复查血常规、铁代谢。', '肾内科门诊随访。'],
    reviewOpinion: '会诊意见与临床相符，同意按计划补铁并随访。',
    reviewedAt: '2026-12-06 16:10',
  },
  {
    id: 'CR-20261205-02',
    mdtId: 'MDT-20261205-02',
    name: '肺结节随访多学科会诊报告',
    patientId: 'P20260002',
    department: '呼吸内科',
    participants: ['李主任', '赵主任'],
    submittedAt: '2026-12-05 14:05',
    priority: '低',
    status: '已通过',
    chiefComplaint: '体检发现肺结节 1 年。',
    caseSummary: '患者男性 49 岁，体检发现右肺下叶 5 mm 实性结节，随访 1 年大小稳定。',
    specialistOpinions: [
      { agent: '影像智能体', opinion: '结节边界清晰、无分叶，随访稳定，倾向良性。' },
      { agent: '呼吸智能体', opinion: '无吸烟史与肿瘤家族史，建议继续年度随访。' },
    ],
    doctorDiscussion: ['李主任：继续年度低剂量 CT 随访即可。', '赵主任：同意，无需特殊处理。'],
    conclusion: '右肺下叶 5 mm 稳定结节，倾向良性，建议年度低剂量胸部 CT 随访。',
    risks: ['长期随访依从性不足可能漏诊变化。'],
    followUp: ['12 个月后复查胸部 CT。', '出现咳嗽、咯血等症状时提前就诊。'],
    reviewOpinion: '同意会诊结论，按年度随访执行。',
    reviewedAt: '2026-12-05 15:20',
  },
  {
    id: 'CR-20261204-01',
    mdtId: 'MDT-20261204-01',
    name: '冠脉 CTA 会诊报告',
    patientId: 'P20260005',
    department: '心血管内科',
    participants: ['王医生', '陈医生'],
    submittedAt: '2026-12-04 09:40',
    priority: '高',
    status: '已驳回',
    chiefComplaint: '活动后胸闷 1 月，合并慢性肾脏病。',
    caseSummary: '患者女性 61 岁，活动后胸闷 1 月，慢性肾脏病 3 期，拟行冠脉 CTA 评估。',
    specialistOpinions: [
      { agent: '心血管智能体', opinion: '存在冠脉评估指征，建议行 CTA。' },
      { agent: '肾内科智能体', opinion: '使用碘对比剂前需评估 eGFR 与对比剂肾病风险。' },
    ],
    doctorDiscussion: ['王医生：CTA 有指征，但需先评估肾功能。', '陈医生：建议补充 eGFR 与既往对比剂反应史。'],
    conclusion: '建议补充 eGFR 与对比剂过敏史后再评估冠脉 CTA 检查时机。',
    risks: ['对比剂相关急性肾损伤风险。'],
    followUp: ['补充肾功能检查后重新提交会诊。'],
    reviewOpinion: '会诊报告缺少 eGFR 记录，建议补充后重新提交审核。',
    reviewedAt: '2026-12-04 10:35',
  },
]

export function getReportById(reportId) {
  return reports.find((report) => report.id === reportId) ?? null
}
