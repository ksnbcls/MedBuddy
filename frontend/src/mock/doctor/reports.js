/**
 * 医生端报告审核演示数据（虚构，未接入后端）
 * 通过 patientId 关联 mock/doctor/patients.js
 */

export const reportStatusOptions = ['待审核', '已通过', '已驳回']

export const reports = [
  {
    id: 'R20261205-01',
    name: '胸部 CT 影像报告',
    patientId: 'P20260001',
    type: '影像检查',
    submittedAt: '2026-12-05 10:40',
    priority: '高',
    status: '待审核',
    chiefComplaint: '反复胸闷、气短 2 周，活动后加重。',
    presentIllness:
      '患者 2 周前无明显诱因出现胸闷，活动后气短，休息后可缓解，无发热、咳血。既往高血压病史 8 年，规律服药。',
    findings:
      '双肺纹理清晰，右肺上叶见 6 mm 磨玻璃结节，边界清晰，密度均匀；纵隔未见肿大淋巴结；双侧胸腔未见积液。',
    aiOpinions: [
      {
        agent: '影像智能体',
        opinion: '右肺上叶磨玻璃结节，边界清晰，考虑良性可能性大，建议 6 个月后复查 CT。',
        confidence: '较高',
      },
      {
        agent: '呼吸智能体',
        opinion: '结合胸闷症状与影像表现，暂不支持急性感染，建议结合肺功能评估。',
        confidence: '中等',
      },
      {
        agent: '肿瘤风险智能体',
        opinion: '结节直径小于 8 mm，恶性风险低，不建议立即活检。',
        confidence: '较高',
      },
    ],
    diagnosis: '右肺上叶磨玻璃结节（低风险），建议定期 CT 随访观察。',
    evidence: [
      '《肺结节诊治中国专家共识（2024 版）》：≤8 mm 磨玻璃结节首选定期 CT 随访。',
      'Fleischner 学会指南：单发磨玻璃结节 ≥6 mm 建议 6–12 个月复查。',
    ],
    reviewOpinion: '',
    reviewedAt: '',
  },
  {
    id: 'R20261205-02',
    name: '血常规 + 生化检验报告',
    patientId: 'P20260003',
    type: '检验报告',
    submittedAt: '2026-12-05 09:15',
    priority: '中',
    status: '待审核',
    chiefComplaint: '双足麻木、夜尿增多 1 月余。',
    presentIllness:
      '2 型糖尿病病史 9 年，近期血糖控制欠佳，出现双足麻木及夜尿增多，无水肿、视物模糊。',
    findings:
      '空腹血糖 9.8 mmol/L，糖化血红蛋白 8.4%；肌酐 96 μmol/L；尿微量白蛋白 42 mg/L；其余指标大致正常。',
    aiOpinions: [
      {
        agent: '内分泌智能体',
        opinion: '血糖及糖化血红蛋白均高于目标值，提示近期血糖控制不佳。',
        confidence: '较高',
      },
      {
        agent: '肾内科智能体',
        opinion: '尿微量白蛋白轻度升高，需警惕早期糖尿病肾病。',
        confidence: '中等',
      },
      {
        agent: '用药安全智能体',
        opinion: '当前二甲双胍剂量可耐受，暂无需调整，注意肾功能随访。',
        confidence: '较高',
      },
    ],
    diagnosis: '2 型糖尿病血糖控制欠佳，早期糖尿病肾病待排。',
    evidence: [
      '《中国 2 型糖尿病防治指南（2024 版）》：糖化血红蛋白目标值一般 <7.0%。',
      '尿微量白蛋白 30–300 mg/L 提示早期肾损伤可能。',
    ],
    reviewOpinion: '',
    reviewedAt: '',
  },
  {
    id: 'R20261204-03',
    name: '甲状腺超声报告',
    patientId: 'P20260002',
    type: '影像检查',
    submittedAt: '2026-12-04 15:20',
    priority: '低',
    status: '已通过',
    chiefComplaint: '偶有咽部异物感。',
    presentIllness: '甲状腺结节病史 3 年，定期复查，无声音嘶哑、吞咽困难。',
    findings:
      '甲状腺右叶见 8 mm × 6 mm 低回声结节，形态规则，边界清晰，未见明显血流信号；TI-RADS 3 类。',
    aiOpinions: [
      {
        agent: '影像智能体',
        opinion: '结节形态规则、边界清晰，TI-RADS 3 类，倾向良性。',
        confidence: '较高',
      },
      {
        agent: '内分泌智能体',
        opinion: '甲功未见异常，建议 6–12 个月复查超声。',
        confidence: '较高',
      },
    ],
    diagnosis: '甲状腺右叶结节（TI-RADS 3 类），建议定期随访。',
    evidence: ['《甲状腺结节超声诊断指南》：TI-RADS 3 类恶性风险 <5%，以随访为主。'],
    reviewOpinion: '影像与临床相符，同意随访建议。',
    reviewedAt: '2026-12-04 16:05',
  },
  {
    id: 'R20261203-01',
    name: '冠状动脉 CTA 报告',
    patientId: 'P20260005',
    type: '影像检查',
    submittedAt: '2026-12-03 11:05',
    priority: '高',
    status: '已驳回',
    chiefComplaint: '双下肢轻度水肿、乏力 3 天。',
    presentIllness:
      '慢性肾脏病 3 期病史，近期血压波动，出现双下肢水肿及乏力，无明显胸痛。',
    findings:
      '左前降支近段见混合斑块，管腔轻度狭窄；右冠状动脉未见明显狭窄；心包未见积液。',
    aiOpinions: [
      {
        agent: '心血管智能体',
        opinion: '前降支轻度狭窄，暂不支持急性冠脉综合征。',
        confidence: '中等',
      },
      {
        agent: '肾内科智能体',
        opinion: '肾功能不全患者使用碘对比剂需评估风险，建议补充肾小球滤过率。',
        confidence: '较高',
      },
    ],
    diagnosis: '冠状动脉轻度粥样硬化，慢性肾脏病 3 期。',
    evidence: ['《慢性肾脏病对比剂使用专家共识》：eGFR <60 需评估对比剂肾病风险。'],
    reviewOpinion: '缺少检查前 eGFR 记录，建议补充后重新提交。',
    reviewedAt: '2026-12-03 14:30',
  },
  {
    id: 'R20261202-02',
    name: '肺功能检查报告',
    patientId: 'P20260004',
    type: '功能检查',
    submittedAt: '2026-12-02 16:30',
    priority: '中',
    status: '待审核',
    chiefComplaint: '咽痛、低热 1 周。',
    presentIllness: '1 周前受凉后出现咽痛、低热，最高体温 37.8℃，伴轻度干咳，无呼吸困难。',
    findings:
      'FEV1/FVC 78%，FEV1 占预计值 92%；支气管舒张试验阴性；肺弥散功能正常。',
    aiOpinions: [
      {
        agent: '呼吸智能体',
        opinion: '肺功能指标在正常范围，不支持哮喘或慢阻肺诊断。',
        confidence: '较高',
      },
      {
        agent: '分诊智能体',
        opinion: '结合上呼吸道感染病史，建议对症治疗并观察体温变化。',
        confidence: '中等',
      },
    ],
    diagnosis: '肺功能正常范围，急性上呼吸道感染。',
    evidence: ['《肺功能检查指南》：FEV1/FVC ≥70% 且 FEV1 占预计值 ≥80% 属于正常范围。'],
    reviewOpinion: '',
    reviewedAt: '',
  },
]

export function getReportById(reportId) {
  return reports.find((report) => report.id === reportId) ?? null
}
