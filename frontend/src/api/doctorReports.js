import request from './request'

export function getPendingDoctorReports({ page = 1, pageSize = 8 } = {}) {
  return request.get('/doctor/medical-reports/pending', {
    params: { page, pageSize },
  })
}

export function getDoctorReportDetail(reportId) {
  return request.get(`/doctor/medical-reports/${encodeURIComponent(reportId)}`)
}

export function downloadDoctorReportAttachment(
  reportId,
  attachmentId,
  { silent = false } = {},
) {
  return request.get(
    `/doctor/medical-reports/${encodeURIComponent(reportId)}/attachments/${encodeURIComponent(attachmentId)}`,
    {
      responseType: 'blob',
      timeout: 60000,
      skipErrorMessage: silent,
    },
  )
}

export function approveDoctorReport(reportId, { comment } = {}) {
  const normalizedComment = typeof comment === 'string' ? comment.trim() : ''
  return request.post(
    `/doctor/medical-reports/${encodeURIComponent(reportId)}/approve`,
    normalizedComment ? { comment: normalizedComment } : {},
  )
}

export function returnDoctorReport(reportId, { reason } = {}) {
  return request.post(
    `/doctor/medical-reports/${encodeURIComponent(reportId)}/return`,
    { reason: typeof reason === 'string' ? reason.trim() : '' },
  )
}
