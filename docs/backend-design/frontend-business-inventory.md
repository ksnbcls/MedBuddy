# MedBuddy 前端业务盘点

> 更新时间：2026-12-19  
> 依据：当前 `frontend/` 源码，包括 `views`、`components`、`router`、`stores`、`mock`。  
> 当前阶段：医生端、患者端、管理员端的 Mock 业务闭环已基本完成；未接入真实后端、支付、AI 或视频服务。  
> 说明：本文只描述前端现状。当前数据库已通过 V002 增量迁移达到 27 张表，已包含报告审核任务、支付订单、MDT 收费/AI 协作和 ASR 字段。

---

## 1. 角色、认证与路由

### 1.1 角色与菜单

| 角色 key | 展示名称 | 默认首页 | 菜单数量 |
|---|---|---|---:|
| `patient` | 患者端 | `/home` | 7 |
| `doctor` | 医生/专家端 | `/dashboard` | 6 |
| `admin` | 系统管理员端 | `/admin` | 7 |

菜单来源：`src/config/roleMenus.js`。

管理员端菜单当前包含：

1. 管理工作台
2. 支付订单
3. 用户管理
4. 专家管理
5. 角色与权限
6. 审计日志
7. 系统设置

### 1.2 认证流程

实现位置：`stores/auth.js`、`views/auth/*`、`router/index.js`。

- 演示账号：
  - 患者：`13800002048 / 123456`（张明远，`P20260001`）
  - 医生：`wang.doctor / 123456`（王医生，`D01`）
  - 管理员：`admin / Admin@123456`
- 患者可自助注册，自动生成账号与患者档案。
- 验证码固定为 `123456`，仅前端校验。
- 会话、账号、患者档案分别写入：
  - `medbuddy:auth-session`
  - `medbuddy:auth-accounts`
  - `medbuddy:patient-profiles`
- 路由守卫只做角色级限制；具体记录归属由页面和 Store 条件控制。
- 当前没有真实 Token、刷新令牌、后端 RBAC、登录失败锁定和 MFA。

### 1.3 路由清单

| 路径 | 角色 | 页面 | 当前业务备注 |
|---|---|---|---|
| `/login` `/register` `/forgot-password` | 公共 | 认证页 | 注册仅患者 |
| `/dashboard` | doctor | 医生工作台 | 仍为静态看板 |
| `/patients` | doctor | 患者管理 | 医患关联申请、接受/拒绝、患者详情 |
| `/mdt` | doctor | AI 辅助会诊 | 医生 MDT 会诊室、收费方案、AI 协作工作区 |
| `/report-review` | doctor | 报告审核 | AI 审核任务流；MDT 报告仅历史查看 |
| `/mdt-records` | doctor | 会诊记录 | 会诊纪要与完整原始对话，排除待开始会诊 |
| `/profile` | patient/doctor | 个人中心 | 按角色渲染两套组件 |
| `/home` | patient | 患者首页 | 静态概览 + 患者档案 |
| `/consultation` | patient | AI 问诊 | 会话、附件、结束生成报告 |
| `/mdt-center` | patient | 会诊中心 | 收费确认、邀请/待参加/历史、报告支付状态 |
| `/mdt-room/:taskId` | patient | 患者会诊室 | 视频 Mock、交流、补充资料、收费确认拦截 |
| `/my-cases` | patient | 我的病例 | 静态病例记录 |
| `/reports` | patient | 我的报告 | 审核医生选择、支付、报告解锁 |
| `/my-doctors` | patient | 我的医生 | 医患关系申请/邀请 |
| `/admin` | admin | 管理工作台 | 静态概览 |
| `/orders` | admin | 支付订单 | 订单列表、筛选、详情、模拟退款/关闭 |
| `/users` | admin | 用户管理 | 本地数组 CRUD |
| `/experts-admin` | admin | 专家管理 | 入驻申请审核 |
| `/permissions` | admin | 角色与权限 | 本地权限矩阵 |
| `/audit-logs` | admin | 审计日志 | 动态审计 Store + 初始静态日志 |
| `/settings` | admin | 系统设置 | AI 报告定价、基础参数、通知、安全策略 |
| `/cases`、`/experts` | doctor | 占位页 | 未进入菜单 |
| `/:pathMatch(.*)*` | 登录后 | 404 | — |

