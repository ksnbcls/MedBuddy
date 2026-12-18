# MedBuddy 核心数据实体分析

> 依据：前端 `mock`、Pinia Store、页面字段和交互逻辑。
> **重要：本文不是最终数据库表结构，不包含 SQL。** 字段用于后续 MySQL 设计输入；标注“推断”的实体前端没有独立表结构，需要业务确认。
> 置信度：
> - **高**：前端有明确字段/Store/页面；
> - **中**：多个 Mock 或页面隐含，需要归一；
> - **低/待确认**：前端未实现，仅为后端设计建议。

---

## 1. 实体总览

| 实体 | 前端是否存在 | 置信度 | 说明 |
|---|---|---|---|
| 用户账号 Account | 是（auth） | 高 | 登录主体 |
| 患者 Patient | 是（profile + patient list） | 高 | 与账号 1:1 |
| 医生 Doctor | 是（doctors + doctor profile） | 高 | 与账号 1:1 |
| 科室 Department | 否，仅字符串 | 中 | 需要独立实体 |
| 机构 Organization | 否，仅字符串 | 中 | 专家/医生机构 |
| 健康档案 HealthProfile | 是（患者档案内） | 高 | 可拆子实体 |
| 医患关系 DoctorPatientRelation | 是（Store） | 高 | 申请/邀请/接受 |
| 病例/就诊 Case | 是（patientCases） | 高 | 静态只读 |
| 病例用药 CaseMedication | 是（嵌套） | 高 | 可拆 |
| 病例随访 CaseFollowUp | 是（嵌套） | 高 | 可拆 |
| AI 问诊 AIConsultation | 否（无主记录） | 中/待确认 | 只有消息和报告 |
| 问诊消息 ConsultationMessage | 是（内存） | 高 | 无持久化 |
| MDT 会诊任务 MdtTask | 是（Store + 页面） | 高 | 两套状态 |
| 会诊参与医生 MdtParticipant | 是（task.doctors） | 高 | 多对多 |
| 会诊讨论消息 MdtMessage | 是（页面 + Store） | 高 | 双数据源 |
| 患者补充资料 PatientSupplement | 是（Store） | 高 | 仅 MDT |
| AI 智能体 AgentDefinition | 否（分散配置） | 中 | 需要注册表 |
| 智能体运行 AgentRun | 否（静态面板） | 中/待确认 | 只有展示结果 |
| 附件 Attachment | 是（临时对象） | 高 | 无真实存储 |
| 统一报告 Report | 是（Store） | 高 | AI/MDT 共用 |
| 报告审核记录 ReportReviewAction | 是（history 数组） | 高 | 建议拆表 |
| 专家入驻申请 ExpertApplication | 是（admin） | 高 | 申请审核 |
| 通知 Notification | 否 | 低/待确认 | 只有偏好/静态未读 |
| 审计日志 AuditLog | 是（静态） | 高 | 只读演示 |
| 角色权限 RolePermission | 是（静态矩阵） | 中 | 未生效 |
| 系统设置 SystemSetting | 是（静态） | 中 | 未生效 |

---

## 2. 核心实体字段与关联

### 2.1 用户账号 Account

来源：`mock/auth/accounts.js`、`stores/auth.js`、`mock/admin/users.js`。

| 字段 | 说明 |
|---|---|
| id | 账号 ID，当前 `A1001` 形式 |
| account | 登录账号（手机号/用户名） |
| phone | 手机号 |
| password | 当前为明文 Mock，后端必须替换为 password_hash |
| role | `patient` / `doctor` / `admin` |
| name | 展示姓名 |
| patient_id | 患者账号关联患者 ID |
| doctor_id | 医生账号关联医生 ID |
| status | `启用` / `禁用` |
| created_at | 注册/创建时间 |
| last_login | 最后登录（管理员用户列表有，认证账号未持久化） |

关系：

- 患者账号 1:1 患者；
- 医生账号 1:1 医生；
- 管理员账号不关联患者/医生；
- 管理员用户管理的 `U100x` 与认证账号 `A100x` **不是同一 ID**，当前未映射。

