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
  { content, baseSequenceNo, clientMessageId, attachmentUploadIds = [] },
) {
  const payload = {
    content: typeof content === 'string' ? content.trim() : '',
    baseSequenceNo,
    clientMessageId,
  }
  if (Array.isArray(attachmentUploadIds) && attachmentUploadIds.length) {
    payload.attachmentUploadIds = attachmentUploadIds
  }
  return request.post(
    `/ai-consultations/${encodeURIComponent(consultationId)}/messages`,
    payload,
    { timeout: 120000 },
  )
}

export function uploadAiConsultationAttachment(file, { timeout = 60000 } = {}) {
  return request.post('/ai-consultations/attachments', file, {
    params: { fileName: file?.name || 'attachment' },
    headers: {
      'Content-Type': file?.type || 'application/octet-stream',
    },
    timeout,
  })
}

export function downloadAiConsultationAttachment(
  attachmentId,
  { silent = false } = {},
) {
  return request.get(
    `/ai-consultations/attachments/${encodeURIComponent(attachmentId)}`,
    {
      responseType: 'blob',
      timeout: 60000,
      skipErrorMessage: silent,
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

export function completeAiConsultation(
  consultationId,
  { allowIncomplete = false } = {},
) {
  return request.post(
    `/ai-consultations/${encodeURIComponent(consultationId)}/complete`,
    allowIncomplete ? { allowIncomplete: true } : {},
  )
}

export function cancelAiConsultation(consultationId) {
  return request.post(`/ai-consultations/${encodeURIComponent(consultationId)}/cancel`)
}