---

## 2. 患者端

### 2.1 AI 问诊 `/consultation`

组件：`views/patient/PatientConsultationView.vue`  
数据：`mock/patient/consultation.js`、`utils/attachments.js`、`stores/reports.js`。

当前能力：

- 快捷症状、文字输入、图片/附件选择；
- 脚本模拟：主智能体调度 → 专科智能体回复 → 主智能体阶段性小结；
- 支持追问；AI 回复仍是关键词脚本，不保留上下文；
- 结束问诊后：
  - 取最后一条阶段性小结作为摘要；
  - 取专科智能体意见作为建议；
  - 根据首个专科智能体的 `role` 推导报告推荐科室；
  - 生成统一 AI 报告，状态 `pending_review`；
  - 跳转到 `/reports?reportId=...&selectReviewer=1`，自动打开审核医生选择。

限制：

- 仍没有前端 `AIConsultation` 主记录，问诊消息只在页面内存；
- 报告 `sourceId` 是 `CONSULT-<时间戳>`，不能反查原始对话；
- 附件仍只存在于内存；
- AI 输出仍是模拟脚本；
- 报告已生成后，患者可通过审核医生选择流程继续。

### 2.2 我的医生 `/my-doctors`

组件：`views/patient/PatientDoctorsView.vue`、`DoctorCard.vue`、`DoctorProfileDrawer.vue`。  
数据：`mock/patient/doctors.js`、`stores/doctorRelations.js`。

当前能力：

- TAB：我的医生、查找医生、我的申请、医生邀请；
- 按科室筛选、按姓名/编号搜索；
- 查看医生资料；
- 患者申请添加医生、撤销未处理申请；
- 接受/拒绝医生邀请；
- 医生接受患者关联申请后，自动触发 `reportsStore.onRelationAccepted()`；
- 患者接受医生邀请后，也会同步处理待生成审核任务的报告。

数据规则：

- 状态：`pending / accepted / rejected / cancelled`；
- `initiator`：`patient / doctor`；
- 同一患者-医生只保留一条 pending/accepted 关系；
- 医患关系 Store 已持久化，刷新后保留。

限制：

- 没有聊天/电话/预约入口；
- 没有解除已建立关系的 UI；
- 医生目录与管理员专家/用户数据仍未完全统一。

### 2.3 会诊中心 `/mdt-center`

组件：`views/patient/PatientMdtCenterView.vue`。  
数据：`stores/mdt.js`、`stores/reports.js`、`stores/billing.js`。

当前能力：

- TAB：会诊邀请、待参加会诊、我的会诊；
- 邀请卡片展示主题、原因、主诊医生、患者参与状态、**收费方案**；
- 患者接受邀请前必须打开收费确认弹窗；
- 收费确认：
  - 免费会诊需勾选“已知晓本次会诊为免费”；
  - 收费会诊需勾选“已阅读并确认收费金额”；
  - 确认时保存 `feeConfirmedAmount` 和 `feeConfirmedAt`；
  - 不接受勾选不能提交；
- 医生后续调整收费方案后，原确认失效，待参加会诊会显示“待确认收费方案”和重新确认按钮；
- 待参加会诊未确认收费时不能进入会诊室；
- 查看详情抽屉；
- 历史会诊展示收费方案、报告状态和支付开放状态；
- 报告状态不再只看 `published`，而是结合：
  - 审核是否通过；
  - MDT 免费/收费方案；
  - MDT 支付订单状态。

当前操作：

- 报告审核完成且免费/已支付：显示“查看会诊报告”；
- 报告审核完成但收费未支付：显示“支付并查看报告”；
- 报告未确认：显示“报告未确认”。

### 2.4 患者 MDT 会诊室 `/mdt-room/:taskId`

组件：`views/patient/PatientMdtRoomView.vue`。  
数据：`stores/mdt.js`。

进入条件：

- 当前患者与任务患者一致；
- 参与状态为 `accepted` 或 `joined`；
- 必须已确认收费方案；
- 任务未结束。