### 2.2 患者 Patient / 患者档案

来源：`mock/patient/profile.js`、`stores/auth.js` 的 local profile。

| 字段 | 说明 |
|---|---|
| id | P2026xxxx 患者编号 |
| name | 姓名 |
| gender | 性别 |
| age | 年龄（当前直接存年龄，非出生日期） |
| phone | 手机号 |
| id_card | 身份证（当前脱敏） |
| address | 地址 |
| blood_type | 血型 |
| height / weight | 身高体重（字符串） |
| registered_at | 注册时间 |
| status | 医生端另有“正常/重点关注/待随访”，不是账号状态 |

健康档案可拆字段：

- `allergies[]` 过敏史；
- `chronic_diseases[]` 慢性病；
- `medical_history[]` 既往史；
- `surgeries[]` 手术史；
- `emergency_contact` 紧急联系人（姓名/关系/电话）；
- `preferences` 通知偏好；
- `privacy` 共享/科研授权。

建议拆分：

- `patient_profile` 基本资料；
- `patient_allergy`；
- `patient_chronic_disease`；
- `patient_medical_history`；
- `patient_surgery`；
- `patient_emergency_contact`；
- `patient_preference` / `patient_privacy_consent`。

是否需要拆细由查询需求决定；如果仅展示，JSON 也可，但过敏/慢病可能用于 CDSS，建议结构化。

### 2.3 医生 Doctor

来源：`mock/patient/doctors.js`、`mock/doctor/profile.js`、`mock/doctor/mdtRooms.js`。

| 字段 | 说明 |
|---|---|
| id | D01 形式 |
| account_id | 对应登录账号（当前未显式保存） |
| name | 姓名 |
| gender | 性别 |
| employee_no | 工号 |
| department | 科室字符串（建议改 department_id） |
| title | 职称 |
| organization / hospital | 所属机构 |
| phone / email | 联系方式 |
| bio | 简介 |
| specialties[] | 擅长领域 |
| years | 从业年限 |
| status | 在职/离职/入驻状态 |
| joined_at | 入职时间 |
| last_login | 最后登录 |

问题：

- 医生目录 `D0x`、认证账号 `A100x`、管理员用户 `U100x`、专家申请 `E-2026-xxx` 之间没有映射；
- 专家（外部专家）与本院医生是否同一实体未确定；
- “医生/专家端”共用一个角色，但管理员端分为医生用户和专家申请。

### 2.4 科室 / 机构

前端现状：

- 科室仅为 `department` 字符串；
- 机构仅为 `hospital` / `organization` 字符串；
- 没有科室表、机构表、医生-科室任职关系。

建议后端实体：

- `organization`：医院/机构；
- `department`：机构下科室；
- `doctor_affiliation`：医生在机构/科室的执业关系（可支持多点执业）。

是否需要在毕业设计中支持多机构、多点执业，**待确认**。

### 2.5 医患关系 DoctorPatientRelation

来源：`mock/patient/doctorRelations.js`、`stores/doctorRelations.js`。

| 字段 | 说明 |
|---|---|
| id | 关系 ID |
| patient_id | 患者 |
| doctor_id | 医生 |
| initiator | `patient` / `doctor` |
| status | `pending` / `accepted` / `rejected` / `cancelled` |
| message | 申请/邀请留言 |
| created_at | 创建时间 |
| updated_at | 更新时间 |

规则：

- 同一患者-医生组合只保留最近一条有效关系；
- 只有 accepted 进入“我的患者/我的医生”；
- 用于 AI 报告默认审核医生分配；
- 当前无解除关系、黑名单、有效期。

建议补充：

- `accepted_at`、`rejected_at`、`cancelled_at`、`handled_by`；
- 如支持解除，增加 `terminated` 状态及历史表。

### 2.6 病例 / 就诊 Case

来源：`mock/patient/cases.js`；医生端 `mock/doctor/patients.js` 中另有精简病例摘要。

