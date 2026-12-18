# MedBuddy 前端业务盘点

> 分析对象：`frontend/` 当前代码（Vue 3 + Pinia + Element Plus，Mock 数据）。
> 分析方式：逐页阅读 `views`、`components`、`router`、`stores`、`mock`，不修改任何前端代码。
> 分析日期：2026-12-12。
> 说明：本文把“页面已存在但数据完全静态”的功能标记为**静态演示**；把“有 Pinia Store 或可写交互”的功能标记为**可交互 Mock**；把“菜单/客服提到但代码不存在”的功能标记为**未实现**。

---

## 1. 角色、认证与路由

### 1.1 三个角色

| 角色 key | 展示名称 | 默认首页 | 菜单数量 |
|---|---|---|---|
| `patient` | 患者端 | `/home` | 7 |
| `doctor` | 医生/专家端 | `/dashboard` | 6 |
| `admin` | 系统管理员端 | `/admin` | 6 |

角色与菜单唯一配置来源：`src/config/roleMenus.js`。

### 1.2 认证流程

实现位置：`src/stores/auth.js`、`src/views/auth/*`、`src/router/index.js`。

- 演示账号：
  - 患者：`13800002048 / 123456`（张明远，P20260001）
  - 医生：`wang.doctor / 123456`（王医生，D01）
  - 管理员：`admin / Admin@123456`
- 患者可自助注册，注册后生成：
  - `A` 开头账号；
  - `P2026xxxx` 患者 ID；
  - 空患者档案（无病例、报告、会诊）。
- 验证码固定为 `123456`，仅前端校验。
- 密码找回只允许患者/医生，管理员被禁止自助找回。
- 会话、账号、患者档案分别写入：
  - `medbuddy:auth-session`
  - `medbuddy:auth-accounts`
  - `medbuddy:patient-profiles`
- 路由守卫只做角色级限制；具体记录归属由页面或 Store 查询条件控制。
- 当前没有真实 Token、刷新令牌、后端 RBAC、登录失败锁定、MFA。

### 1.3 路由清单

| 路径 | 角色 | 页面 | 业务备注 |
|---|---|---|---|
| `/login` `/register` `/forgot-password` | 公共 | 认证页 | 注册仅患者 |
| `/dashboard` | doctor | 医生工作台 | 全静态看板 |
| `/patients` | doctor | 患者管理 | 医患关系、患者详情 |
| `/mdt` | doctor | AI 辅助会诊 | 医生 MDT 会诊室 |
| `/report-review` | doctor | 报告审核 | 统一 AI/MDT 报告审核 |
| `/mdt-records` | doctor | 会诊记录 | 独立静态历史记录 |
| `/profile` | patient/doctor | 个人中心 | 按角色渲染两套组件 |
| `/home` | patient | 患者首页 | 静态概览 + 患者档案 |
| `/consultation` | patient | AI 问诊 | 会话 + 报告草稿 |
| `/mdt-center` | patient | 会诊中心 | 邀请/待参加/历史 |
| `/mdt-room/:taskId` | patient | 患者会诊室 | 视频 Mock + 交流 + 补充资料 |
| `/my-cases` | patient | 我的病例 | 静态病例记录 |
| `/reports` | patient | 我的报告 | 统一报告，仅已发布可读 |
| `/my-doctors` | patient | 我的医生 | 医患关系申请/邀请 |
| `/admin` | admin | 管理工作台 | 静态概览 |
| `/users` | admin | 用户管理 | 本地数组 CRUD |
| `/experts-admin` | admin | 专家管理 | 入驻申请审核 |
| `/permissions` | admin | 角色与权限 | 本地权限矩阵 |
| `/audit-logs` | admin | 审计日志 | 静态只读日志 |
| `/settings` | admin | 系统设置 | 本地表单 |
| `/cases`、`/experts` | doctor | 占位页 | 未进入菜单 |
| `/:pathMatch(.*)*` | 登录后 | 404 | — |

