/**
 * 认证模块演示账号与患者档案种子数据（虚构）
 *
 * 说明：账号密码仅用于本地演示，明文保存在 localStorage 中，
 * 不代表任何真实安全认证方案。
 */

import { patientProfile } from '@/mock/patient/profile'

export const MOCK_CODE = '123456'

export const DEMO_ACCOUNTS = [
  {
    label: '患者',
    account: '13800002048',
    password: '123456',
    name: '张明远',
    description: '预置患者，包含完整健康档案与就诊记录',
  },
  {
    label: '医生/专家',
    account: 'wang.doctor',
    password: '123456',
    name: '王医生',
    description: '心血管内科医生，可查看医生工作台',
  },
  {
    label: '管理员',
    account: 'admin',
    password: 'Admin@123456',
    name: '平台管理员',
    description: '平台管理端全部功能',
  },
]

export const seedAccounts = [
  {
    id: 'A1001',
    account: '13800002048',
    phone: '13800002048',
    password: '123456',
    role: 'patient',
    name: '张明远',
    patientId: 'P20260001',
    status: '启用',
    createdAt: '2024-06-12',
  },
  {
    id: 'A1002',
    account: 'wang.doctor',
    phone: '13800006621',
    password: '123456',
    role: 'doctor',
    name: '王医生',
    doctorId: 'D01',
    status: '启用',
    createdAt: '2021-07-01',
  },
  {
    id: 'A1003',
    account: 'admin',
    phone: '13800000001',
    password: 'Admin@123456',
    role: 'admin',
    name: '平台管理员',
    status: '启用',
    createdAt: '2021-01-01',
  },
]

export const seedPatientProfiles = {
  P20260001: {
    ...patientProfile,
    allergies: [...patientProfile.allergies],
    chronicDiseases: [...patientProfile.chronicDiseases],
    medicalHistory: [...patientProfile.medicalHistory],
    surgeries: [...patientProfile.surgeries],
    emergencyContact: { ...patientProfile.emergencyContact },
    preferences: { ...patientProfile.preferences },
    privacy: { ...patientProfile.privacy },
  },
}

export function createEmptyPatientProfile({ patientId, name, phone }) {
  return {
    id: patientId,
    name,
    gender: '未填写',
    age: '',
    phone,
    idCard: '未填写',
    address: '未填写',
    bloodType: '未填写',
    height: '—',
    weight: '—',
    allergies: [],
    chronicDiseases: [],
    medicalHistory: [],
    surgeries: [],
    emergencyContact: { name: '', relation: '', phone: '' },
    registeredAt: new Date().toISOString().slice(0, 10),
    preferences: {
      messageNotify: true,
      reportNotify: true,
      followUpNotify: false,
    },
    privacy: {
      shareRecords: false,
      allowResearch: false,
    },
  }
}
