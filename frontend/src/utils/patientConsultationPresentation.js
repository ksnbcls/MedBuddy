const CONSULTATION_STATUS_META = {
  ongoing: { label: '进行中', type: 'primary' },
  completed: { label: '已完成', type: 'success' },
  cancelled: { label: '已取消', type: 'info' },
}

const REPORT_STATUS_META = {
  pending_review: { label: '待医生审核', type: 'warning' },
  reviewing: { label: '医生审核中', type: 'primary' },
  approved: { label: '已审核通过', type: 'success' },
  returned: { label: '已退回', type: 'danger' },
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
}

const CONTENT_TYPE_LABELS = {
  text: '文本',
  image: '图片',
  file: '文件',
}

const AGENT_LABELS = {
  guide_agent: '全科智能体',
  consultation_flow: '会诊协调智能体',
  cardiology_agent: '心血管智能体',
  respiratory_agent: '呼吸智能体',
  neurology_agent: '神经内科智能体',
  pharmacy_agent: '用药安全智能体',
  dermatology_agent: '皮肤科智能体',
  ophthalmology_agent: '眼科智能体',
}

export function consultationStatusLabel(status) {
  return CONSULTATION_STATUS_META[status]?.label ?? status ?? '—'
}

export function consultationStatusType(status) {
  return CONSULTATION_STATUS_META[status]?.type ?? 'info'
}

export function reportStatusLabel(status) {
  return REPORT_STATUS_META[status]?.label ?? status ?? '—'
}

export function reportStatusType(status) {
  return REPORT_STATUS_META[status]?.type ?? 'info'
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

export function agentDisplayName(agentName) {
  if (!agentName) return 'AI 主智能体'
  return AGENT_LABELS[agentName] ?? agentName
}

export function errorStatus(error) {
  return error?.apiStatus ?? error?.status ?? error?.response?.status ?? null
}

export function formatDateTime(value) {
  if (!value) return '—'
  const text = String(value)
  if (text.includes('T')) {
    return text.replace('T', ' ').replace(/\.\d+/, '').slice(0, 19)
  }
  return text
}

export function formatDateTimeMinute(value) {
  if (!value) return '—'
  const text = String(value)
  if (text.includes('T')) {
    return text.replace('T', ' ').replace(/\.\d+/, '').slice(0, 16)
  }
  return text.slice(0, 16)
}

export function formatMessageTime(value) {
  if (!value) return ''
  const text = String(value)
  if (text.includes('T')) {
    const time = text.split('T')[1] ?? ''
    return time.replace(/\.\d+/, '').slice(0, 5)
  }
  const parts = text.split(' ')
  return parts[parts.length - 1]?.slice(0, 5) ?? text
}

export function patientConsultationErrorText(error, context = 'general') {
  const status = errorStatus(error)
  if (status === 401) return '登录状态已失效，请重新登录'
  if (status === 403) return '当前账号没有患者问诊权限'
  if (status === 404) return '问诊不存在，或当前账号无权访问'
  if (status === 409) {
    if (context === 'send') {
      return '问诊状态已变化或该消息与已有记录冲突，请刷新后重试'
    }
    if (context === 'complete') {
      return '当前问诊信息尚不完整，或问诊状态已变化，暂不能结束'
    }
    if (context === 'cancel') {
      return '当前问诊状态不允许取消，已完成问诊不能取消'
    }
    if (context === 'report') {
      return '当前问诊状态不允许生成报告'
    }
    return '问诊状态已变化，请刷新后重试'
  }
  if (status === 422) return '请求参数或消息内容不符合后端校验要求'
  if (status === 502) return 'AI 服务返回异常，请稍后重试'
  if (status === 503) return 'AI 问诊服务暂时不可用，请稍后重试'
  return error?.apiMessage || error?.message || '请求失败，请稍后重试'
}
