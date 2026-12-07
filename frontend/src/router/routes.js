import MainLayout from '@/layouts/MainLayout.vue'

const DashboardView = () => import('@/views/DashboardView.vue')
const PlaceholderView = () => import('@/views/PlaceholderView.vue')
const NotFoundView = () => import('@/views/NotFoundView.vue')

/**
 * 菜单对应的页面路由。
 * 除医生/专家工作台外，其余模块本阶段统一渲染 PlaceholderView。
 */
export const moduleRoutes = [
  {
    path: 'dashboard',
    name: 'dashboard',
    component: DashboardView,
    meta: { title: '工作台', description: '医生/专家工作台' },
  },
  {
    path: 'home',
    name: 'patient-home',
    component: PlaceholderView,
    meta: {
      title: '首页',
      description: '患者端的健康概览、快捷入口与随访提醒将在这里呈现。',
    },
  },
  {
    path: 'consultation',
    name: 'consultation',
    component: PlaceholderView,
    meta: {
      title: 'AI 问诊',
      description: '多轮对话式 AI 问诊，后续接入症状采集与多智能体问诊流程。',
    },
  },
  {
    path: 'my-cases',
    name: 'my-cases',
    component: PlaceholderView,
    meta: {
      title: '我的病例',
      description: '患者本人病例的列表、详情与随访记录。',
    },
  },
  {
    path: 'reports',
    name: 'reports',
    component: PlaceholderView,
    meta: {
      title: '检查报告',
      description: '检验检查报告的列表展示与关键指标解读。',
    },
  },
  {
    path: 'profile',
    name: 'profile',
    component: PlaceholderView,
    meta: {
      title: '个人中心',
      description: '账号资料、安全设置与通知偏好管理。',
    },
  },
  {
    path: 'cases',
    name: 'cases',
    component: PlaceholderView,
    meta: {
      title: '病例管理',
      description: '病例检索、结构化字段维护与病程时间线管理。',
    },
  },
  {
    path: 'mdt',
    name: 'mdt',
    component: PlaceholderView,
    meta: {
      title: 'AI 会诊',
      description: '多学科会诊任务创建、专家意见汇总与意见冲突消解。',
    },
  },
  {
    path: 'report-review',
    name: 'report-review',
    component: PlaceholderView,
    meta: {
      title: '报告审核',
      description: '待审核报告的复核、批注与签发流程。',
    },
  },
  {
    path: 'experts',
    name: 'experts',
    component: PlaceholderView,
    meta: {
      title: '专家库',
      description: '跨机构专家档案与协作状态维护。',
    },
  },
  {
    path: 'mdt-records',
    name: 'mdt-records',
    component: PlaceholderView,
    meta: {
      title: '会诊记录',
      description: '历史会诊过程、结论与诊断依据追溯。',
    },
  },
  {
    path: 'admin',
    name: 'admin',
    component: PlaceholderView,
    meta: {
      title: '管理总览',
      description: '平台运行概览与关键指标，后续接入真实统计数据。',
    },
  },
  {
    path: 'users',
    name: 'users',
    component: PlaceholderView,
    meta: {
      title: '用户管理',
      description: '平台用户账号、角色与状态管理。',
    },
  },
  {
    path: 'experts-admin',
    name: 'experts-admin',
    component: PlaceholderView,
    meta: {
      title: '专家管理',
      description: '专家入驻审核、资质与擅长领域维护。',
    },
  },
  {
    path: 'organizations',
    name: 'organizations',
    component: PlaceholderView,
    meta: {
      title: '机构管理',
      description: '医疗机构信息与跨机构协同关系管理。',
    },
  },
  {
    path: 'permissions',
    name: 'permissions',
    component: PlaceholderView,
    meta: {
      title: '权限管理',
      description: '角色权限矩阵与授权范围配置。',
    },
  },
  {
    path: 'audit-logs',
    name: 'audit-logs',
    component: PlaceholderView,
    meta: {
      title: '审计日志',
      description: '关键操作留痕与追溯查询。',
    },
  },
  {
    path: 'settings',
    name: 'settings',
    component: PlaceholderView,
    meta: {
      title: '系统设置',
      description: '平台参数、通知与基础配置。',
    },
  },
]

export const routes = [
  {
    path: '/',
    component: MainLayout,
    redirect: '/dashboard',
    children: [
      ...moduleRoutes,
      {
        path: ':pathMatch(.*)*',
        name: 'not-found',
        component: NotFoundView,
        meta: { title: '页面不存在' },
      },
    ],
  },
]