---

## 2. 患者端

### 2.1 登录 / 注册 / 找回密码

- 登录：手机号/账号 + 密码，按角色进入首页。
- 注册：手机号 + 验证码 + 密码；自动创建患者档案并登录。
- 找回密码：手机号 + 验证码 + 新密码；只修改本地账号数组。
- 没有邮箱登录、微信/第三方登录、真实短信。

### 2.2 首页 `/home`

组件：`views/patient/PatientHomeView.vue`  
数据：`mock/patient/overview.js` + `mock/patient/patientData.js` + 当前患者档案。

页面能力：

- 问候语、当前日期；
- 健康状态标签与说明；
- 最近就诊、待复诊、未读报告、用药提醒 4 个统计卡；
- 健康提示；
- 就诊动态列表；
- 快捷入口：AI 问诊、我的病例、我的报告；
- 演示数据标识。

数据来源与限制：

- 仅预置患者 P20260001 有完整首页数据；
- `getPatientHomeData()` 对其他患者返回 `null`；
- “未读报告”“待复诊”“用药提醒”来自静态 Mock，不与报告 Store 或病例数据联动；
- 无真实通知中心、用药计划、复诊预约。

### 2.3 个人中心 / 健康档案 `/profile`

组件：`views/patient/PatientProfileView.vue`、`PatientProfileEditDialog.vue`、`EmergencyContactEditDialog.vue`。  
数据：`mock/patient/profile.js` + `stores/auth.js` 中的患者档案。

页面能力：

- 查看姓名、患者编号、性别、年龄、手机号（脱敏）、身份证（脱敏）、地址；
- 健康档案：
  - 血型、身高、体重；
  - 过敏史；
  - 慢性病；
  - 既往病史；
  - 手术史；
- 紧急联系人；
- 通知偏好：
  - 消息提醒、报告提醒、随访提醒；
- 隐私设置：
  - 是否共享病历、是否允许科研使用；
- 主题切换（深色/浅色）；
- 编辑资料、编辑紧急联系人；
- 修改密码弹窗（仅校验，不写账号、不真实生效）。

限制：

- 没有独立“健康档案”路由；
- 编辑后写入 Pinia + localStorage，但只维护当前登录患者；
- 身份证、手机号没有真实加密/脱敏服务；
- 隐私开关仅存本地，不影响任何查询。

### 2.4 AI 问诊 `/consultation`

组件：`views/patient/PatientConsultationView.vue`  
数据：`mock/patient/consultation.js`、`utils/attachments.js`、`stores/reports.js`。

页面能力：

- 快捷症状按钮；
- 文字输入、附件选择/图片预览；
- 发送后按固定脚本模拟：
  1. 会诊协调智能体（主智能体）先回复“理解问题 + 调度专科”；
  2. 专科智能体逐个回复；
  3. 主智能体生成“阶段性小结”；
- 可回复/追问 AI 消息（通过再次发送消息触发脚本，不是上下文理解）；
- 结束问诊需二次确认；
- 结束后：
  - 取最后一条主智能体“阶段性小结”作为摘要；
  - 取最多 3 条专科智能体消息作为建议；
  - 创建统一 `ai_consultation` 报告，状态 `pending_review`；
  - 跳转 `/reports`。

限制（重要）：

- 没有“问诊记录”实体：消息只存在当前页面内存，刷新即丢失；
- 没有问诊记录 ID；
- 报告 `sourceId` 是 `CONSULT-<时间戳>`，无法反查原始对话；
- 附件只保存在内存，报告不包含附件；
- AI 输出由关键词脚本决定，不是真实模型；
- 医生端不会看到问诊对话，只能审核报告草稿；
- 没有独立“问诊历史”页面，历史只能通过报告间接体现。

### 2.5 我的病例 `/my-cases`

组件：`views/patient/PatientCasesView.vue`、`CaseDetailDrawer.vue`。  
数据：`mock/patient/cases.js`，通过 `getPatientCaseList()` 按 patientId 过滤。

