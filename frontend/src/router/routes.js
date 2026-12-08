import MainLayout from '@/layouts/MainLayout.vue'

const DashboardView = () => import('@/views/DashboardView.vue')
const PatientsView = () => import('@/views/doctor/PatientsView.vue')
const ReportReviewView = () => import('@/views/doctor/ReportReviewView.vue')
const MdtRecordsView = () => import('@/views/doctor/MdtRecordsView.vue')
const MdtView = () => import('@/views/doctor/MdtView.vue')
const ProfileView = () => import('@/views/ProfileView.vue')
const PatientHomeView = () => import('@/views/patient/PatientHomeView.vue')
const PatientCasesView = () => import('@/views/patient/PatientCasesView.vue')
const PatientReportsView = () => import('@/views/patient/PatientReportsView.vue')
const PatientConsultationView = () => import('@/views/patient/PatientConsultationView.vue')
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
    path: 'patients',
    name: 'patients',
    component: PatientsView,
    meta: {
      title: '患者管理',
      description: '管理患者基本资料、健康档案及历史诊疗记录。',
    },
  },
  {
    path: 'home',
    name: 'patient-home',
    component: PatientHomeView,
    meta: {
      title: '首页',
      description: '患者端健康概览、就诊动态与快捷服务入口。',
    },
  },
  {
    path: 'consultation',
    name: 'consultation',
    component: PatientConsultationView,
    meta: {
      title: 'AI 问诊',
      description: '多智能体协作的辅助问诊，支持症状描述与专科意见整合。',
    },
  },
  {
    path: 'my-cases',
    name: 'my-cases',
    component: PatientCasesView,
    meta: {
      title: '我的病例',
      description: '查看就诊记录、诊断结果与随访安排。',
    },
  },
  {
    path: 'reports',
    name: 'reports',
    component: PatientReportsView,
    meta: {
      title: '检查报告',
      description: '查看检验检查结果、AI 解读与医生审核意见。',
    },
  },
  {
    path: 'profile',
    name: 'profile',
    component: ProfileView,
    meta: {
      title: '个人中心',
      description: '查看并维护个人资料、账号状态与通知偏好。',
    },
  },
  // 保留备用：病例管理暂不进入医生端菜单，页面路由保留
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
    component: MdtView,
    meta: {
      title: 'AI 辅助会诊',
      description: '多人会诊室：医生实时讨论，后续接入 AI 分析意见。',
    },
  },
  {
    path: 'report-review',
    name: 'report-review',
    component: ReportReviewView,
    meta: {
      title: '报告审核',
      description: '复核检查报告与 AI 分析意见，完成审核签发。',
    },
  },
  // 保留备用：专家库暂不进入医生端菜单，页面路由保留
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
    component: MdtRecordsView,
    meta: {
      title: '会诊记录',
      description: '历史会诊过程、智能体意见与医生确认结果追溯。',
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
