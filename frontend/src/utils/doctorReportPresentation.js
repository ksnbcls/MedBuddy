const REVIEW_STATUS_META = {
  pending_review: { label: '待审核', type: 'warning' },
  reviewing: { label: '审核中', type: 'primary' },
  approved: { label: '已通过', type: 'success' },
  returned: { label: '已退回', type: 'danger' },
}

const TASK_STATUS_META = {
  pending_accept: { label: '待接受', type: 'warning' },
  accepted: { label: '审核中', type: 'primary' },
  completed: { label: '已完成', type: 'success' },
  rejected: { label: '已拒绝', type: 'danger' },
  cancelled: { label: '已取消', type: 'info' },
}

const TASK_OUTCOME_LABELS = {
  approved: '通过',
  returned: '退回',
}

const REPORT_TYPE_LABELS = {
  ai_consultation: 'AI 问诊报告',
  mdt_consultation: 'MDT 会诊报告',
}

const CONSULTATION_STATUS_LABELS = {
  ongoing: '问诊进行中',
  completed: '问诊已完成',
  cancelled: '问诊已取消',
}

const RISK_LEVEL_META = {
  low: { label: '低风险', type: 'success' },
  moderate: { label: '中风险', type: 'warning' },
  high: { label: '高风险', type: 'danger' },
  emergency: { label: '紧急', type: 'danger' },
}

const SENDER_LABELS = {
  patient: '患者',
  main_agent: 'AI 主智能体',
  specialist_agent: '专科智能体',
  system: '系统',
}

const CONTENT_TYPE_LABELS = {
  text: '文本',
  image: '图片',
  file: '文件',
}

export const VISIBLE_MESSAGE_SENDERS = new Set([
  'patient',
  'main_agent',
  'specialist_agent',
])

export function reportStatusLabel(status) {
  return REVIEW_STATUS_META[status]?.label ?? status ?? '—'
}

export function reportStatusType(status) {
  return REVIEW_STATUS_META[status]?.type ?? 'info'
}

export function taskStatusLabel(status) {
  return TASK_STATUS_META[status]?.label ?? status ?? '—'
}

export function taskStatusType(status) {
  return TASK_STATUS_META[status]?.type ?? 'info'
}

export function taskOutcomeLabel(outcome) {
  return TASK_OUTCOME_LABELS[outcome] ?? outcome ?? '—'
}

export function reportTypeLabel(type) {
  return REPORT_TYPE_LABELS[type] ?? type ?? '—'
}

export function consultationStatusLabel(status) {
  return CONSULTATION_STATUS_LABELS[status] ?? status ?? '—'
}

export function riskLevelLabel(level) {
  return RISK_LEVEL_META[level]?.label ?? '未评估'
}

export function riskLevelType(level) {
  return RISK_LEVEL_META[level]?.type ?? 'info'
}

export function messageSenderLabel(senderType) {
  return SENDER_LABELS[senderType] ?? senderType ?? '未知'
}

export function messageContentTypeLabel(contentType) {
  return CONTENT_TYPE_LABELS[contentType] ?? contentType ?? '内容'
}

export function formatDateTime(value) {
  if (!value) return '—'
  const text = String(value)
  if (text.includes('T')) {
    return text.replace('T', ' ').replace(/\.\d+/, '').slice(0, 19)
  }
  return text
}

export function errorStatus(error) {
  return error?.apiStatus ?? error?.status ?? error?.response?.status ?? null
}

export function doctorReportErrorText(error, context = 'list') {
  const status = errorStatus(error)
  if (status === 401) return '登录状态已失效，请重新登录'
  if (status === 403) {
    return context === 'detail'
      ? '当前账号没有查看该审核报告的权限'
      : '当前账号没有医生报告审核权限'
  }
  if (status === 404) return '报告不存在，或当前医生无权访问该报告'
  if (status === 409) return '报告已被其他医生处理或状态已变化，请刷新后重试'
  if (status === 422) return '提交内容校验失败，请检查后重试'
  if (status === 503) return '报告审核服务暂时不可用，请稍后重试'
  return error?.apiMessage || error?.message || '请求失败，请稍后重试'
}

export function isDialogCancel(error) {
  return error === 'cancel' || error === 'close'
}