当前能力：

- 展示主题、原因、时间、主诊医生、参与医生、参与状态、收费方案和确认状态；
- 会诊室视频为模拟画面；
- 文字消息进入共享 `publicMessages`；
- 医生公开回复通过 Store 同步；
- 患者可补充症状、病情变化、模拟附件名；
- 未确认收费时显示拦截页，不允许进入；
- 结束后禁止发消息与音视频控制。

限制：

- 非真实 WebRTC/麦克风/摄像头；
- 附件不真正上传；
- 医生和患者公开消息持久化，但原始对话/ASR 展示主要面向医生端。

### 2.5 我的报告 `/reports`

组件：`views/patient/PatientReportsView.vue`、`components/patient/ReportDetailDrawer.vue`、`components/patient/ReportReviewerDialog.vue`。  
数据：`stores/reports.js`、`stores/billing.js`、`stores/doctorRelations.js`。

当前列表：

- 统计：报告总数、待处理、可查看；
- 按报告标题/编号搜索；
- 按报告类型、审核状态筛选；
- 展示：
  - 报告编号；
  - 标题；
  - 类型；
  - 审核医生；
  - 审核进度；
  - 支付状态；
  - 金额；
  - 创建时间；
  - 操作。

AI 报告审核医生选择：

- 患者完成问诊后生成待审核报告；
- 报告暂无审核医生时，患者可点击“选择审核医生”；
- 如果已有 accepted 关联医生：
  - 从已关联医生中选择；
  - 生成 `report_review_task`，状态 `pending_accept`；
  - 报告 `reviewerId` 指向所选医生；
- 如果没有任何关联医生：
  - 按报告 `department` 推荐医生；
  - 推荐不等于自动建立医患关系；
  - 患者选择后调用 `requestReviewer()`；
  - 未关联时只发起 `doctor_patient_relation` 申请，报告保持 `pending_review`，不生成正式审核任务；
  - 医生接受关联后，`onRelationAccepted()` 自动生成审核任务。

更换审核医生：

- 选择其他已关联医生时，旧任务标记为 `cancelled`；
- 原任务保留在 `reviewTasks` 历史中；
- 新任务状态 `pending_accept`；
- 患者可以重新等待新医生接受。

报告详情：

- 未满足开放条件：
  - 仅展示报告基本信息；
  - 显示审核状态、支付状态、费用金额；
  - 展示当前订单/等待关联/等待审核状态；
  - 不展示正文、审核意见；
- 满足开放条件：
  - 展示摘要、章节、建议、结论、随访计划；
  - 展示医生审核意见；
- 支付：
  - 待支付订单显示“模拟支付并解锁”；
  - 支付成功后订单变 `paid`；
  - 调用 `markReportAccessGranted()` 记录开放时间；
  - 不修改报告审核状态；
- 关闭/退款订单：
  - 不展示正文；
  - 页面保留报告；
  - 支持重新生成订单。

限制：

- 支付仍为本地模拟；
- 未支付时可看到基本信息与支付入口，正文服务端权限仍需后端最终校验；
- 当前旧 `published` 状态作为历史报告兼容状态保留。

---

## 3. 医生端

### 3.1 AI 辅助会诊 / MDT 会诊室 `/mdt`

组件：`views/doctor/MdtView.vue`、`MdtAiWorkspace.vue`、`MdtFinalOpinionDrawer.vue`。  
数据：`stores/mdt.js`、`stores/reports.js`、`stores/billing.js` 及医生端 MDT Mock。

当前能力：

- 任务选择、发起会诊：
  - 患者、主题、目的、病情摘要、时间、邀请留言、邀请医生；
  - **收费方式**：免费 / 收费；
  - 收费时必须填写大于 0 的金额；
  - 写入共享 MDT Store 并同步医生工作区。
- 会诊进行中：
  - 左侧讨论区、中间视频区、右侧患者/收费/主 AI/专科智能体/参与医生；
  - 发送消息、附件、回复；
  - 视频为 Mock；
  - 收费方案卡片显示免费/收费、患者是否确认、确认时间、确认金额；
  - 主治医生可“调整收费方案”；
  - 调整后将清除患者确认，等待患者重新确认；
  - 未确认收费时不能结束会诊（`canEnd` 校验）。
