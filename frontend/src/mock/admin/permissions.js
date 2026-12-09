/**
 * 管理端角色权限演示数据（虚构）
 */

export const permissionRoles = [
  { key: 'patient', label: '患者', description: '仅可访问本人病例、报告与问诊记录' },
  { key: 'doctor', label: '医生/专家', description: '可管理患者、参与会诊与审核报告' },
  { key: 'admin', label: '管理员', description: '平台用户、专家、权限与系统配置管理' },
]

export const permissionModules = [
  '患者档案',
  '病例管理',
  'AI 会诊',
  '会诊报告',
  '会诊记录',
  '用户管理',
  '专家管理',
  '权限配置',
  '审计日志',
  '系统设置',
]

export const permissionActions = ['查看', '新增', '编辑', '删除', '审核']

const adminFull = Object.fromEntries(
  permissionModules.map((module) => [module, [...permissionActions]]),
)

export const defaultPermissions = {
  patient: {
    患者档案: ['查看'],
    病例管理: ['查看'],
    'AI 会诊': ['查看', '新增'],
    会诊报告: [],
    会诊记录: ['查看'],
    用户管理: [],
    专家管理: [],
    权限配置: [],
    审计日志: [],
    系统设置: [],
  },
  doctor: {
    患者档案: ['查看', '编辑'],
    病例管理: ['查看', '新增', '编辑'],
    'AI 会诊': ['查看', '新增', '编辑', '审核'],
    会诊报告: ['查看', '审核'],
    会诊记录: ['查看'],
    用户管理: [],
    专家管理: ['查看'],
    权限配置: [],
    审计日志: [],
    系统设置: [],
  },
  admin: adminFull,
}

export function clonePermissions(source = defaultPermissions) {
  return Object.fromEntries(
    Object.entries(source).map(([role, modules]) => [
      role,
      Object.fromEntries(
        Object.entries(modules).map(([module, actions]) => [module, [...actions]]),
      ),
    ]),
  )
}