| 字段 | 说明 |
|---|---|
| id | C-... 病例号 |
| patient_id | 患者 |
| visit_date | 就诊日期 |
| department | 科室 |
| doctor | 医生姓名（当前字符串，建议 doctor_id） |
| type | 门诊/复诊 |
| diagnosis | 诊断 |
| status | 随访中/待复诊/已结案 |
| symptoms[] | 症状 |
| treatment | 治疗建议 |
| medications[] | 用药列表 |
| follow_ups[] | 随访列表 |

用药子实体：

- name；
- dosage；
- frequency。

随访子实体：

- date；
- department；
- note。

问题：

- 医生端患者详情里的病例摘要与患者端病例是两套静态数据；
- 没有病例主诉、现病史、体格检查、检查检验、附件；
- 病例与 AI 问诊/MDT 任务没有关联 ID；
- 诊断可能是“待查/？”等未确认状态。

### 2.7 AI 问诊 AIConsultation（缺失主实体）

前端现状：

- `PatientConsultationView` 只有页面内存消息；
- 没有 consultationId，没有状态、开始/结束时间持久化；
- 报告 `sourceId=CONSULT-<时间戳>` 是伪关联。

建议后端建立：

| 字段 | 说明 |
|---|---|
| id | 问诊记录 ID（报告 sourceId 应引用它） |
| patient_id | 患者 |
| topic / chief_complaint | 首条主诉 |
| status | 进行中/已结束/已取消 |
| started_at / ended_at | 时间 |
| report_id | 生成的报告 |
| created_at / updated_at | 时间 |

是否允许一个患者多次问诊、每次生成一份报告：**当前代码允许，但无主记录，待确认**。

### 2.8 问诊消息 ConsultationMessage

前端字段：

| 字段 | 说明 |
|---|---|
| id | 内存 ID |
| type | `patient` / `main_agent` / `specialist_agent` |
| agent_id | 智能体 ID（AI 消息） |
| name | 发送者/智能体名称 |
| role | 智能体职责 |
| badge | AI 标记 |
| content | 内容 |
| time | 时间（仅 HH:mm） |
| attachments | 附件数组 |
| tone | UI 颜色，不应入库 |

建议后端：

- `consultation_id`；
- `sender_type`：patient / agent / system；
- `sender_id`；
- `message_type`；
- `content`；
- `visibility`；
- `created_at`；
- 附件关联。

### 2.9 MDT 会诊任务 MdtTask

来源：

- 医生端 `mock/doctor/mdtRooms.js`；
- 共享 Store `stores/mdt.js`；
- 患者端 `mock/patient/mdtCenter.js`；
- 历史记录 `mock/doctor/records.js`。

实际使用字段：

| 字段 | 说明 |
|---|---|
| id | `MDT-...` 医生任务号；患者种子有 `PMDT-...` 展示 ID |
| task_id | 业务任务 ID；共享 Store 兼容 `id/taskId` |
| patient_id | 患者 |
| topic | 会诊主题 |
| reason / chief_complaint | 会诊原因/主诉 |
| purpose | 会诊目的（医生页面） |
| status（页面） | 待开始/进行中/已完成/已归档 |
| taskStatus（Store） | scheduled/in_progress/completed/cancelled |
| stage | 1–5 |
| participation | invited/accepted/declined/joined/attended/absent |
| chief_doctor_id / initiator_id | 主诊/发起医生 |
| doctor_ids / doctors | 参与医生 |
| scheduled_at / started_at / ended_at | 时间 |
| invited_at | 邀请时间 |
| invite_message | 邀请留言 |
| decline_reason | 患者拒绝原因 |
| report_id | 统一报告 |
| report_status | 兼容旧字段 |
| archived_at / archived_by / archived_version | 归档 |
| created_at / updated_at | 时间 |

问题：

- 页面状态中文与 Store 英文任务状态双轨；
- `已归档` 映射到 Store `completed`，丢失归档状态；
- 患者种子 `id=PMDT-*`、`taskId=MDT-*` 二义；
- 医生端新建任务只在内存，刷新后报告可能还在但任务丢失；
- 医生参与没有接受/拒绝状态，只有患者 participation；
- `attended/absent` 只在种子中出现，没有真实签到流程。

