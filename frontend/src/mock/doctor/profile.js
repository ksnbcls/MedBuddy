/**
 * 医生端个人中心演示数据（虚构）
 * 与 mdtRooms.currentDoctor 保持同一医生身份。
 */
import { currentDoctor } from './mdtRooms'

export const doctorProfile = {
  id: currentDoctor.id,
  name: currentDoctor.name,
  gender: '男',
  employeeNo: 'MB-D-2021-018',
  department: currentDoctor.department,
  title: currentDoctor.title,
  phone: '13800006621',
  email: 'wang.doctor@medbuddy.demo',
  bio: '从事心血管内科临床工作 10 年，关注冠心病与高血压的规范化诊疗，参与多项院内会诊与慢病管理工作。',
  specialties: ['冠心病', '高血压', '心律失常', '心力衰竭'],
  status: '在职',
  joinedAt: '2021-07-01',
  loginAccount: 'wang.doctor',
  lastLogin: '2026-12-07 09:12',
  accountRole: '医生/专家',
}

export const defaultPreferences = {
  messageNotify: true,
  emailNotify: false,
  weeklyDigest: true,
}

export function maskPhone(phone) {
  return String(phone).replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2')
}