页面能力：

- 病例统计：总数、待复诊、随访中、已结案；
- 搜索：诊断、科室、医生；
- 筛选：病例状态、就诊类型；
- 病例列表；
- 详情抽屉：
  - 就诊日期、科室、接诊医生、类型、状态；
  - 主要症状；
  - 诊断结果；
  - 治疗建议；
  - 用药清单（名称、剂量、频次）；
  - 随访记录（日期、科室、说明）。

限制：

- 全部为静态数据；
- 只预置 P20260001 的病例；
- 病例与 AI 问诊、MDT 会诊之间没有 ID 关联；
- 没有新增/编辑病例入口；
- 没有附件、检查报告、生命体征。

### 2.6 我的医生 `/my-doctors`

组件：`views/patient/PatientDoctorsView.vue`、`DoctorCard.vue`、`DoctorProfileDrawer.vue`。  
数据：`mock/patient/doctors.js`、`stores/doctorRelations.js`。

页面能力：

- 四个 Tab：
  - 我的医生；
  - 查找医生；
  - 我的申请；
  - 医生邀请。
- 医生目录按科室筛选、按姓名/编号搜索；
- 查看医生详情：姓名、职称、科室、医院、擅长、年限、简介；
- 患者向医生发起关联申请；
- 撤销自己的待处理申请；
- 接受/拒绝医生邀请；
- 显示申请/邀请状态：待审核、已接受、已拒绝、已撤销。

数据规则：

- 医患关系唯一类型：`doctorRelations`；
- 状态：`pending / accepted / rejected / cancelled`；
- `initiator` 区分 `patient` / `doctor`；
- 同一患者与医生只保留一条有效待处理/已接受关系（Store 会复用最新记录）。

限制：

- 关系数据只在内存，刷新恢复种子；
- 没有聊天/电话/预约入口；
- 医生目录与医生账号、专家申请没有统一 ID 映射。

### 2.7 会诊中心 `/mdt-center`

组件：`views/patient/PatientMdtCenterView.vue`。  
数据：`stores/mdt.js` 任务、`stores/reports.js` 报告。

页面能力：

- 三个 Tab：
  - 会诊邀请：`participation=invited` 且 `taskStatus=scheduled`；
  - 待参加会诊：状态 `scheduled/in_progress` 且参与状态 `accepted/joined`；
  - 我的会诊：任务状态 `completed/cancelled`。
- 接受邀请：`invited → accepted`，切到待参加；
- 拒绝邀请：必须填写原因，`invited → declined`，任务保留；
- 查看详情抽屉；
- 进入会诊室：`accepted → joined`，跳转 `/mdt-room/:taskId`；
- 历史会诊展示任务状态、参与状态、报告状态；
- 只有统一报告 Store 中 `published` 才显示“查看会诊报告”；
- 点击报告跳转 `/reports?reportId=...`；
- 未发布显示“报告审核中/待签发/暂无已签发报告”。

限制：

- 任务数据以共享 Store 为准，但 Store 种子同时来自医生端和患者端两套 Mock；
- 视频会诊为模拟；
- 报告 `reportId` 缺失时不会回退旧 Mock 正文。

### 2.8 患者 MDT 会诊室 `/mdt-room/:taskId`

组件：`views/patient/PatientMdtRoomView.vue`。  
数据：`stores/mdt.js`、`stores/reports.js`（报告不在此页展示）。

进入条件：

- 当前登录患者的 `patientId` 与任务 `patientId` 一致；
- 参与状态必须是 `accepted` 或 `joined`；
- 任务未取消、未完成。

页面能力：

- 三栏：
  - 左：会诊主题、原因、时间、主诊医生、参与医生、任务状态、本人参与状态；
  - 中：医生视频占位、患者本人占位、麦克风/摄像头/退出控制；
  - 右：公开交流消息、发送文字消息、补充资料。
