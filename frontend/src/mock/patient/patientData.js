/**
 * 患者端数据读取：按患者 ID 隔离演示数据。
 * 预置患者 P20260001 拥有完整演示记录，新注册患者初始无记录。
 */
import { getPatientById } from '@/mock/doctor/patients'
import { patientCases } from './cases'
import { patientHomeOverview } from './overview'
import { patientReports } from './reports'

export const DEMO_PATIENT_ID = 'P20260001'

export function getPatientHomeData(patientId) {
  if (patientId !== DEMO_PATIENT_ID) return null
  const base = getPatientById(patientId)
  return {
    ...patientHomeOverview,
    lastVisit: base?.lastVisit ?? '2026-12-05 09:20',
  }
}

export function getPatientCaseList(patientId) {
  return patientCases.filter((item) => item.patientId === patientId)
}

export function getPatientReportList(patientId) {
  return patientReports.filter((item) => item.patientId === patientId)
}
