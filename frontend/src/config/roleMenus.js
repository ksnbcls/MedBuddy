/**
 * 角色与菜单配置
 *
 * 说明：
 * - 本文件是角色菜单的唯一数据源，侧边栏、角色切换与路由校验都从这里读取。
 * - 角色切换仅用于前端界面预览，不涉及真实权限控制。
 * - 每个菜单项的 path 必须在 router/routes.js 中存在对应路由（由单元测试兜底校验）。
 */

export const ROLE_DEFINITIONS = {
  patient: {
    key: 'patient',
    label: '患者端',
    shortLabel: '患者',
    icon: 'User',
    home: '/home',
    description: '面向患者的自助问诊、病例与报告入口',
  },
  doctor: {
    key: 'doctor',
    label: '医生/专家端',
    shortLabel: '医生/专家',
    icon: 'UserFilled',
    home: '/dashboard',
    description: '面向医生与专家的病例、会诊与报告工作区',
  },
  admin: {
    key: 'admin',
    label: '系统管理员端',
    shortLabel: '管理员',
    icon: 'Setting',
    home: '/admin',
    description: '平台用户、机构、权限与审计管理',
  },
}

export const DEFAULT_ROLE = 'doctor'

export const roleMenus = {
  patient: [
    { title: '首页', path: '/home', icon: 'HomeFilled' },
    { title: 'AI 问诊', path: '/consultation', icon: 'ChatDotRound' },
    { title: '会诊中心', path: '/mdt-center', icon: 'ChatLineSquare' },
    { title: '我的病例', path: '/my-cases', icon: 'FolderOpened' },
    { title: '我的报告', path: '/reports', icon: 'Document' },
    { title: '我的医生', path: '/my-doctors', icon: 'UserFilled' },
    { title: '个人中心', path: '/profile', icon: 'User' },
  ],
  doctor: [
    { title: '工作台', path: '/dashboard', icon: 'Odometer' },
    { title: '患者管理', path: '/patients', icon: 'UserFilled' },
    { title: 'AI 辅助会诊', path: '/mdt', icon: 'ChatLineSquare' },
    { title: '报告审核', path: '/report-review', icon: 'DocumentChecked' },
    { title: '会诊记录', path: '/mdt-records', icon: 'Tickets' },
    { title: '个人中心', path: '/profile', icon: 'User' },
  ],
  admin: [
    { title: '管理工作台', path: '/admin', icon: 'DataAnalysis' },
    { title: '支付订单', path: '/orders', icon: 'Tickets' },
    { title: '用户管理', path: '/users', icon: 'User' },
    { title: '专家管理', path: '/experts-admin', icon: 'Avatar' },
    { title: '角色与权限', path: '/permissions', icon: 'Lock' },
    { title: '审计日志', path: '/audit-logs', icon: 'Notebook' },
    { title: '系统设置', path: '/settings', icon: 'Setting' },
  ],
}

export function getRoleMenu(role) {
  return roleMenus[role] ?? roleMenus[DEFAULT_ROLE]
}

export function getRoleHome(role) {
  return ROLE_DEFINITIONS[role]?.home ?? ROLE_DEFINITIONS[DEFAULT_ROLE].home
}