- 进入时 `accepted → joined`；
- 退出只把 `joined → accepted`，不结束 MDT；
- 补充资料：
  - 症状描述；
  - 病情变化；
  - 模拟选择附件（仅文件名）；
  - 提交到共享 Store。
- 任务结束后显示“会诊已结束”，禁止发送与音视频控制。

限制：

- 非真实 WebRTC/麦克风/摄像头；
- 交流消息只在内存；
- 补充资料附件不真正上传；
- 医生“在线”状态没有真实检测。

### 2.9 我的报告 `/reports`

组件：`views/patient/PatientReportsView.vue`、`ReportDetailDrawer.vue`。  
数据：`stores/reports.js` 患者安全查询接口。

页面能力：

- 统计：报告总数、已发布、处理中；
- 按报告编号/标题检索；
- 按报告类型筛选：AI 问诊 / MDT 会诊；
- 按状态筛选：
  - 报告审核中 `pending_review`；
  - 医生正在审核 `reviewing`；
  - 报告正在修改 `returned`；
  - 审核通过待签发 `approved`；
  - 已发布 `published`；
- 只有 `published` 显示“查看报告”；
- 已发布详情展示：
  - 标题、类型、版本、签发时间、签发医生；
  - 摘要、结构化章节、建议、结论、随访计划；
- 未发布只显示状态和安全提示，不显示正文；
- 支持 `/reports?reportId=...` 直达，但服务端式参数校验在前端 Store 内完成；
- 不展示审核意见、退回原因、内部历史、AI 推理。

---

## 3. 医生端

### 3.1 医生工作台 `/dashboard`

组件：`views/DashboardView.vue`。  
数据：组件内硬编码静态数组。

页面能力：

- 病例总数、待处理会诊、待审核报告、今日新增病例；
- 待办列表（会诊邀请、报告审核、病例随访、意见冲突）；
- 会诊记录简表；
- 演示操作提示。

限制：

- 全部静态，不与 MDT Store、报告 Store、患者关系联动；
- 待办点击不会跳转；
- 没有真实统计接口。

### 3.2 患者管理 `/patients`

组件：`views/doctor/PatientsView.vue`、`PatientDetailDrawer.vue`。  
数据：`mock/doctor/patients.js`、`stores/doctorRelations.js`。

页面能力：

- 三个 Tab：
  - 我的患者：已接受关系的患者；
  - 查找患者：全部患者目录；
  - 关联申请：收到的患者申请 + 发出的医生邀请。
- 统计：我的患者、正常、重点关注、待随访；
- 搜索姓名/患者编号；
- 按患者状态筛选；
- 邀请患者建立关联（填写留言）；
- 接受/拒绝患者申请；
- 撤销发出的邀请；
- 查看患者详情：
  - 基本资料；
  - 过敏、慢病、病史；
  - 当前症状；
  - 病例摘要；
  - MDT 记录摘要。

限制：

- 患者目录是独立静态 Mock，与管理员用户、认证账号没有映射；
- 患者状态（正常/重点关注/待随访）是医生端静态字段；
- 关系数据不持久化；
- 医生只能看到 `currentDoctorId = D01` 的数据，没有真实登录医生切换；
- 没有新增患者、编辑患者、删除患者能力。

### 3.3 AI 辅助会诊 / MDT 会诊室 `/mdt`

组件：`views/doctor/MdtView.vue` 及多个抽屉/聊天组件。  
数据：`mock/doctor/mdtRooms.js`、`mdtWorkflow.js`、`mdtAi.js`、`mdtFinalOpinions.js`、`stores/mdt.js`、`stores/reports.js`。

页面能力：

- 任务下拉切换；
- 发起会诊：
  - 选择患者；
  - 主题、目的、病情摘要；
  - 会诊时间；
  - 给患者的邀请留言；
  - 邀请医生；
  - 创建共享任务 + 本地任务 + 患者邀请。
