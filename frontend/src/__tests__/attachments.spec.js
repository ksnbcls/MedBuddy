import { describe, expect, it } from 'vitest'
import {
  MAX_ATTACHMENT_SIZE,
  formatFileSize,
  validateFiles,
} from '../utils/attachments'

describe('聊天附件工具', () => {
  it('支持常见图片与文档格式并拒绝不支持的类型', () => {
    const image = new File(['x'], 'photo.png', { type: 'image/png' })
    const document = new File(['x'], 'report.pdf', { type: 'application/pdf' })
    const invalid = new File(['x'], 'script.exe', { type: 'application/x-msdownload' })

    const { accepted, errors } = validateFiles([image, document, invalid])

    expect(accepted).toHaveLength(2)
    expect(errors).toHaveLength(1)
    expect(errors[0]).toContain('不支持的文件类型')
  })

  it('拒绝超过大小限制的文件并格式化文件大小', () => {
    const oversized = new File([new Uint8Array(MAX_ATTACHMENT_SIZE + 1)], 'big.pdf', {
      type: 'application/pdf',
    })
    const { accepted, errors } = validateFiles([oversized])

    expect(accepted).toHaveLength(0)
    expect(errors[0]).toContain('不能超过 10 MB')
    expect(formatFileSize(2048)).toBe('2 KB')
    expect(formatFileSize(2 * 1024 * 1024)).toBe('2.0 MB')
  })
})
