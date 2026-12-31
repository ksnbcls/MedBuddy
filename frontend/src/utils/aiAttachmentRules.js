export const MAX_ATTACHMENTS_PER_MESSAGE = 5
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024
export const MAX_FILE_BYTES = 20 * 1024 * 1024
export const IMAGE_ATTACHMENT_EXTENSIONS = new Set(['jpg', 'jpeg', 'png', 'webp', 'gif'])
export const FILE_ATTACHMENT_EXTENSIONS = new Set([
  'pdf',
  'doc',
  'docx',
  'xls',
  'xlsx',
  'txt',
  'csv',
])
export const ATTACHMENT_ACCEPT = [
  '.jpg',
  '.jpeg',
  '.png',
  '.webp',
  '.gif',
  '.pdf',
  '.doc',
  '.docx',
  '.xls',
  '.xlsx',
  '.txt',
  '.csv',
  'image/jpeg',
  'image/png',
  'image/webp',
  'image/gif',
  'application/pdf',
].join(',')

export function formatFileSize(sizeBytes) {
  const size = Number(sizeBytes)
  if (!Number.isFinite(size) || size <= 0) return '0 KB'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

export function attachmentExtension(fileName) {
  const match = /\.([^.]+)$/.exec(String(fileName || ''))
  return match ? match[1].toLowerCase() : ''
}

export function attachmentKind(fileName) {
  const extension = attachmentExtension(fileName)
  if (IMAGE_ATTACHMENT_EXTENSIONS.has(extension)) return 'image'
  if (FILE_ATTACHMENT_EXTENSIONS.has(extension)) return 'file'
  return ''
}

export function attachmentValidationMessage(file) {
  if (!file || !file.size) return '附件不能为空'
  const kind = attachmentKind(file.name)
  if (!kind) return '仅支持 JPG、PNG、WebP、GIF、PDF、Word、Excel、TXT 和 CSV 文件'
  if (String(file.name).length > 255) return '附件文件名不能超过 255 个字符'
  const limit = kind === 'image' ? MAX_IMAGE_BYTES : MAX_FILE_BYTES
  if (file.size > limit) {
    return kind === 'image' ? '单张图片不能超过 10 MB' : '单个文件不能超过 20 MB'
  }
  return ''
}
