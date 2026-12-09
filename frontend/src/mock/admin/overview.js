/**
 * 管理端工作台概览演示数据（虚构）
 */

import { adminExperts } from './experts'
import { adminAuditLogs } from './auditLogs'

export const adminOverview = {
  stats: [
    {
      key: 'users',
      label: '平台用户',
      value: '1,286',
      unit: '人',
      trend: '较上月 +4.2%',
      icon: 'User',
      tone: 'slate',
    },
    {
      key: 'experts',
      label: '待审核专家',
      value: adminExperts.filter((item) => item.status === '待审核').length,
      unit: '位',
      trend: '需尽快处理',
      icon: 'Avatar',
      tone: 'amber',
    },
    {
      key: 'doctors',
      label: '医生总数',
      value: '86',
      unit: '位',
      trend: '覆盖 12 个科室',
      icon: 'UserFilled',
      tone: 'teal',
    },
    {
      key: 'actions',
      label: '今日操作',
      value: 42,
      unit: '次',
      trend: '含 3 次失败',
      icon: 'DataAnalysis',
      tone: 'violet',
    },
  ],
  systemStatus: [
    { name: '平台服务', status: '正常', note: '响应 120 ms' },
    { name: '数据库', status: '正常', note: '连接池 32%' },
    { name: 'AI 服务', status: '正常', note: '队列 0' },
  ],
  pendingExperts: adminExperts.filter((item) => item.status === '待审核').slice(0, 5),
  recentLogs: adminAuditLogs.slice(0, 6),
}