- 三栏布局：
  - 左：医生讨论聊天；
  - 中：模拟视频；
  - 右：患者信息、会诊目的/主诉、AI 协作面板、专科智能体、参与医生。
- 阶段流程（5 阶段）：
  1. 病例整理与任务分配；
  2. 专科独立分析；
  3. 多方讨论与互动；
  4. 阶段性总结；
  5. 综合意见与医生确认。
- 医生消息：发送文字/附件、回复某条消息、AI 追问预设回复。
- 模拟 AI 动作：
  - 启动病例整理/调度；
  - 汇总专科意见；
  - 标记分歧；
  - 生成阶段性总结；
  - 发起专科补充分析；
  - 完成调度；
  - 生成最终综合意见。
- 阶段性总结：
  - 模板生成；
  - 多版本；
  - 医生确认后进入最终意见阶段。
- 最终综合意见：
  - 模板生成；
  - AI 原始版本与医生审核版本并存；
  - 医生编辑、保存审核版本、确认锁定；
  - 确认后才能归档。
- 患者沟通抽屉：
  - 患者公开消息；
  - 医生公开回复；
  - 患者补充资料（症状、变化、附件名）。
- 结束会诊：
  - 二次确认；
  - 自动生成统一 MDT 报告草稿；
  - 报告失败则任务不结束，可重试；
  - 成功后任务 `completed`。
- 归档：
  - 必须已完成且最终意见已确认；
  - 状态 `已归档`，只读；
  - 记录归档人、时间、版本。
- 视频区域：
  - 麦克风/摄像头/屏幕共享/结束视频均为 Mock；
  - 明确标注模拟。

数据双轨（重要）：

- `roomList` 是页面本地任务对象，保存 `messages/stage/summaries/dispatches/finalOpinions`；
- `stores/mdt.js` 是共享任务/参与状态/公开消息/补充资料；
- 两者通过 taskId、医生参与状态、公开消息和报告生成逻辑同步；
- 新建任务会写入共享 Store，但页面仍以本地任务对象为主；
- 页面刷新后本地消息、阶段、总结、最终意见丢失，只保留种子任务和报告。

### 3.4 报告审核 `/report-review`

组件：`views/doctor/ReportReviewView.vue`、`ReportDetailDrawer.vue`。  
数据：`stores/reports.js`。

页面能力：

- 两个 Tab：AI 问诊报告、MDT 会诊报告；
- 统计：待审核、审核中、待签发、已发布；
- 搜索报告编号/标题/患者；
- 状态筛选：全部、待审核、审核中、已通过待签发、已退回、已发布；
- 列表字段：报告编号、标题、患者、来源、负责审核医生、更新时间、状态、操作；
- 只显示：
  - 当前医生负责的报告；
  - 未认领的公共待审核报告；
- 公共报告可认领；
- 详情抽屉：
  - 基本信息；
  - 报告内容（摘要、章节、建议、结论、随访）；
  - 版本历史；
  - 审核意见；
  - 按状态显示操作。
- 审核流程：
  - 开始审核 `pending_review → reviewing`；
  - 编辑正文（版本 +1）；
  - 审核通过 `reviewing → approved`；
  - 退回 `reviewing → returned`，必须填原因；
  - 重新提交 `returned → pending_review`；
  - 签发 `approved → published`；
  - 已发布只读。

限制：

- 报告审核页面不展示原始 AI 对话或 MDT 全过程，只展示统一报告；
- 医生端完整查询与患者安全查询依赖前端 Store 约定；
- 没有审核超时、通知、电子签名。

### 3.5 会诊记录 `/mdt-records`

组件：`views/doctor/MdtRecordsView.vue`、`MdtRecordDetailDrawer.vue`。  
数据：`mock/doctor/records.js`（独立静态数据）。

页面能力：

