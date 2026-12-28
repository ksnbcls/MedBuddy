import request from './request'

export function listPatientReports({ page = 1, pageSize = 100 } = {}) {
  return request.get('/medical-reports', {
    params: { page, pageSize },
  })
}
