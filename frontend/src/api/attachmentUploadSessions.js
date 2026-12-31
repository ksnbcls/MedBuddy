import request from './request'

export function createAttachmentUploadSession({ consultationId = null } = {}) {
  const payload =
    Number.isInteger(consultationId) && consultationId > 0
      ? { consultationId }
      : {}
  return request.post('/attachment-upload-sessions', payload)
}

export function getAttachmentUploadSession(sessionId) {
  return request.get(
    `/attachment-upload-sessions/${encodeURIComponent(sessionId)}`,
  )
}

export function revokeAttachmentUploadSession(sessionId) {
  return request.delete(
    `/attachment-upload-sessions/${encodeURIComponent(sessionId)}`,
  )
}

export function getPublicAttachmentUploadSession(token) {
  return request.get(
    `/attachment-upload-sessions/public/${encodeURIComponent(token)}`,
    {
      skipAuth: true,
      skipAuthRedirect: true,
      skipErrorMessage: true,
    },
  )
}

export function uploadPublicAttachmentSessionFile(
  token,
  file,
  { timeout = 60000 } = {},
) {
  return request.post(
    `/attachment-upload-sessions/public/${encodeURIComponent(token)}/attachments`,
    file,
    {
      params: { fileName: file?.name || 'attachment' },
      headers: {
        'Content-Type': file?.type || 'application/octet-stream',
      },
      timeout,
      skipAuth: true,
      skipAuthRedirect: true,
      skipErrorMessage: true,
    },
  )
}