- 结束会诊：
  - 主治医生二次确认；
  - 不直接生成报告；
  - 进入 `collaborationStatus=pending` 的 AI 协作工作区；
  - 视频区不再展示，AI 协作工作区占据主区域。
- AI 协作工作区：
  - 六步：病例整理 → 专科独立分析 → 多方讨论 → 综合总结 → 医生审核 → 报告归档；
  - 展示智能体、专科意见、讨论过程、冲突、修正、共识、最终报告；
  - 提供“开始 AI 协作分析”“要求重新讨论”“审核/修改最终意见”“确认最终意见”“归档”等操作；
  - AI 分析完成后自动创建 `mdt_final_opinion`，等待医生审核；
  - 重新讨论会生成新轮次；旧最终意见保留版本；
  - 最终意见确认调用 `mdtStore.confirmCollaboration()`：同时生成/确认 MDT 报告，自动完成报告审核；免费报告开放，收费报告生成订单。
- 视频：
  - 会诊进行中展示；
  - 会诊结束后从 DOM 移除；
  - 麦克风/摄像头/屏幕共享/结束会诊均为 Mock；
  - 结束按钮仅在主治医生可操作且收费方案已确认时启用。

归档：

- 需任务已完成、最终意见已确认、报告已生成；
- 归档后记录归档人、时间、版本，页面只读。

持久化与双轨：

- `MdtView` 仍使用页面级 `roomList` 工作区对象保存消息、阶段、AI 分析、最终意见；
- `mdtStore` 保存权威任务、收费、参与状态、公开消息、原始消息、补充资料；
- `mdtStore.doctorWorkspace` 保存医生端工作区快照；
- 页面 watcher 通过 `setDoctorWorkspace()` 把工作区同步到共享 Store，并把最终意见、消息、AI 分析同步回任务；
- 页面刷新后会从 `mdtStore.doctorWorkspace` 恢复；如 AI 分析中刷新，会回到待启动状态，需要重新启动分析；
- 医生端新建任务、最终意见、消息、收费信息不会因刷新丢失；
- 刷新后收费确认状态以共享任务为准，页面不会再覆盖收费确认字段。

### 3.2 报告审核 `/report-review`

组件：`views/doctor/ReportReviewView.vue`、`components/doctor/ReportDetailDrawer.vue`。  
数据：`stores/reports.js`、`stores/billing.js`。

当前能力：

- 两个 Tab：AI 问诊报告、MDT 会诊报告；
- AI 报告只展示 `reviewerId` 为当前医生的报告；
- 不再展示公共待认领队列；
- 列表展示审核任务状态：
  - 待接受任务
  - 审核中
  - 已完成
- 操作：
  - 待接受：接受任务；
  - 查看详情；
  - 详情中可拒绝任务、通过、退回；
  - 退回后修改并重新提交；
- 审核通过后：
  - AI 报告生成平台定价支付订单；
  - 订单金额为审核当时的平台价格快照；
  - 不生成重复订单；
  - 不自动发布；
- MDT Tab：
  - 仅展示已确认或历史遗留 MDT 报告；
  - 不提供重复审核按钮；
  - 页面提示 MDT 报告审核已合并到主治医生最终意见确认环节；
- 详情抽屉：
  - 报告信息、收费/支付状态、审核任务历史、报告版本历史；
  - 审核意见输入；
  - 医生拒绝审核任务、接受任务、通过、退回、重新提交；
  - 不对 MDT 报告提供审核操作。

状态：

- 报告审核状态仍为 `pending_review / reviewing / returned / approved / published`；
- 新 AI 报告审核通过后停在 `approved`，由支付订单决定患者是否开放；
- `published` 主要保留给历史已发布种子；
- 审核任务状态：`pending_accept / accepted / rejected / completed / cancelled`；
- 任务结果 `outcome`：`approved / returned`。

### 3.3 会诊记录 `/mdt-records`

组件：`views/doctor/MdtRecordsView.vue`、`components/doctor/MdtRecordDetailDrawer.vue`。  
数据：`stores/mdt.js`、`stores/reports.js`。

