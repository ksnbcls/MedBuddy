/**
 * 管理端审计日志演示数据（虚构）
 */

export const auditModuleOptions = ['用户管理', '专家管理', '权限配置', '系统设置', '审计日志']
export const auditResultOptions = ['成功', '失败']

export const adminAuditLogs = [
  { id: 'LOG-1208-001', time: '2026-12-08 09:12', operator: '平台管理员', role: '管理员', module: '用户管理', action: '查看用户', target: 'U1001 张明远', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1208-002', time: '2026-12-08 09:05', operator: '平台管理员', role: '管理员', module: '专家管理', action: '审核专家', target: 'E-2026-004 刘医生', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1208-003', time: '2026-12-08 08:58', operator: '平台管理员', role: '管理员', module: '权限配置', action: '修改权限', target: '医生端 · 会诊报告', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1208-004', time: '2026-12-08 08:40', operator: '王医生', role: '医生', module: '审计日志', action: '导出日志', target: '2026-12 操作日志', result: '失败', ip: '10.0.0.31' },
  { id: 'LOG-1208-005', time: '2026-12-08 08:32', operator: '平台管理员', role: '管理员', module: '系统设置', action: '更新设置', target: '通知配置', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1207-001', time: '2026-12-07 17:20', operator: '平台管理员', role: '管理员', module: '用户管理', action: '禁用用户', target: 'U1011 吴俊杰', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1207-002', time: '2026-12-07 16:45', operator: '平台管理员', role: '管理员', module: '专家管理', action: '查看申请', target: 'E-2026-001 李主任', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1207-003', time: '2026-12-07 15:30', operator: '平台管理员', role: '管理员', module: '权限配置', action: '查看权限', target: '患者端', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1207-004', time: '2026-12-07 14:10', operator: '李主任', role: '医生', module: '用户管理', action: '查看用户', target: 'U1005 陈晓梅', result: '成功', ip: '10.0.0.27' },
  { id: 'LOG-1207-005', time: '2026-12-07 11:05', operator: '平台管理员', role: '管理员', module: '审计日志', action: '查询日志', target: '专家管理', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1206-001', time: '2026-12-06 16:40', operator: '平台管理员', role: '管理员', module: '专家管理', action: '驳回申请', target: 'E-2026-007 吴医生', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1206-002', time: '2026-12-06 15:22', operator: '平台管理员', role: '管理员', module: '系统设置', action: '更新设置', target: '安全策略', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1206-003', time: '2026-12-06 14:08', operator: '平台管理员', role: '管理员', module: '用户管理', action: '新增用户', target: 'U1012 黄丽娟', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1206-004', time: '2026-12-06 10:12', operator: '赵主任', role: '医生', module: '审计日志', action: '查询日志', target: '登录记录', result: '失败', ip: '10.0.0.44' },
  { id: 'LOG-1205-001', time: '2026-12-05 18:02', operator: '平台管理员', role: '管理员', module: '权限配置', action: '修改权限', target: '管理员端 · 系统设置', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1205-002', time: '2026-12-05 16:35', operator: '平台管理员', role: '管理员', module: '专家管理', action: '审核专家', target: 'E-2026-005 陈医生', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1205-003', time: '2026-12-05 15:20', operator: '平台管理员', role: '管理员', module: '用户管理', action: '编辑用户', target: 'U1006 刘桂芳', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1205-004', time: '2026-12-05 11:40', operator: '平台管理员', role: '管理员', module: '系统设置', action: '查看设置', target: '基础参数', result: '成功', ip: '10.0.0.12' },
  { id: 'LOG-1205-005', time: '2026-12-05 09:18', operator: '王医生', role: '医生', module: '用户管理', action: '查看用户', target: 'U1008 孙浩然', result: '成功', ip: '10.0.0.31' },
  { id: 'LOG-1204-001', time: '2026-12-04 17:55', operator: '平台管理员', role: '管理员', module: '审计日志', action: '导出日志', target: '2026-12-04 操作日志', result: '成功', ip: '10.0.0.12' },
]
