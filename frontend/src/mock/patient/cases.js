/**
 * 患者端「我的病例」演示数据（虚构）
 * 统一关联患者 P20260001 张明远。
 */

export const caseStatusOptions = ['随访中', '待复诊', '已结案']
export const caseTypeOptions = ['门诊', '复诊']

export const patientCases = [
  {
    id: 'C-20261205-01',
    patientId: 'P20260001',
    visitDate: '2026-12-05',
    department: '心血管内科',
    doctor: '王医生',
    type: '门诊',
    diagnosis: '胸闷待查（冠心病待排）',
    status: '随访中',
    symptoms: ['间断性胸闷', '活动后气短'],
    treatment:
      '完善冠状动脉 CTA 检查，继续监测血压与血脂；低盐低脂饮食，避免剧烈运动，如出现持续胸痛及时就诊。',
    medications: [
      { name: '硝苯地平控释片', dosage: '30 mg', frequency: '每日一次' },
      { name: '阿托伐他汀钙片', dosage: '20 mg', frequency: '每晚一次' },
    ],
    followUps: [
      {
        date: '2026-12-15',
        department: '心血管内科',
        note: '复查血压、血脂，结合 CTA 结果评估是否需要进一步检查。',
      },
    ],
  },
  {
    id: 'C-20261120-02',
    patientId: 'P20260001',
    visitDate: '2026-11-20',
    department: '心血管内科',
    doctor: '王医生',
    type: '复诊',
    diagnosis: '高脂血症',
    status: '已结案',
    symptoms: ['无明显不适', '体检发现血脂升高'],
    treatment: '继续他汀类药物调脂治疗，控制饮食并保持规律运动，3 个月后复查血脂。',
    medications: [{ name: '阿托伐他汀钙片', dosage: '20 mg', frequency: '每晚一次' }],
    followUps: [
      {
        date: '2027-02-20',
        department: '心血管内科',
        note: '复查血脂四项，评估调脂效果。',
      },
    ],
  },
  {
    id: 'C-20260918-01',
    patientId: 'P20260001',
    visitDate: '2026-09-18',
    department: '全科医学科',
    doctor: '李医生',
    type: '门诊',
    diagnosis: '急性上呼吸道感染',
    status: '已结案',
    symptoms: ['咽痛', '低热', '轻度干咳'],
    treatment: '对症治疗，多饮水、注意休息；体温超过 38.5℃ 可服用退热药，3 天无缓解复诊。',
    medications: [{ name: '对乙酰氨基酚片', dosage: '0.5 g', frequency: '必要时服用' }],
    followUps: [
      {
        date: '2026-09-21',
        department: '全科医学科',
        note: '症状缓解，未再发热，无需继续用药。',
      },
    ],
  },
  {
    id: 'C-20260806-03',
    patientId: 'P20260001',
    visitDate: '2026-08-06',
    department: '骨科',
    doctor: '赵医生',
    type: '门诊',
    diagnosis: '腰肌劳损',
    status: '已结案',
    symptoms: ['久坐后腰部酸痛', '弯腰时加重'],
    treatment: '避免久坐与弯腰负重，局部热敷，进行核心肌群锻炼；疼痛明显时可短期使用外用止痛药。',
    medications: [{ name: '双氯芬酸二乙胺乳胶剂', dosage: '适量', frequency: '每日两次外用' }],
    followUps: [
      {
        date: '2026-09-06',
        department: '骨科',
        note: '腰痛明显缓解，建议继续保持锻炼习惯。',
      },
    ],
  },
  {
    id: 'C-20260712-01',
    patientId: 'P20260001',
    visitDate: '2026-07-12',
    department: '心血管内科',
    doctor: '王医生',
    type: '复诊',
    diagnosis: '高血压 2 级',
    status: '待复诊',
    symptoms: ['偶有头晕', '家庭自测血压偏高'],
    treatment: '调整降压方案，规律监测家庭血压并记录；减少钠盐摄入，控制体重。',
    medications: [{ name: '硝苯地平控释片', dosage: '30 mg', frequency: '每日一次' }],
    followUps: [
      {
        date: '2026-12-15',
        department: '心血管内科',
        note: '复诊评估血压控制情况，必要时调整用药。',
      },
    ],
  },
]

export function getPatientCaseById(caseId) {
  return patientCases.find((item) => item.id === caseId) ?? null
}