当前能力：

- 数据源改为统一 MDT Store；
- 只展示已开始或已结束的会诊，排除 `taskStatus=scheduled`，即待开始会诊不进入记录；
- 搜索会诊编号/主题/患者；
- 状态筛选；
- 两个入口：
  - 会诊纪要；
  - 原始对话；
- 会诊纪要：
  - 患者基本信息；
  - 会诊主题及主诉；
  - AI 整理病例摘要；
  - 参与智能体；
  - 智能体分析意见；
  - 意见冲突与处理；
  - 最终综合建议；
  - 医生确认结果；
- 原始对话：
  - 医生文字消息；
  - 智能体实际公开交流；
  - ASR 原始转写；
  - 人工修正；
  - 发言人；
  - 实际发言时间 `occurredAt`；
  - 按时间排序；
  - 按发言人筛选；
  - 关键字搜索；
  - 修正文本显示原始识别文本，原始内容不被覆盖；
  - 不展示 AI 内部思维链。

限制：

- 历史 Mock `mock/doctor/records.js` 仍保留，但页面已不再依赖；
- 记录页只做查看，不提供新增、编辑、归档；
- 医生端本地工作区和统一 Store 的过渡性双轨仍存在。

### 3.4 患者管理 `/patients`

- 医患关系、我的患者、患者详情仍使用患者目录和关系 Store；
- 医生接受/拒绝患者关联申请后：
  - 接受：同步创建该患者待医生的 AI 报告审核任务；
  - 拒绝：清理待审关联状态；
- 患者目录和认证账号仍未完全统一。

---

## 4. 管理员端

### 4.1 系统设置 `/settings`

组件：`views/admin/AdminSettingsView.vue`。  
数据：`mock/admin/settings.js`、`stores/billing.js`、`stores/audit.js`。

当前能力：

- 基础参数、通知配置、安全策略保留；
- 新增 AI 问诊报告定价：
  - 显示当前统一价格（默认 `¥19.90`）；
  - 调整前二次确认；
  - 只影响后续新订单；
  - 已生成订单金额不变；
  - 保存价格和审计日志；
  - 医生端没有修改入口；
- 其他基础、通知、安全设置仍只做前端本地保存，不真正作用于业务。

### 4.2 支付订单 `/orders`

组件：`views/admin/AdminOrdersView.vue`、`components/admin/OrderDetailDrawer.vue`。  
数据：`stores/billing.js`、`stores/reports.js`。

当前能力：

- 统计：订单总数、已支付、待支付、已退款；
- 列表字段：订单编号、患者、报告类型、报告编号、金额、状态、创建时间、支付时间；
- 筛选：报告类型、订单状态、日期范围、关键词；
- 订单详情：
  - 订单号、状态、金额、金额来源；
  - 创建/支付/关闭/退款时间；
  - 支付渠道、交易号；
  - 报告编号、标题、审核状态、收费方案；
  - 患者信息；
- 模拟关闭未支付订单；
- 模拟退款；
- 退款/关闭只修改订单，不删除报告和历史订单；
- 订单金额快照不受后续价格调整影响。

### 4.3 审计日志 `/audit-logs`

组件：`views/admin/AdminAuditLogsView.vue`、`AuditLogDetailDrawer.vue`。  
数据：`stores/audit.js` + `mock/admin/auditLogs.js` 初始种子。

当前能力：

- 初始种子日志；
- 动态写入报告审核、报告开放、支付订单创建/支付/关闭/退款、价格调整、MDT 收费确认等日志；
- 搜索、模块筛选、结果筛选、分页、详情；
- 审计 Store 已持久化，刷新保留；
- 没有真实后端操作日志、登录 IP、不可篡改存储。

### 4.4 其他管理员页面

- 用户管理、专家管理、角色权限仍为本地 Mock 操作；
- 仍不存在机构/科室管理、MDT 任务管理、报告管理、医生/患者独立管理页面；
- 管理员端没有真正影响认证、业务 Store 或 RBAC。

---

## 5. 前端 Store、持久化与数据源