### 2.10 会诊参与医生 MdtParticipant

前端现状：`task.doctors[]`，每个医生对象含：

- id；
- name；
- department；
- title；
- tone（UI）。

建议后端：

- task_id；
- doctor_id；
- participant_role：initiator / chief / specialist / observer；
- invitation_status：invited / accepted / declined；
- joined_at / left_at（如需要）；
- 是否可发言/可查看内部讨论。

当前没有“被邀请医生接受/拒绝”逻辑，**待确认**是否需要。

### 2.11 会诊讨论消息 MdtMessage

存在两种结构。

#### 页面本地 `task.messages`

| 字段 | 说明 |
|---|---|
| id | M-xx / M-AI-xx |
| type | doctor / main_agent / specialist_agent |
| doctor_id | 医生消息 |
| agent_id | AI 消息 |
| name | 发送者 |
| department | 科室 |
| time | HH:mm |
| content | 内容 |
| reply_to | 引用消息 |
| attachments | 附件 |
| tone | UI |

#### 共享 Store `publicMessages`

| 字段 | 说明 |
|---|---|
| id | PUB-xx / MSG-xx |
| message_id | 页面消息去重键 |
| task_id | 任务 |
| sender_id | 发送者 |
| sender_name | 姓名 |
| sender_role | doctor / patient / ai |
| sender_department | 科室 |
| content | 内容 |
| message_type | doctor_public / patient_public / ai_internal / ai_public_pending / ai_public |
| visibility | doctor_public / patient_public / ... |
| created_at | 时间 |

建议后端统一为一张消息表：

- `mdt_task_id`；
- `sender_type` / `sender_id`；
- `message_type`（医生讨论/AI 内部/AI 待确认/AI 公开/患者公开/系统）；
- `visibility`（医生内部/患者可见/全员）；
- `content`；
- `reply_to_message_id`；
- `created_at`；
- `deleted_at`（如支持撤回）。

当前两套消息需要按 `messageId` 去重，且医生所有发言默认进入患者公开流，缺少“仅医生内部”的 UI。

### 2.12 患者补充资料 PatientSupplement

来源：`stores/mdt.js`。

| 字段 | 说明 |
|---|---|
| id | SUP-... |
| task_id | 会诊任务 |
| patient_id | 患者 |
| symptoms | 症状描述 |
| change | 病情变化 |
| attachment_name | 模拟附件名 |
| created_at | 提交时间 |

建议补充：

- 附件 ID/文件表关联（不要只存文件名）；
- 提交人（当前患者本人）；
- 是否已读/医生查看记录（可选）。

### 2.13 AI 智能体 AgentDefinition

前端现状：分散配置。

患者端：

- coordinator、cardio、respiratory、neuro、pharmacy、general。

医生端：

- coordinator + cardio/imaging/respiratory/nephrology/pharmacy。

历史记录中还有：

- 分诊、心血管、用药安全、影像、内分泌、乳腺外科、营养、肾内科、全科、神经。

没有统一 Agent 表、没有模型/提示词配置、没有启用状态。

建议后端：

| 字段 | 说明 |
|---|---|
| id / code | 智能体标识 |
| name | 名称 |
| agent_type | main / specialist / triage / safety |
| specialty | 专科 |
| description | 职责 |
| prompt_template | 提示词配置（如需要） |
| model_config | 模型/参数（如需要） |
| status | 启用/停用 |
| created_at | 时间 |

**待确认**：毕业设计是否需要可配置智能体，还是固定代码枚举。

### 2.14 智能体运行 AgentRun

前端没有运行记录实体，只有静态展示：

- 主智能体当前任务、调度列表、协作状态；
- 专科智能体意见、依据、待回答问题；
- 阶段总结/最终意见模板；
- 历史会诊时间线与意见置信度。

建议后端：

- task_id / consultation_id；
- agent_id；
- stage；
- status；
- input_summary；
- output_content；
- evidence；
- confidence；
- questions；
- started_at / ended_at；
- error_message。

**待确认**：是否需要完整记录每次模型调用（审计/可追溯），还是只存最终意见。

