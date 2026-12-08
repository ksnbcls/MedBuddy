/**
 * 患者端个人中心演示数据（虚构）
 * 统一关联患者 P20260001 张明远。
 */

export const patientProfile = {
  id: 'P20260001',
  name: '张明远',
  gender: '男',
  age: 54,
  phone: '13800002048',
  idCard: '110101********1234',
  address: '演示市和平区健康路 12 号',
  bloodType: 'A 型',
  height: '172 cm',
  weight: '78 kg',
  allergies: ['青霉素过敏'],
  chronicDiseases: ['高血压 2 级', '高脂血症'],
  medicalHistory: ['高血压（2018 年确诊）', '2023 年阑尾切除术'],
  surgeries: ['2023 年阑尾切除术'],
  emergencyContact: {
    name: '李晓兰',
    relation: '配偶',
    phone: '13900007788',
  },
  registeredAt: '2024-06-12',
  preferences: {
    messageNotify: true,
    reportNotify: true,
    followUpNotify: false,
  },
  privacy: {
    shareRecords: true,
    allowResearch: false,
  },
}

export const relationOptions = ['配偶', '父母', '子女', '兄弟姐妹', '其他']

export function maskPhone(phone) {
  return String(phone).replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2')
}
