export { default as request } from './request'
export { login } from './auth'
export {
  approveDoctorReport,
  getDoctorReportDetail,
  getPendingDoctorReports,
  returnDoctorReport,
} from './doctorReports'
export {
  cancelAiConsultation,
  completeAiConsultation,
  createAiConsultation,
  getAiConsultation,
  listAiConsultationMessages,
  listAiConsultations,
  sendAiConsultationMessage,
} from './aiConsultations'
export { listPatientReports } from './patientReports'