### 2.15 附件 Attachment

前端 `utils/attachments.js`：

| 字段 | 说明 |
|---|---|
| id | ATT-... |
| name | 文件名 |
| size | 字节 |
| type | MIME |
| is_image | 是否图片 |
| url | data URL / object URL（临时） |

限制：

- 10MB 限制；
- 支持 jpg/jpeg/png/webp/pdf/doc/docx/txt/xls/xlsx；
- 无真实上传；
- 患者补充资料只保存 `attachmentName`。

建议后端：

- `id`；
- `storage_key` / `url`；
- `original_name`；
- `mime_type`；
- `size`；
- `uploader_id`；
- `owner_type` / `owner_id`（问诊消息、MDT 消息、补充资料、报告等）；
- `created_at`；
- 病毒扫描/访问控制（可选）。

### 2.16 统一报告 Report

前端完整实现：`stores/reports.js`、`mock/reports/seedReports.js`。

| 字段 | 说明 |
|---|---|
| report_id | RPT-... |
| report_type | ai_consultation / mdt_consultation |
| patient_id | 患者 |
| doctor_id | 关联医生（AI 报告可为空） |
| reviewer_id | 当前审核医生 |
| source_id | AI 问诊记录 ID 或 MDT taskId |
| title | 标题 |
| content | 结构化内容 |
| status | pending_review/reviewing/returned/approved/published |
| version | 正文版本 |
| review_comment | 审核意见 |
| return_reason | 退回原因 |
| created_at | 创建 |
| updated_at | 更新 |
| reviewed_at | 审核时间 |
| published_at | 签发时间 |
| history | 操作历史（当前内嵌） |

content：

```text
{
  summary,
  sections: [{ key, title, items[] }],
  advice: [],
  conclusion,
  follow_up: []
}
```

建议：

- 报告表 + 报告章节表（或 JSON）；
- 审核历史独立表，不只用 JSON；
- `report_type + source_id` 唯一约束；
- AI 报告与 MDT 报告不拆两张表，使用类型区分；
- 患者可见性只认 `published`。

### 2.17 报告审核记录 ReportReviewAction

前端 `history[]`：

- action；
- actor_id；
- actor_name；
- version；
- at；
- comment。

动作：

`created / edited / started_review / approved / returned / resubmitted / published / claimed`。

建议独立表：

- report_id；
- action；
- actor_id；
- actor_role；
- version；
- comment；
- created_at；
- 可选 old_status/new_status。

审核意见与退回原因可以同时存在报告表当前值 + 历史表完整记录。

### 2.18 专家入驻申请 ExpertApplication

来源：`mock/admin/experts.js`。

| 字段 | 说明 |
|---|---|
| id | E-2026-xxx |
| name | 姓名 |
| department | 科室 |
| title | 职称 |
| organization | 机构 |
| specialties[] | 擅长 |
| years | 从业年限 |
| status | 待审核/已入驻/已驳回 |
| applied_at | 申请时间 |
| reviewed_at | 审核时间 |

缺失：

- 资质证书附件；
- 身份证/执业证号；
- 审核人、审核意见；
- 通过后与医生账号/医生目录的关联。

### 2.19 通知 Notification（未实现）

前端没有通知实体，只有：

- 患者通知偏好；
- 医生通知偏好；
- 患者首页“未读报告”静态数字；
- 静态就诊/报告提醒；
- 管理员通知开关。

建议后端（**待确认**）：

- recipient_id / role；
- type：报告发布、会诊邀请、审核待办、系统告警；
- title/content；
- related_type / related_id；
- read_at；
- created_at。

### 2.20 审计日志 AuditLog

来源：`mock/admin/auditLogs.js`。

| 字段 | 说明 |
|---|---|
| id | LOG-... |
| time | 时间 |
| operator | 操作人名称 |
| role | 角色 |
| module | 模块 |
| action | 动作 |
| target | 对象 |
| result | 成功/失败 |
| ip | IP |

建议补充：

- operator_id（当前只有姓名）；
- target_type/target_id；
- request_id；
- detail JSON；
- user_agent；
- 不可篡改存储。

