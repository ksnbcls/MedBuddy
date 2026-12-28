import request from './request'

export function createAiConsultation({ title = 'AI 智能问诊', chiefComplaint } = {}) {
  const payload = { title }
  if (typeof chiefComplaint === 'string' && chiefComplaint.trim()) {
    payload.chiefComplaint = chiefComplaint.trim()
  }
  return request.post('/ai-consultations', payload)
}

export function listAiConsultations({ page = 1, pageSize = 5, status } = {}) {
  const params = { page, pageSize }
  if (status) params.status = status
  return request.get('/ai-consultations', { params })
}

export function getAiConsultation(consultationId) {
  return request.get(`/ai-consultations/${encodeURIComponent(consultationId)}`)
}

export function sendAiConsultationMessage(
  consultationId,
  { content, baseSequenceNo, clientMessageId },
) {
  return request.post(
    `/ai-consultations/${encodeURIComponent(consultationId)}/messages`,
    {
      content: typeof content === 'string' ? content.trim() : '',
      baseSequenceNo,
      clientMessageId,
    },
  )
}

export function listAiConsultationMessages(
  consultationId,
  { afterSequenceNo = 0, limit = 200 } = {},
) {
  return request.get(
    `/ai-consultations/${encodeURIComponent(consultationId)}/messages`,
    {
      params: { afterSequenceNo, limit },
    },
  )
}

export function completeAiConsultation(consultationId) {
  return request.post(`/ai-consultations/${encodeURIComponent(consultationId)}/complete`)
}

export function cancelAiConsultation(consultationId) {
  return request.post(`/ai-consultations/${encodeURIComponent(consultationId)}/cancel`)
}