| Store | 主要用途 | 持久化 | 主要使用页面 |
|---|---|---|---|
| `stores/auth.js` | 登录、注册、会话、患者档案 | 是 | 全部页面 |
| `stores/app.js` | 主题、侧边栏 | 是 | 布局/个人中心 |
| `stores/role.js` | 角色菜单 | 否 | 侧边栏/个人中心 |
| `stores/doctorRelations.js` | 医患关系申请/邀请 | 是 | 我的医生、患者管理、AI 报告审核医生选择 |
| `stores/mdt.js` | MDT 任务、收费、参与状态、公开消息、原始消息、补充资料、工作区、AI 分析、最终意见 | 是 | 医生 MDT、会诊记录、患者会诊中心/会诊室 |
| `stores/reports.js` | 统一报告、审核任务历史、审核状态、报告内容、历史记录 | 是 | 医生审核、患者报告、MDT |
| `stores/billing.js` | AI 报告平台价格、订单、金额快照、订单状态 | 是 | 患者报告支付、管理员订单/设置 |
| `stores/audit.js` | 审计日志 | 是 | 管理员审计 |
| `mock/patient/consultation.js` | 患者 AI 问诊脚本 | 静态 | 患者 AI 问诊 |
| `mock/doctor/mdtRooms.js` | 医生 MDT 初始任务/消息/医生 | 静态 | 医生 MDT |
| `mock/doctor/mdtAi.js` | 医生 AI 协作面板初始内容 | 静态 | 医生 MDT |
| `mock/doctor/mdtWorkflow.js` | 阶段总结模板/种子 | 静态 | 医生 MDT |
| `mock/doctor/mdtFinalOpinions.js` | 最终意见种子/模板 | 静态 | 医生 MDT |
| `mock/doctor/mdtCollaboration.js` | AI 协作模拟过程 | 静态 | 医生 MDT |
| `mock/doctor/records.js` | 旧会诊记录 | 静态 | 当前页面已不使用 |
| `mock/doctor/reports.js` | 历史 MDT 报告种子 | 静态 | 统一报告种子 |
| `mock/patient/reports.js` | 历史患者报告种子 | 静态 | 统一报告种子 |
| `mock/patient/mdtCenter.js` | 患者 MDT 任务种子/标签 | 静态 | 患者会诊中心/会诊室、MDT Store |
| `mock/admin/*` | 管理员静态数据 | 页面本地/静态 | 管理端 |

### 5.1 持久化键

```text
medbuddy:auth-session
medbuddy:auth-accounts
medbuddy:patient-profiles
medbuddy:theme
medbuddy:sidebar-collapsed
medbuddy:report-store-v3
medbuddy:billing-store-v1
medbuddy:mdt-store-v1
medbuddy:doctor-relations-v1
medbuddy:audit-store-v1
```

### 5.2 MDT Store 内部结构

`stores/mdt.js` 持久化：

- `tasks`：权威任务集合；
- `publicMessages`：医患/医生公开消息；
- `rawMessages`：医生、智能体公开交流、ASR 原始转写、人工修正；
- `patientSupplements`：患者补充资料；
- `doctorWorkspace`：医生端页面工作区快照，包含消息、AI 分析、最终意见等；
- `doctorWorkspace` 中可恢复字段会同步回 `tasks`，但费用字段以 `tasks` 为准，避免页面旧值覆盖患者确认结果。

### 5.3 数据流

```text
登录
  → authStore
  → 路由角色守卫
  → 页面 patientId / doctorId

AI 问诊
  → 患者页面消息（内存）
  → reportsStore.addConsultationReport()
  → 待审核 AI 报告
  → 患者选择审核医生
  → doctorRelationsStore + reportsStore
  → 医生接受审核任务
  → reportsStore.approveReport()
  → billingStore.ensureOrderForReport()
  → 患者模拟支付
  → reportsStore.markReportAccessGranted()
  → 患者完整报告

MDT
  → MdtView 工作区 + mdtStore 权威任务
  → 患者收费确认
  → MdtView 结束会诊 / AI 协作
  → mdtStore.confirmCollaboration()
  → reportsStore.completeMdtReview()
  → billingStore（收费时）/ 免费直接开放
  → 患者报告支付与查看

管理员
  → billingStore.setAiReportPrice()
  → 后续新订单使用新价格
  → AdminOrdersView 查询订单
  → billingStore.payOrder / refundOrder / closeOrder
  → auditStore 动态留痕
```