### 2.21 角色权限 RolePermission

来源：`mock/admin/permissions.js`。

结构：

- role：patient/doctor/admin；
- module：患者档案、病例管理、AI 会诊、会诊报告、会诊记录、用户管理、专家管理、权限配置、审计日志、系统设置；
- action：查看/新增/编辑/删除/审核。

当前不生效，只是前端矩阵。后端建议：

- RBAC：role、permission、role_permission；
- 如需要数据范围：`data_scope`（本人/关联患者/科室/全院）。

### 2.22 系统设置 SystemSetting

来源：`mock/admin/settings.js`。

分三组：

- basic：platform_name、mdt_timeout、report_review_hours、maintenance_mode；
- notifications：expert_apply、report_overdue、system_alert、weekly_digest；
- security：login_fail_limit、password_expire_days、force_mfa。

当前不生效。后端建议按 key-value 或分组配置表，带版本/更新人。

---

## 3. 实体关系图（文字版）

```text
Account 1 ── 1 Patient
Account 1 ── 1 Doctor
Organization 1 ── N Department
Department 1 ── N Doctor
Patient N ── N Doctor  (DoctorPatientRelation)

Patient 1 ── N Case
Case 1 ── N CaseMedication
Case 1 ── N CaseFollowUp
Patient 1 ── N PatientAllergy / ChronicDisease / MedicalHistory / Surgery

Patient 1 ── N AIConsultation
AIConsultation 1 ── N ConsultationMessage
AIConsultation 1 ── 0..1 Report

Patient 1 ── N MdtTask
MdtTask N ── N Doctor (MdtParticipant)
MdtTask 1 ── N MdtMessage
MdtTask 1 ── N PatientSupplement
MdtTask 0..1 ── Report (report_type=mdt_consultation, source_id=task_id)

Patient 1 ── N Report
Doctor 1 ── N Report (reviewer)
Report 1 ── N ReportReviewAction
Report 1 ── N Attachment（可选）

Doctor 1 ── N ExpertApplication（申请通过后关联）
Account 1 ── N AuditLog（操作者）
Role N ── N Permission
Notification N ── 1 Account/Patient/Doctor
Attachment 多态关联：消息/补充资料/报告/专家资质
```

---

## 4. 数据生命周期与存储现状

| 数据 | 当前存储 | 刷新后 | 生命周期风险 |
|---|---|---|---|
| 登录会话 | localStorage | 保留 | Mock token 无过期 |
| 认证账号 | localStorage | 保留 | 密码明文 |
| 患者档案 | localStorage | 保留 | 仅当前患者 |
| 医患关系 | Pinia 内存 | 丢失 | 申请/邀请状态回退 |
| AI 问诊消息 | 页面内存 | 丢失 | 无问诊历史 |
| AI 报告 | localStorage `report-store-v2` | 保留 | 与对话断开 |
| MDT 任务（种子） | 内存 | 重置种子 | 新任务丢失 |
| MDT 页面本地工作流 | 页面内存 | 丢失 | 阶段/总结/意见丢失 |
| MDT 公开消息 | 内存 | 丢失 | 交流丢失 |
| 患者补充资料 | 内存 | 丢失 | 资料丢失 |
| 统一报告 | localStorage | 保留 | 任务丢失后可能成孤立报告 |
| 报告历史 | 报告对象内嵌 | 保留 | 无独立审计 |
| 医生资料编辑 | 页面 reactive | 丢失 | 不持久 |
| 管理员用户/专家/权限/设置 | 页面/静态 | 重置 | 无法真实运营 |
| 审计日志 | 静态 | 重置 | 无真实留痕 |
| 附件 | data/object URL | 失效 | 无真实文件 |

---

## 5. 哪些数据来自 Mock、哪些是推断

### 5.1 直接来自代码（高置信度）

- 账号、患者档案、医生目录、病例、用药、随访；
- 医患关系；
- AI 问诊消息与报告；
- MDT 任务、参与医生、消息、阶段、总结、最终意见；
- 报告模型、审核状态、历史；
- 专家申请、管理员用户、权限矩阵、审计日志、系统设置。

