/**
 * 患者端「检查报告」演示数据（虚构）
 * 统一关联患者 P20260001 张明远，日期与现有病例保持对应。
 */

export const reportTypeOptions = ['检验报告', '影像检查', '功能检查']
export const reportStatusOptions = ['待查看', '已查看']

export const patientReports = [
  {
    id: 'RP-20261205-01',
    patientId: 'P20260001',
    name: '胸部 CT 影像报告',
    type: '影像检查',
    department: '医学影像科',
    examDate: '2026-12-05',
    status: '待查看',
    reportNo: 'CT-20261205-018',
    examOrg: 'MedBuddy 演示医院',
    doctor: '赵主任',
    reviewedAt: '2026-12-05 15:20',
    indicators: [
      { name: '右肺上叶结节', value: '6 mm', reference: '≤ 8 mm', status: '正常' },
      { name: '结节边界', value: '清晰', reference: '清晰', status: '正常' },
      { name: '纵隔淋巴结', value: '未见肿大', reference: '未见肿大', status: '正常' },
    ],
    aiSummary:
      '右肺上叶 6 mm 磨玻璃结节，边界清晰、密度均匀，未见明显恶性征象；结合既往影像建议定期随访观察。',
    doctorOpinion:
      '影像表现与既往相仿，建议按计划 6 个月后复查胸部 CT；如出现胸痛加重或气短明显，及时门诊就诊。',
    followUp: ['6 个月后复查胸部 CT。', '出现胸痛加重、咯血等症状时及时就诊。'],
  },
  {
    id: 'RP-20261120-02',
    patientId: 'P20260001',
    name: '血脂四项检验报告',
    type: '检验报告',
    department: '检验科',
    examDate: '2026-11-20',
    status: '已查看',
    reportNo: 'LAB-20261120-042',
    examOrg: 'MedBuddy 演示医院',
    doctor: '王医生',
    reviewedAt: '2026-11-20 16:05',
    indicators: [
      { name: '总胆固醇', value: '6.2 mmol/L', reference: '< 5.2 mmol/L', status: '偏高' },
      { name: '低密度脂蛋白', value: '4.1 mmol/L', reference: '< 3.4 mmol/L', status: '偏高' },
      { name: '高密度脂蛋白', value: '1.1 mmol/L', reference: '> 1.0 mmol/L', status: '正常' },
      { name: '甘油三酯', value: '2.3 mmol/L', reference: '< 1.7 mmol/L', status: '偏高' },
    ],
    aiSummary:
      '总胆固醇、低密度脂蛋白与甘油三酯均高于参考范围，提示血脂控制欠佳，需结合饮食、运动与调脂治疗综合管理。',
    doctorOpinion:
      '继续规律服用他汀类药物，坚持低脂饮食与有氧运动，3 个月后复查血脂四项；如出现肌肉酸痛及时告知。',
    followUp: ['3 个月后复查血脂四项。', '保持低脂饮食与规律运动。'],
  },
  {
    id: 'RP-20260918-03',
    patientId: 'P20260001',
    name: '血常规检验报告',
    type: '检验报告',
    department: '检验科',
    examDate: '2026-09-18',
    status: '已查看',
    reportNo: 'LAB-20260918-011',
    examOrg: 'MedBuddy 演示医院',
    doctor: '李医生',
    reviewedAt: '2026-09-18 14:30',
    indicators: [
      { name: '白细胞计数', value: '11.2 ×10⁹/L', reference: '3.5–9.5 ×10⁹/L', status: '偏高' },
      { name: '中性粒细胞比例', value: '78%', reference: '40%–75%', status: '偏高' },
      { name: '血红蛋白', value: '142 g/L', reference: '130–175 g/L', status: '正常' },
      { name: '血小板计数', value: '210 ×10⁹/L', reference: '125–350 ×10⁹/L', status: '正常' },
    ],
    aiSummary:
      '白细胞与中性粒细胞比例升高，结合近期咽痛、低热表现，提示可能存在细菌感染，需结合临床症状判断。',
    doctorOpinion:
      '血象符合上呼吸道感染表现，目前以对症治疗为主；若体温持续超过 3 天或症状加重，建议复诊并复查血常规。',
    followUp: ['多饮水、注意休息。', '体温持续异常时及时复诊。'],
  },
  {
    id: 'RP-20260806-04',
    patientId: 'P20260001',
    name: '腰椎正侧位 X 线报告',
    type: '影像检查',
    department: '医学影像科',
    examDate: '2026-08-06',
    status: '已查看',
    reportNo: 'XR-20260806-006',
    examOrg: 'MedBuddy 演示医院',
    doctor: '赵医生',
    reviewedAt: '2026-08-06 11:15',
    indicators: [
      { name: '腰椎生理曲度', value: '变直', reference: '正常生理曲度', status: '异常' },
      { name: '椎间隙', value: '未见明显狭窄', reference: '未见狭窄', status: '正常' },
      { name: '骨质增生', value: '轻度', reference: '无或轻度', status: '正常' },
    ],
    aiSummary:
      '腰椎生理曲度变直，椎间隙未见明显狭窄，符合腰肌劳损相关表现，未见明确骨性压迫征象。',
    doctorOpinion:
      '建议避免久坐与弯腰负重，进行核心肌群锻炼，局部热敷；疼痛明显时可短期外用止痛药。',
    followUp: ['坚持腰背肌功能锻炼。', '疼痛持续加重时复查。'],
  },
  {
    id: 'RP-20260712-05',
    patientId: 'P20260001',
    name: '动态血压监测报告',
    type: '功能检查',
    department: '心血管内科',
    examDate: '2026-07-12',
    status: '待查看',
    reportNo: 'BP-20260712-003',
    examOrg: 'MedBuddy 演示医院',
    doctor: '王医生',
    reviewedAt: '2026-07-13 09:40',
    indicators: [
      { name: '平均收缩压', value: '148 mmHg', reference: '< 130 mmHg', status: '偏高' },
      { name: '平均舒张压', value: '92 mmHg', reference: '< 80 mmHg', status: '偏高' },
      { name: '昼夜血压节律', value: '非杓型', reference: '杓型', status: '异常' },
    ],
    aiSummary:
      '全天平均血压高于目标值，昼夜节律呈非杓型，提示血压控制欠佳并可能影响夜间心血管负荷。',
    doctorOpinion:
      '调整降压方案并加强家庭血压监测，记录早晚血压；减少钠盐摄入、控制体重，按时复诊评估。',
    followUp: ['每日早晚测量并记录血压。', '2 周后复诊评估降压效果。'],
  },
]

export function getPatientReportById(reportId) {
  return patientReports.find((item) => item.id === reportId) ?? null
}
