/**
 * 患者端医生目录演示数据（虚构）
 * 与现有会诊医生、专家管理数据保持同一批医生身份。
 */

export const doctors = [
  {
    id: 'D01',
    name: '王医生',
    department: '心血管内科',
    title: '主治医师',
    hospital: 'MedBuddy 演示医院',
    specialties: ['冠心病', '高血压', '心律失常'],
    years: 10,
    intro:
      '从事心血管内科临床工作 10 年，关注冠心病与高血压的规范化诊疗，参与多项院内会诊与慢病管理工作。',
  },
  {
    id: 'D02',
    name: '李主任',
    department: '呼吸内科',
    title: '主任医师',
    hospital: '演示市第一医院',
    specialties: ['慢阻肺', '肺部感染', '肺结节'],
    years: 18,
    intro: '长期从事呼吸系统疾病诊治，擅长肺结节随访管理与慢性气道疾病规范化治疗。',
  },
  {
    id: 'D03',
    name: '赵主任',
    department: '医学影像科',
    title: '主任医师',
    hospital: '演示市第一医院',
    specialties: ['胸部影像', '结节评估'],
    years: 16,
    intro: '专注胸部影像诊断与肺结节风险评估，参与多学科会诊影像意见整合。',
  },
  {
    id: 'D04',
    name: '陈医生',
    department: '临床药学部',
    title: '主管药师',
    hospital: '演示市中心医院',
    specialties: ['用药安全', '药物相互作用'],
    years: 9,
    intro: '负责临床用药审核与用药教育，关注慢病患者的联合用药安全。',
  },
  {
    id: 'D05',
    name: '孙主任',
    department: '肾内科',
    title: '主任医师',
    hospital: '演示市中心医院',
    specialties: ['慢性肾病', '血液净化'],
    years: 20,
    intro: '长期从事慢性肾脏病一体化治疗，擅长肾病合并高血压的综合管理。',
  },
  {
    id: 'D06',
    name: '刘医生',
    department: '全科医学科',
    title: '主治医师',
    hospital: 'MedBuddy 演示医院',
    specialties: ['常见病诊治', '健康管理'],
    years: 8,
    intro: '关注常见病、多发病的早期识别与健康管理，为患者提供连续性的全科照护。',
  },
  {
    id: 'D07',
    name: '郑医生',
    department: '骨科',
    title: '副主任医师',
    hospital: '演示市第三医院',
    specialties: ['腰颈痛', '运动损伤'],
    years: 11,
    intro: '擅长脊柱与关节退行性疾病诊治，注重运动康复与疼痛管理。',
  },
  {
    id: 'D08',
    name: '吴医生',
    department: '神经内科',
    title: '副主任医师',
    hospital: '演示市第三医院',
    specialties: ['头痛', '眩晕'],
    years: 12,
    intro: '从事神经内科临床工作 12 年，擅长头痛、眩晕及脑血管病危险因素管理。',
  },
]

export function getDoctorById(doctorId) {
  return doctors.find((item) => item.id === doctorId) ?? null
}

export const doctorDepartments = [...new Set(doctors.map((item) => item.department))]