### 5.2 需要归一/推断（中置信度）

- 科室、机构：由字符串推断独立实体；
- 通知：由偏好/未读/告警提示推断；
- AI 智能体注册表/运行记录：由分散配置和静态面板推断；
- 文件附件：由临时对象推断文件服务；
- 报告章节：由 content.sections 推断结构化表；
- 审核记录：由 history 推断独立表；
- 医患解除关系、医生参与接受状态：当前没有，需确认。

### 5.3 前端不存在、必须确认（低置信度）

- 是否把“专家”与“医生”统一为同一人员；
- 是否允许多机构执业；
- AI 问诊是否需要正式主记录和历史页面；
- 一个 MDT 任务是否允许多份报告/多次修订；
- 报告审核人是否可能多人会签；
- 管理员是否需要会诊任务/报告管理页面；
- 是否需要通知中心；
- 是否需要视频录制/会诊纪要；
- 患者隐私授权是否影响医生/科研查询。

---

## 6. Mock 重复、冲突与不合理设计

### 6.1 人员 ID 不统一

| 体系 | ID 示例 | 来源 |
|---|---|---|
| 认证账号 | A1001 | auth |
| 患者 | P20260001 | patient/doctor/admin |
| 医生 | D01 | doctor directory/MDT |
| 管理员用户 | U1001 | admin/users |
| 专家申请 | E-2026-001 | admin/experts |

同一个“张明远”同时出现在账号、患者、管理员用户（U1001）中，但没有外键；同一个王医生同时是 D01、A1002、U1002、E-2026-006。

### 6.2 MDT 多套数据源

- `mdtRooms.js`：医生任务、消息、医生；
- `patientMdtCenter.js`：患者任务/标签/报告状态；
- `records.js`：医生会诊记录；
- `patients.js.mdtRecords`：患者详情里的会诊摘要；
- `mdtWorkflow.js` / `mdtFinalOpinions.js`：阶段总结/最终意见；
- `stores/mdt.js`：运行时任务、公开消息、补充资料。

同一 taskId 在不同文件中状态/内容可能不一致。

### 6.3 报告旧数据

- `mock/patient/reports.js` 与 `mock/doctor/reports.js` 仍作为统一报告种子依赖；
- 旧状态“待查看/已查看/待审核/已通过/已驳回”与实际 `pending_review/reviewing/returned/approved/published` 不是一一对应；
- 历史报告存在没有对应 MDT 任务的记录；
- 旧 MDT 任务曾关联错误来源报告，已清理。

### 6.4 医生工作台与业务脱节

- 病例数、待处理会诊、待审核报告均为硬编码；
- 与报告 Store 的待审核统计可能不一致；
- 待办无法跳转。

### 6.5 患者首页与业务脱节

- 未读报告、随访、用药提醒静态；
- 不读取统一报告/病例；
- 新注册患者首页空，但预置患者静态内容仍可能被错误复用（当前 `getPatientHomeData` 仅 P01）。

### 6.6 管理员域与业务域脱节

- 用户管理不与认证账号同步；
- 专家审核不创建医生账号；
- 权限矩阵不影响路由/Store；
- 审计日志不由实际操作生成；
- 系统设置不生效；
- 无 MDT/报告管理页面。

### 6.7 状态混杂

- 任务状态中文/英文两套；
- 报告状态旧/新两套；
- 患者参与状态与任务状态分离（设计正确）；
- “已归档”在共享 Store 被映射为 completed；
- 患者报告状态“待查看/已查看”是阅读状态，不是审核状态；
- 医生参与没有状态，患者有 6 种参与状态但 attended/absent 没有实际操作。

### 6.8 文件与附件

- AI 问诊附件只存内存；
- MDT 医生附件只存页面消息；
- 患者补充资料只存文件名；
- 刷新后全部失效；
- 没有附件与报告的关联。

### 6.9 通知与审计

- 通知只有偏好/静态文案；
- 审计只有静态列表；
- 没有真实操作日志、通知投递、已读状态。