- 统计：会诊总数、已完成、进行中；
- 搜索会诊编号/主题/患者；
- 状态筛选；
- 详情：
  - 患者资料；
  - 会诊主题/主诉；
  - 参与智能体；
  - 时间线；
  - 智能体意见及置信度；
  - 冲突与消解；
  - 综合建议；
  - 医生确认状态/意见/时间。

限制：

- 与当前 MDT Store、MdtView 任务不是同一数据源；
- 记录 ID 与 MDT 任务 ID 有交叉但内容独立；
- 无新增/编辑/归档操作；
- 与报告审核没有 reportId 关联。

### 3.6 医生个人中心 `/profile`

组件：`views/doctor/DoctorProfileView.vue`、`DoctorProfileEditDialog.vue`。  
数据：`mock/doctor/profile.js`。

页面能力：

- 查看姓名、职称、科室、工号、入职时间、账号状态；
- 联系方式、个人简介、擅长领域；
- 编辑资料（本地 reactive，不持久化）；
- 通知偏好；
- 主题切换；
- 修改密码（模拟）。

限制：

- 医生资料不来自认证账号/管理员医生目录；
- 没有执业资质、机构、排班、多点执业信息。

---

## 4. 管理员端

### 4.1 管理工作台 `/admin`

组件：`views/admin/AdminDashboardView.vue`。  
数据：`mock/admin/overview.js`（部分从 experts/auditLogs 派生）。

页面能力：

- 平台用户、待审核专家、医生总数、今日操作统计；
- 系统状态（平台服务、数据库、AI 服务）；
- 待审核专家列表；
- 最近审计日志。

限制：

- 统计数字大量硬编码；
- 系统状态为模拟；
- 没有真实监控、告警、任务管理。

### 4.2 用户管理 `/users`

组件：`views/admin/AdminUsersView.vue`、`UserDetailDrawer.vue`、`UserFormDialog.vue`。  
数据：`mock/admin/users.js`（页面本地数组）。

页面能力：

- 搜索姓名/编号/手机号；
- 按角色（患者/医生/管理员）筛选；
- 按状态（启用/禁用）筛选；
- 新增用户；
- 编辑用户：姓名、角色、手机号、邮箱；
- 启用/禁用用户；
- 查看详情；
- 分页。

限制：

- 只是页面本地数组，刷新丢失；
- 与认证账号 `A100x`、患者 `P2026xxxx`、医生 `D0x` 没有关联；
- 新增用户不会创建登录账号；
- 没有重置密码、角色权限绑定、批量操作。

### 4.3 专家管理 `/experts-admin`

组件：`views/admin/AdminExpertsView.vue`、`ExpertReviewDrawer.vue`。  
数据：`mock/admin/experts.js`。

页面能力：

- 搜索专家/机构/科室；
- 按状态筛选：待审核/已入驻/已驳回；
- 查看申请详情：职称、机构、科室、年限、擅长领域；
- 通过/驳回入驻申请；
- 记录审核时间。

限制：

- 静态本地数据；
- 专家申请与医生目录、认证医生账号没有关联；
- 没有资质附件、证书编号、审核意见。

### 4.4 角色与权限 `/permissions`

组件：`views/admin/AdminPermissionsView.vue`。  
数据：`mock/admin/permissions.js`。

页面能力：

- 角色：患者、医生/专家、管理员；
- 模块：患者档案、病例管理、AI 会诊、会诊报告、会诊记录、用户管理、专家管理、权限配置、审计日志、系统设置；
- 操作：查看、新增、编辑、删除、审核；
- 勾选/取消权限；
- 恢复默认；
- 保存（仅提示，不提交）。

限制：

- 权限矩阵只在前端内存；
- 不与路由守卫/按钮权限联动；
- 没有角色自定义、数据范围权限。

### 4.5 审计日志 `/audit-logs`

组件：`views/admin/AdminAuditLogsView.vue`、`AuditLogDetailDrawer.vue`。  
数据：`mock/admin/auditLogs.js`。

页面能力：

