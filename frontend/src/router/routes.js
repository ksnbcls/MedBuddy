import MainLayout from '@/layouts/MainLayout.vue'

const LoginView = () => import('@/views/auth/LoginView.vue')
const RegisterView = () => import('@/views/auth/RegisterView.vue')
const ForgotPasswordView = () => import('@/views/auth/ForgotPasswordView.vue')
const MobileAttachmentUploadView = () =>
  import('@/views/patient/MobileAttachmentUploadView.vue')

const DashboardView = () => import('@/views/DashboardView.vue')
const PatientsView = () => import('@/views/doctor/PatientsView.vue')
const ReportReviewView = () => import('@/views/doctor/ReportReviewView.vue')
const MdtRecordsView = () => import('@/views/doctor/MdtRecordsView.vue')
const MdtView = () => import('@/views/doctor/MdtView.vue')
const ProfileView = () => import('@/views/ProfileView.vue')
const PatientHomeView = () => import('@/views/patient/PatientHomeView.vue')
const PatientTreatmentView = () => import('@/views/patient/PatientTreatmentView.vue')
const PatientReportsView = () => import('@/views/patient/PatientReportsView.vue')
const PatientConsultationView = () => import('@/views/patient/PatientConsultationView.vue')
const PatientMdtRoomView = () => import('@/views/patient/PatientMdtRoomView.vue')
const PatientDoctorsView = () => import('@/views/patient/PatientDoctorsView.vue')
const AdminDashboardView = () => import('@/views/admin/AdminDashboardView.vue')
const AdminOrdersView = () => import('@/views/admin/AdminOrdersView.vue')
const AdminUsersView = () => import('@/views/admin/AdminUsersView.vue')
const AdminExpertsView = () => import('@/views/admin/AdminExpertsView.vue')
const AdminPermissionsView = () => import('@/views/admin/AdminPermissionsView.vue')
const AdminAuditLogsView = () => import('@/views/admin/AdminAuditLogsView.vue')
const AdminSettingsView = () => import('@/views/admin/AdminSettingsView.vue')
const PlaceholderView = () => import('@/views/PlaceholderView.vue')
const NotFoundView = () => import('@/views/NotFoundView.vue')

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
    path: 'mdt-center',
    redirect: (to) => ({
      name: 'my-treatment',
      query: { ...to.query, tab: 'mdt' },
    }),
  },
  {
    path: 'my-treatment',
    name: 'my-treatment',
    component: PatientTreatmentView,
    meta: {
      title: '我的诊疗',
      description: '查看问诊记录、会诊邀请与历史会诊。',
    },
  },
  {
    path: 'mdt-room/:taskId',
    name: 'patient-mdt-room',
    component: PatientMdtRoomView,
    meta: {
      title: '会诊室',
      description: '参与多学科视频会诊，查看会诊信息并与医生交流。',
    },
  },
  {
    path: 'my-cases',
    redirect: { name: 'my-treatment' },
  },
  {
    path: 'reports',
    name: 'reports',
    component: PatientReportsView,
    meta: {
      title: '我的报告',
      description: '查看自己的 AI 问诊报告与多学科会诊报告。',
    },
  },
  {
    path: 'my-doctors',
    name: 'my-doctors',
    component: PatientDoctorsView,
    meta: {
      title: '我的医生',
      description: '管理已关联医生，查找医生并处理关联申请与邀请。',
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
      description: '统一审核 AI 问诊报告与 MDT 会诊报告，完成签发发布。',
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
    component: AdminDashboardView,
    meta: {
      title: '管理工作台',
      description: '平台运行概览、待办事项与系统状态。',
    },
  },
  {
    path: 'orders',
    name: 'orders',
    component: AdminOrdersView,
    meta: {
      title: '支付订单',
      description: '查看 AI 问诊报告与 MDT 会诊报告支付订单及金额快照。',
    },
  },
  {
    path: 'users',
    name: 'users',
    component: AdminUsersView,
    meta: {
      title: '用户管理',
      description: '平台用户账号、角色与状态管理。',
    },
  },
  {
    path: 'experts-admin',
    name: 'experts-admin',
    component: AdminExpertsView,
    meta: {
      title: '专家管理',
      description: '专家入驻审核与资质维护。',
    },
  },
  {
    path: 'permissions',
    name: 'permissions',
    component: AdminPermissionsView,
    meta: {
      title: '角色与权限',
      description: '角色权限矩阵与授权范围配置。',
    },
  },
  {
    path: 'audit-logs',
    name: 'audit-logs',
    component: AdminAuditLogsView,
    meta: {
      title: '审计日志',
      description: '关键操作留痕与追溯查询。',
    },
  },
  {
    path: 'settings',
    name: 'settings',
    component: AdminSettingsView,
    meta: {
      title: '系统设置',
      description: '平台参数、通知与安全策略配置。',
    },
  },
]

const ROUTE_ROLES = {
  dashboard: ['doctor'],
  patients: ['doctor'],
  mdt: ['doctor'],
  'report-review': ['doctor'],
  'mdt-records': ['doctor'],
  cases: ['doctor'],
  experts: ['doctor'],
  home: ['patient'],
  consultation: ['patient'],
  'my-treatment': ['patient'],
  'mdt-room/:taskId': ['patient'],
  reports: ['patient'],
  'my-doctors': ['patient'],
  profile: ['patient', 'doctor'],
  admin: ['admin'],
  orders: ['admin'],
  users: ['admin'],
  'experts-admin': ['admin'],
  permissions: ['admin'],
  'audit-logs': ['admin'],
  settings: ['admin'],
}

moduleRoutes.forEach((route) => {
  route.meta = { ...route.meta, roles: ROUTE_ROLES[route.path] ?? [] }
})

export const routes = [
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: { title: '登录', public: true },
  },
  {
    path: '/register',
    name: 'register',
    component: RegisterView,
    meta: { title: '注册', public: true },
  },
  {
    path: '/forgot-password',
    name: 'forgot-password',
    component: ForgotPasswordView,
    meta: { title: '找回密码', public: true },
  },
  {
    path: '/mobile-attachment-upload',
    name: 'mobile-attachment-upload',
    component: MobileAttachmentUploadView,
    meta: {
      title: '上传附件',
      public: true,
      allowAuthenticatedPublic: true,
    },
  },
  {
    path: '/',
    component: MainLayout,
    redirect: '/dashboard',
    meta: { requiresAuth: true },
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