---

## 6. 当前实现状态汇总

| 能力 | 状态 | 说明 |
|---|---|---|
| 登录/注册/找回密码 | 可交互 Mock | localStorage，无真实认证 |
| 患者健康档案编辑 | 可交互 Mock | 仅当前患者，localStorage |
| AI 问诊对话 | 可交互 Mock | 脚本驱动，消息仍为页面内存 |
| AI 问诊历史 | 未实现 | 无前端 AI consultation 主记录 |
| AI 问诊报告 | 已实现 Mock 闭环 | 生成、选医生、审核任务、支付、解锁 |
| 医患关系申请/邀请 | 可交互 Mock | Store 已持久化 |
| 患者病例 | 静态演示 | 只读 |
| 患者报告 | 已实现 Mock 闭环 | 审核状态、支付状态、报告访问分离 |
| 患者 MDT 收费确认 | 可交互 Mock | 免费/收费均需明确勾选 |
| 患者 MDT 会诊室 | 可交互 Mock | 收费确认拦截、公开消息、补充资料 |
| 医生 MDT 会诊室 | 可交互 Mock | 收费、AI 协作、最终意见、自动报告审核、归档 |
| 医生报告审核 | 已实现 Mock 闭环 | AI 审核任务分配、接受/拒绝/通过/退回 |
| 医生会诊记录 | 已实现 Mock | 纪要与原始对话、ASR、发言人筛选、关键字搜索 |
| 管理员 AI 报告定价 | 已实现 Mock | 调价确认、订单快照、审计 |
| 管理员支付订单 | 已实现 Mock | 列表、筛选、详情、退款/关闭 |
| 管理员审计 | 动态 Mock | 业务操作写入，Store 已持久化 |
| 管理员用户/专家/权限 | 本地可交互 | 未与认证和业务 Store 真正联动 |
| 医生工作台/患者首页 | 部分静态 | 统计和部分卡片未与业务 Store 实时联动 |
| 通知中心 | 未实现 | 仅有偏好/静态未读数 |
| 真实 WebRTC/音视频 | 未实现 | 仅 UI Mock |
| 真实文件上传 | 未实现 | 本地对象 URL/文件名 |
| 真实支付 | 未实现 | 本地模拟订单与支付 |
| 真实 AI | 未实现 | 模板/关键词模拟 |

---

## 7. 仍存在的数据与实现问题

1. **AI 问诊没有前端主记录**：问诊消息和附件仍只存在于页面内存，报告只能通过 `CONSULT-<时间戳>` 近似关联。
2. **MDT 医生工作区为过渡性双轨**：`mdtStore.tasks` 与 `mdtStore.doctorWorkspace` 同时保存工作区数据，已做同步，但后续应统一到服务端任务详情接口。
3. **MDT 报告审核规则切换后的历史数据**：新 MDT 报告由最终意见确认自动审核；旧种子中待审核 MDT 报告仅作为历史数据展示，不参与新审核队列。
4. **多套人员 ID**：认证账号 `A`、患者 `P`、医生 `D`、管理员用户 `U`、专家申请 `E` 仍未统一映射。
5. **报告状态兼容**：新 AI/MDT 报告审核通过后不强制进入 `published`；患者开放由审核状态 + 支付/免费条件决定，旧 `published` 作为兼容状态保留。
6. **订单和支付为本地模拟**：没有真实支付渠道、支付回调、交易明细、对账和退款接口。
7. **审计日志是本地 Store**：动态日志只覆盖前端 Store 操作，未代表真实后端操作；刷新后由本地持久化保存。
8. **管理员域仍未完全接入业务**：用户管理、专家审核、权限矩阵仍是页面数据，未驱动认证、医生目录或 RBAC。
9. **工作台/首页统计仍有静态 Mock**：医生工作台、患者首页未完全从业务 Store 计算。
10. **附件仍是临时对象**：AI 问诊附件、MDT 消息附件、患者补充资料均无真实文件存储。