- 搜索操作人/对象/动作；
- 按模块、结果筛选；
- 分页；
- 查看详情：时间、操作人、角色、模块、对象、IP、结果。

限制：

- 日志全部静态；
- 没有真实操作留痕；
- 没有导出、时间范围、风险等级。

### 4.6 系统设置 `/settings`

组件：`views/admin/AdminSettingsView.vue`。  
数据：`mock/admin/settings.js`。

页面能力：

- 基础参数：平台名称、会诊超时、报告审核时限、维护模式；
- 通知配置：专家申请、报告超时、系统告警、每周摘要；
- 安全策略：登录失败锁定次数、密码有效期、强制 MFA；
- 保存/恢复默认（仅提示）。

限制：

- 仅本地内存；
- 配置不作用于实际业务；
- 没有配置版本、审计。

### 4.7 管理员端缺失功能

以下在需求描述中被提及，但当前代码/路由/菜单中不存在：

- 会诊任务管理；
- 医疗报告管理；
- 医生管理独立页面（只有用户管理里的医生角色 + 专家管理）；
- 患者管理独立页面（只有用户管理里的患者角色）；
- 科室/机构管理；
- 系统监控/模型配置/通知模板管理。

> 不能把这些缺失功能当作已经实现来设计数据库；可以在后端需求中列为待确认扩展。

---

## 5. 前端状态与 Mock 数据源

| Store / Mock | 主要用途 | 持久化 | 主要使用页面 |
|---|---|---|---|
| `stores/auth.js` | 登录、注册、会话、患者档案 | localStorage | 全部页面 |
| `stores/app.js` | 主题、侧边栏 | localStorage | 布局/个人中心 |
| `stores/role.js` | 角色菜单 | 否 | 侧边栏/个人中心 |
| `stores/doctorRelations.js` | 医患关系申请/邀请 | 否 | 患者我的医生、医生患者管理、报告默认审核人 |
| `stores/mdt.js` | MDT 任务、参与状态、公开消息、补充资料、报告生成 | 否 | 患者会诊中心/会诊室、医生 MDT |
| `stores/reports.js` | 统一报告、审核状态机、发布、历史 | localStorage `medbuddy:report-store-v2` | 医生报告审核、患者报告、MDT |
| `mock/patient/consultation.js` | 患者 AI 问诊脚本 | 静态 | 患者 AI 问诊 |
| `mock/doctor/mdtRooms.js` | 医生 MDT 任务/消息/医生 | 静态 | 医生 MDT |
| `mock/doctor/mdtAi.js` | 医生 AI 协作面板 | 静态 | 医生 MDT |
| `mock/doctor/mdtWorkflow.js` | 阶段总结模板/种子 | 静态 | 医生 MDT |
| `mock/doctor/mdtFinalOpinions.js` | 最终意见种子/模板 | 静态 | 医生 MDT |
| `mock/doctor/records.js` | 会诊记录 | 静态 | 医生会诊记录 |
| `mock/doctor/reports.js` | 历史 MDT 报告种子 | 静态 | 仅被统一报告种子迁移引用 |
| `mock/patient/reports.js` | 历史患者报告种子 | 静态 | 仅被统一报告种子迁移引用 |
| `mock/patient/mdtCenter.js` | 患者 MDT 任务种子/标签 | 静态 | 患者会诊中心/会诊室、MDT Store |
| `mock/patient/cases.js` | 患者病例 | 静态 | 患者我的病例 |
| `mock/patient/overview.js` | 患者首页 | 静态 | 患者首页 |
| `mock/patient/doctors.js` | 医生目录 | 静态 | 患者我的医生、医生 MDT |
| `mock/doctor/patients.js` | 医生患者目录 | 静态 | 医生患者管理/MDT/记录 |
| `mock/admin/*` | 管理员各页数据 | 静态/页面本地 | 管理端 |

### 5.1 关键数据流

