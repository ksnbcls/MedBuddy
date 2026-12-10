/**
 * 聊天附件工具：统一附件结构 { id, name, size, type, isImage, url }
 * 仅使用浏览器本地文件，不包含真实上传逻辑。
 */

export const MAX_ATTACHMENT_SIZE = 10 * 1024 * 1024

export const IMAGE_ACCEPT = '.jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp'
export const DOCUMENT_ACCEPT =
  '.pdf,.doc,.docx,.txt,.xls,.xlsx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,application/vnd.ms-excel,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const DOCUMENT_TYPES = [
  'application/pdf',
  'application/msword',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'text/plain',
  'application/vnd.ms-excel',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
]

let sequence = 0

export function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 KB'
  if (bytes < 1024 * 1024) return `${Math.ceil(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function isImageFile(file) {
  return IMAGE_TYPES.includes(file.type)
}

export function isAllowedFile(file) {
  return IMAGE_TYPES.includes(file.type) || DOCUMENT_TYPES.includes(file.type)
}

function readAsDataUrl(file) {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result ?? ''))
    reader.onerror = () => resolve('')
    reader.readAsDataURL(file)
  })
}

function createObjectUrl(file) {
  try {
    if (typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function') {
      return URL.createObjectURL(file)
    }
  } catch {
    // 本地预览不可用时仅展示文件信息
  }
  return ''
}

export async function buildAttachment(file) {
  const image = isImageFile(file)
  sequence += 1

  return {
    id: `ATT-${Date.now()}-${sequence}`,
    name: file.name,
    size: file.size,
    type: file.type,
    isImage: image,
    url: image ? await readAsDataUrl(file) : createObjectUrl(file),
  }
}

export function validateFiles(files) {
  const errors = []
  const accepted = []

  files.forEach((file) => {
    if (!isAllowedFile(file)) {
      errors.push(`${file.name}：不支持的文件类型`)
      return
    }
    if (file.size > MAX_ATTACHMENT_SIZE) {
      errors.push(`${file.name}：文件不能超过 10 MB`)
      return
    }
    accepted.push(file)
  })

  return { accepted, errors }
}