- 登录：auth Store → 路由守卫 → 页面 `patientId`/`doctorId`。
- AI 问诊：页面消息（内存）→ `reportsStore.addConsultationReport()` → 统一报告。
- MDT：页面本地任务 + `mdtStore` 共享任务 → 完成时 `reportsStore.generateMdtReportDraft()` → 统一报告。
- 报告审核：医生页面 → `reportsStore` 状态机 → 患者安全查询。
- 医患关系：患者/医生页面 → `doctorRelations` Store → 医生患者列表/报告默认审核人。
- 管理员：各页面本地数组/静态 Mock，不进入业务 Store（权限/审计/设置均不生效）。

---

## 6. 前端已实现 / 半实现 / 未实现汇总

| 能力 | 状态 | 说明 |
|---|---|---|
| 登录/注册/找回密码 | 可交互 Mock | localStorage，无后端 |
| 患者健康档案编辑 | 可交互 Mock | 仅当前患者，localStorage |
| AI 问诊对话 | 可交互 Mock | 脚本驱动，内存会话 |
| AI 问诊历史 | 未实现 | 无 consultation 记录 |
| AI 问诊报告 | 可交互 Mock | 统一报告，pending_review |
| 患者病例 | 静态演示 | 只读 |
| 患者报告 | 可交互 | 统一 Store，published 权限 |
| 患者 MDT 邀请/接受/拒绝 | 可交互 | 共享 Store，内存 |
| 患者 MDT 会诊室 | 可交互 Mock | 视频 Mock、公开交流、补充资料 |
| 医患关系申请/邀请 | 可交互 | 内存 Store |
| 医生工作台 | 静态演示 | 不联动 |
| 医生患者管理 | 可交互 | 关系 Store + 静态患者目录 |
| 医生 MDT 会诊室 | 可交互 Mock | 页面本地工作流 + 共享参与状态 |
| 医生 AI 多智能体协作 | 静态/Mock | 模板与预设脚本 |
| 医生报告审核 | 可交互 | 统一 Store 状态机 |
| 医生会诊记录 | 静态演示 | 与 MDT Store 分离 |
| 管理员用户管理 | 本地可交互 | 不连认证 |
| 管理员专家审核 | 本地可交互 | 不连医生目录 |
| 管理员权限 | 本地可交互 | 不生效 |
| 管理员审计 | 静态 | 不真实记录 |
| 管理员系统设置 | 本地可交互 | 不生效 |
| 管理员 MDT/报告管理 | 未实现 | 无路由/页面 |
| 真实 WebRTC/音视频 | 未实现 | 仅 UI Mock |
| 真实文件上传 | 未实现 | 本地对象 URL/文件名 |
| 通知中心 | 未实现 | 仅偏好与静态未读数 |

---

## 7. 前端代码中明显的数据问题

1. **多套人员 ID**：账号 `A100x`、患者 `P2026xxxx`、医生 `D0x`、管理员用户 `U100x`、专家申请 `E-2026-xxx` 之间没有显式映射。
2. **多套 MDT 任务源**：`mdtRooms.js`、`patientMdtCenter.js`、`records.js`、`patients.js.mdtRecords` 各自保存会诊摘要。
3. **医生工作台静态**：统计和待办没有连接 MDT/报告 Store。
4. **会诊记录与 MDT 任务分离**：同一业务存在两个历史列表。
5. **报告种子迁移遗留**：统一报告从旧 Mock 生成；旧 Mock 文件仍作为种子依赖。
6. **患者首页未读报告/复诊**：静态数字与统一报告/病例无关联。
7. **通知偏好无实际通知**：设置项不影响任何消息。
8. **管理员数据与业务账号脱节**：用户管理、专家管理、医生目录、认证账号互不映射。
9. **文件附件只在浏览器临时存在**：刷新后 URL/内容不可用。
10. **报告与原始问诊/MDT 过程关联不完整**：AI 报告仅有生成的时间戳 sourceId；MDT 报告已通过 taskId 关联，但历史报告存在无对应任务的情况。
