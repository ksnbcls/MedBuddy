# MedBuddy 核心数据实体分析

> 更新时间：2026-12-19  
> 依据：当前前端 `mock`、Pinia Store、页面字段和持久化逻辑。  
> **重要：本文描述前端数据实体与已落地的 V002 数据库映射，不包含最终 SQL。**  
> 当前数据库已通过 V002 增量迁移达到 27 张表，已包含支付订单、报告审核任务、MDT 收费/AI 协作和 ASR 字段。

---

## 1. 实体总览

| 实体 | 前端是否存在 | 前端持久化 | 当前数据库情况 | 说明 |
|---|---|---|---|---|
| 用户账号 Account | 是 | localStorage | 已有 `account` | 登录主体 |
| 患者 Patient | 是 | localStorage | 已有 `patient` | 与账号 1:1 |
| 患者健康档案 | 是 | localStorage | 已有 | 过敏、慢病、病史等 |
| 医生 Doctor | 是 | 静态/页面 | 已有 `doctor` | 与账号 1:1 |
| 科室/机构 | 是字符串 | 静态 | 已有 | 医生目录仍不完全统一 |
| 医患关系 Relation | 是 | localStorage | 已有 `doctor_patient_relation` | 申请/邀请/接受/拒绝 |
| 病例 Case | 是 | 静态 | 已有 | 仍为静态只读 |
| AI 问诊 Consultation | 否（无主实体） | 无 | 已有 `ai_consultation` | 前端仍未使用主记录 |
| AI 问诊消息 | 是 | 页面内存 | 已有 `ai_consultation_message` | 前端未持久化 |
| MDT 会诊任务 | 是 | localStorage | 已有 `mdt_consultation`，V002 增加收费/AI 协作字段 | 前端增加收费字段 |
| MDT 参与医生 | 是 | Store | 已有 `mdt_consultation_doctor`，V002 增加拒绝原因 | 仍需与前端参与状态同步 |
| MDT 消息 | 是 | localStorage | 已有 `mdt_consultation_message`，V002 增加 ASR/修正字段 | 前端增加 ASR/修正字段 |
| 患者补充资料 | 是 | localStorage | 现有消息表可承载 | 前端使用 `patientSupplements` |
| AI 智能体 | 是配置 | 静态 | 无独立运行表 | 建议后续预留 |
| 附件 | 是临时对象 | 页面内存/文件名 | 已有 `file_resource` | 未真实上传 |
| 统一报告 | 是 | localStorage | 已有 `medical_report`，V002 增加意向审核/推荐科室 | AI/MDT 共用 |
| 报告审核任务 | 是 | 报告内 `reviewTasks` | 已有 `report_review_task` | V002 新增独立审核任务表 |
| 支付订单 | 是 | localStorage | 已有 `payment_order` | V002 新增订单表 |
| 报告审核动作历史 | 是 | 报告内 `history` | 审核任务已拆表，报告 `history` 仍内嵌 | 后续由后端 DTO 统一 |
| 专家申请 | 是 | 本地静态 | 无独立表/待讨论 | 当前管理员 Mock |
| 通知 | 否 | 静态 | 无 | 尚未实现 |
| 审计日志 | 是 | localStorage | 已有 `audit_log` | 字段基本可复用 |
| 角色权限 | 是 | 静态 | 已有 | 当前前端矩阵未生效 |
| 系统设置 | 是 | localStorage（价格） | 已有 `system_setting` | 可保存 AI 报告价格 |

---

## 2. 核心实体字段与关联

### 2.1 用户账号 Account

来源：`mock/auth/accounts.js`、`stores/auth.js`。

字段：

- id：账号 ID，如 `A1001`；
- account/phone：登录账号；
- password：当前为 Mock 明文，后端必须改为哈希；
- role：`patient / doctor / admin`；
- name：展示姓名；
- patient_id / doctor_id：身份映射；
- status：启用/禁用；
- created_at。

当前浏览器持久化：

- `medbuddy:auth-session`
- `medbuddy:auth-accounts`
- `medbuddy:patient-profiles`

问题：

- 管理员用户列表的 `U` ID、认证账号 `A` ID、医生 `D` ID、专家申请 `E` ID 尚未统一映射。

### 2.2 患者 Patient / 健康档案

来源：`mock/patient/profile.js`、`stores/auth.js`。

字段：

- id、name、gender、age、phone、id_card、address；
- blood_type、height、weight；
- allergies、chronic_diseases、medical_history、surgeries；
- emergencyContact；
- preferences；
- privacy；
- registeredAt。

当前健康档案主要在 localStorage 中维护，未与后端分离。

### 2.3 医生 Doctor

来源：`mock/patient/doctors.js`、医生资料 Mock、MDT 医生目录。

字段：

- id、name、department、title、hospital、specialties、years、intro；
- 认证账号关联 `accountId`/`doctorId`；
- MDT 参与时还包含 `tone`（前端 UI）。

问题：

- 医生目录、认证账号、后台用户、专家申请仍未完全统一；
- 医生目录中的 `department` 仍是字符串。

### 2.4 医患关系 DoctorPatientRelation

来源：`stores/doctorRelations.js`；持久化键 `medbuddy:doctor-relations-v1`。

| 字段 | 说明 |
|---|---|
| id | 关系 ID |
| doctorId | 医生 ID |
| patientId | 患者 ID |
| initiator | `patient` / `doctor` |
| status | `pending / accepted / rejected / cancelled` |
| message | 申请/邀请留言 |
| createdAt | 创建时间 |
| updatedAt | 更新时间 |

作用：

- 患者选择审核医生的有效关联来源；
- 医生接受患者申请后，触发 AI 报告审核任务；
- 患者接受医生邀请后，触发对应待审任务；
- 医生“我的患者”和患者“我的医生”。

当前无解除关系、黑名单、有效期；后续是否需要由业务确认。

### 2.5 AI 问诊 AIConsultation

前端现状：

- 页面仍有对话消息，但无 `ai_consultation` 主实体；
- 没有前端 consultationId、状态、开始/结束时间；
- 报告 `sourceId` 是 `CONSULT-<时间戳>`；
- 消息和附件仍在页面内存；
- 报告已由 `reportsStore.addConsultationReport()` 创建。

现有数据库已有 `ai_consultation` 和 `ai_consultation_message`，但前端尚未使用。后续接入后端时：

- 每次问诊应先创建 `ai_consultation`；
- 消息应保存到数据库；
- 报告 `ai_consultation_id` 应引用真实问诊 ID；
- 报告生成时读取问诊摘要、建议；
- 患者历史问诊应可从后端查询。

### 2.6 AI 问诊消息

前端字段：

- id、type、agentId、name、role、badge、tone；
- content、time、attachments。

前端类型：

- `patient`
- `main_agent`
- `specialist_agent`

当前只存在页面内存。后端已有 `ai_consultation_message`，需继续使用，并补充附件关联和可见性。

### 2.7 MDT 会诊任务 MdtTask

来源：`stores/mdt.js`；持久化键 `medbuddy:mdt-store-v1`。

主要字段：

| 字段 | 说明 |
|---|---|
| id / taskId | 任务 ID |
| patientId | 患者 |
| topic | 主题 |
| chiefComplaint / reason | 主诉/会诊原因 |
| status / taskStatus | 会诊状态 |
| participation | 患者参与状态 |
| chiefDoctorId / doctorIds / doctors | 医生 |
| scheduledAt / startedAt / endedAt / invitedAt | 时间 |
| inviteMessage / declineReason | 邀请/拒绝 |
| reportId / reportStatus | 报告关联 |
| archivedAt / archivedBy / archivedVersion | 归档 |
| **feeType** | `free / paid` |
| **feeAmount** | 当前收费金额 |
| **feeConfirmedAmount** | 患者确认金额快照 |
| **feeConfirmedAt** | 患者确认时间 |
| **feeRevision** | 收费方案调整次数 |
| collaborationStatus | AI 协作工作流状态 |
| aiStep / aiRound / aiAnalysis | AI 协作进度 |
| stage | 阶段兼容字段 |
| messages / summaries / dispatches / finalOpinions | 医生工作区数据 |
| createdAt / updatedAt | 时间 |

AI 协作状态：

```text
idle
→ pending
→ analyzing
→ awaiting_review
→ confirmed
→ archived
awaiting_review → revising → analyzing → awaiting_review
```

当前数据库已通过 V002 增加 `mdt_consultation` 的收费、邀请、主诉、患者拒绝原因和 AI 协作字段，并在 `mdt_consultation_doctor` 增加医生拒绝原因。后续仍需由后端处理：

- 医生端工作区快照不直接作为数据库表；
- AI 中间分析 JSON 不单独建表，最终意见继续落在 `mdt_final_opinion`；
- 最终意见确认与 MDT 报告自动审核的跨表事务。

### 2.8 MDT 参与医生

前端字段：`task.doctors[]`。

每个医生：

- id、name、department、title、tone。

后端已有 `mdt_consultation_doctor`，可承载：

- 发起医生/参与医生；
- 参与状态；
- 邀请/响应/加入时间。

当前前端医生端参与者状态没有完整独立交互，数据库可用于后续扩展。

### 2.9 MDT 消息与 ASR

来源：`mdtStore.publicMessages`、`mdtStore.rawMessages`、页面 `messages`。

统一展示字段：

| 字段 | 说明 |
|---|---|
| id | 消息 ID |
| messageId | 页面去重键 |
| taskId | 会诊任务 |
| senderId | 发送者 ID |
| senderName | 发送者姓名 |
| senderRole | doctor / patient / ai / system |
| senderDepartment | 科室 |
| content | 当前文本 |
| **rawContent** | ASR 原始文本/修正前原文 |
| **contentOrigin** | `typed` / `asr` / `ai_public` / `corrected` |
| messageType | doctor_public / patient_public / ai_internal / ai_public / asr / asr_corrected |
| visibility | 可见范围 |
| **occurredAt** | 实际发言或语音时间 |
| createdAt | 入库时间 |
| agentName | AI 智能体名 |
| replyTo | 引用（页面） |

要求：

- 医生文字、AI 实际公开交流、ASR 原始转写都要保留；
- ASR 原文不能被人为修正覆盖；
- 修正文本与原始文本可同时读取；
- 不展示 AI 内部思维链；
- 发言人、实际发言时间可筛选和搜索。

当前数据库 `mdt_consultation_message` 已通过 V002 增加 `content_origin / raw_content / occurred_at`；AI 公开消息仍通过 `sender_type` 区分。

### 2.10 MDT 最终意见

前端工作区字段：

- id、taskId、version；
- status：待医生审核 / 审核中 / 已确认；
- source；
- content：病例摘要、专科意见、医生讨论、综合分析、风险、随访；
- reviewContent：医生审核版本；
- reviewedBy / reviewedAt / confirmedBy / confirmedAt；
- 多轮历史版本保留。

当前前端同时把最终意见保存在 `mdtStore.doctorWorkspace` 及同步回 `mdtStore.tasks`；报告确认后写入统一报告。

现有数据库有：

- `mdt_final_opinion`；
- `mdt_stage_summary`；
- `medical_report`。

应继续复用 `mdt_final_opinion`，不新增独立“最终意见历史表”。后续需确认前端最终意见字段与 `mdt_final_opinion` 的映射。

### 2.11 统一报告 Report

来源：`stores/reports.js`；持久化键 `medbuddy:report-store-v3`。

字段：

| 字段 | 说明 |
|---|---|
| reportId | 报告编号 |
| reportType | `ai_consultation / mdt_consultation` |
| patientId | 患者 |
| sourceId | 问诊/MDT 来源 |
| title | 标题 |
| department | 推荐科室 |
| status | `pending_review / reviewing / returned / approved / published` |
| version | 当前版本 |
| content | 摘要、章节、建议、结论、随访 |
| reviewerId | 当前审核医生 |
| preferredReviewerId | 待关联确认的意向审核医生 |
| reviewTaskId | 当前审核任务 |
| **reviewTasks[]** | 审核任务历史 |
| feeType | `platform / free / paid` |
| feeAmount | MDT 确认金额 |
| feeConfirmedAt | MDT 确认时间 |
| paymentOrderId | 当前订单 |
| reviewComment | 审核意见 |
| returnReason | 退回原因 |
| publishedAt | 开放时间 |
| history[] | 报告历史动作 |

报告状态：

```text
pending_review → reviewing → approved
                      └────→ returned → pending_review
```

`published` 保留为历史兼容状态。

### 2.12 报告审核任务 ReportReviewTask

前端：报告内嵌 `reviewTasks[]`，但概念上是独立任务。

字段：

| 字段 | 说明 |
|---|---|
| id | 任务 ID |
| reportId | 报告 |
| doctorId | 审核医生 |
| patientId | 患者 |
| status | `pending_accept / accepted / rejected / completed / cancelled` |
| outcome | `approved / returned` |
| createdAt | 创建时间 |
| acceptedAt | 接受时间 |
| completedAt | 完成时间 |
| closedAt | 关闭时间 |
| reason | 拒绝/关闭原因 |
| operator | 操作人 |

当前数据库已通过 V002 新增 `report_review_task`，保存审核任务、结果和完整历史。

规则：

- 同一报告同时最多一个活动任务；
- 更换医生时保留旧任务；
- 医生拒绝/超时/取消保留历史；
- 审核完成后任务不删除；
- AI 报告任务由患者选择审核医生触发；
- MDT 当前不创建审核任务，报告审核随最终意见确认完成。

### 2.13 支付订单 PaymentOrder

前端：`stores/billing.js`；持久化键 `medbuddy:billing-store-v1`。

字段：

| 字段 | 说明 |
|---|---|
| id / orderNo | 订单 ID/编号 |
| reportId | 报告 |
| reportType | AI/MDT |
| patientId | 患者快照 |
| reportTitle | 报告标题快照 |
| amount | 金额快照 |
| currency | 币种 |
| status | `pending / paid / closed / refunded` |
| priceSource | `ai_platform_price / mdt_confirmed_fee` |
| paymentChannel | 支付渠道 |
| paymentTradeNo | 交易号 |
| createdAt / paidAt / closedAt / refundedAt / updatedAt | 时间 |

订单规则：

- 同一报告允许历史订单；
- 同一报告最多一个待支付或已支付有效订单；
- 已支付订单不能重复支付；
- 关闭后可重新下单；
- 每次创建订单保存独立金额快照；
- 退款/关闭不改报告审核状态；
- 免费 MDT 不创建订单。

当前数据库已通过 V002 新增 `payment_order`，保存订单金额快照、状态、支付渠道和交易号。

### 2.14 AI 报告平台价格

前端：`billingStore.aiReportPrice`，默认 `19.90`，持久化在 `medbuddy:billing-store-v1`。

数据库可复用：

- `system_setting`；
- 建议 key：`ai_report.price`；
- 值建议使用最小货币单位，避免浮点。

当前数据库已有 `system_setting`，无需新增价格表。

### 2.15 审计日志 AuditLog

前端：`stores/audit.js`；持久化键 `medbuddy:audit-store-v1`。

字段：

- id、time、operator、role、module、action、target、result、ip、detail。

当前数据库已有 `audit_log`，字段可以承载新业务，但前端日志的 `module/action/operator` 字符串需要映射为后端枚举/账号 ID。

### 2.16 系统设置 SystemSetting

前端有：

- 基础设置、通知设置、安全策略；
- AI 报告价格。

当前数据库已有 `system_setting`。

---

## 3. 实体关系

```text
Account 1 ── 1 Patient
Account 1 ── 1 Doctor
Organization 1 ── N Department
Department 1 ── N Doctor
Patient N ── N Doctor (DoctorPatientRelation)

Patient 1 ── N AIConsultation
AIConsultation 1 ── N ConsultationMessage
AIConsultation 1 ── 0..1 Report

Patient 1 ── N MdtConsultation
MdtConsultation N ── N Doctor (MdtParticipant)
MdtConsultation 1 ── N MdtMessage
MdtConsultation 1 ── N MdtFinalOpinion
MdtConsultation 1 ── 0..1 Report

Patient 1 ── N Report
Doctor 1 ── N Report (current reviewer)
Report 1 ── N ReportReviewTask
Report 1 ── 0..1 PaymentOrder

UserId/Account 1 ── N AuditLog
Role N ── N Permission
SystemSetting 独立 key-value
```

---

## 4. 当前持久化与数据生命周期

| 数据 | 当前存储 | 刷新后 |
|---|---|---|
| 认证会话、账号、患者档案 | localStorage | 保留 |
| 主题、侧边栏 | localStorage | 保留 |
| 医患关系 | localStorage | 保留 |
| AI 问诊消息 | 页面内存 | 丢失 |
| 报告 | localStorage `report-store-v3` | 保留 |
| 报告审核任务 | 报告对象内 `reviewTasks` | 保留 |
| 支付订单、价格 | localStorage `billing-store-v1` | 保留 |
| MDT 任务、收费、消息、最终意见 | localStorage `mdt-store-v1` | 保留 |
| MDT 医生工作区快照 | localStorage `mdt-store-v1` | 保留 |
| 审计日志 | localStorage `audit-store-v1` | 保留 |
| 患者补充资料 | localStorage `mdt-store-v1` | 保留 |
| 附件 | 页面内存/文件名 | 丢失或失效 |
| 管理员用户/专家/权限 | 页面本地 Mock | 重置 |

---

## 5. 当前数据库与前端实体的对应

当前数据库已通过 V002 达到 27 张表，前端实体与数据库的对应关系如下：

1. `report_review_task`：已新增，保存 AI 报告审核任务和完整任务历史；MDT 报告不创建审核任务。
2. `payment_order`：已新增，保存订单金额快照、支付状态、支付渠道、交易号和活动订单唯一约束。
3. `mdt_consultation`：已增加 `fee_type / fee_amount / fee_confirmed_amount / fee_confirmed_at / fee_revision / invite_message / chief_complaint / patient_decline_reason / collaboration_status / ai_step / ai_round`。
4. `mdt_consultation_doctor`：已增加 `decline_reason`，医生拒绝原因不放在 MDT 主表。
5. `mdt_consultation_message`：已增加 `content_origin / raw_content / occurred_at`，普通文本、ASR 原始转写和人工修正分别保存。
6. `medical_report`：已增加 `preferred_reviewer_doctor_id / recommended_department_id`，并保留 `reviewer_doctor_id` 表示正式审核医生；报告访问结合审核状态、免费/收费和支付订单判断。
7. `system_setting`：已有表，可保存 `ai_report.price`；V002 不插入业务数据。
8. `audit_log`：已有表，继续承载新增业务动作。
9. `mdt_final_opinion` / `medical_report`：继续复用；MDT 最终意见确认同步完成 MDT 报告自动审核。
10. AI `aiAnalysis`、医生工作区快照、报告正文版本历史、支付流水尚未单独建表，属于后续扩展边界。

---

## 6. 仍存在的 Mock 重复与设计问题

1. 认证账号、患者、医生、管理员用户、专家申请 ID 未统一。
2. AI 问诊前端无主记录，消息和附件刷新丢失。
3. MDT 医生端 `doctorWorkspace` 与 `mdtStore.tasks` 存在过渡性双轨；已同步，但后续应由后端任务详情统一。
4. 旧 `mock/doctor/records.js` 仍保留但页面不用。
5. 报告审核 `reviewTasks` 目前仍内嵌在前端报告对象中；V002 已建 `report_review_task`，后端接入时需由报告对象迁移到独立表。
6. 报告 `history` 目前内嵌在前端报告中；后端关键审核历史由 `report_review_task` 和 `audit_log` 承载。
7. 管理员用户/专家/权限仍为本地 Mock，与认证和业务数据未完全联动。
8. 通知、文件、真实支付、实时视频均未接入。
9. 医生端 `doctorWorkspace` 中的 `aiAnalysis` 尚未单独落库，后续由后端任务详情或 AI 任务服务处理。

---

## 7. V002 落地后的剩余边界

V002 已完成：

- 新增 `report_review_task`、`payment_order`；
- 修改 `mdt_consultation`、`mdt_consultation_doctor`、`mdt_consultation_message`、`medical_report`；
- 最终数据库为 27 张表；
- 不修改 V001，不做历史数据回填。

仍需后续处理：

- AI 完整分析 JSON 和医生工作区快照不单独建表，由消息、最终意见和后端任务详情承载；
- 报告正文版本历史尚未单独建表，`medical_report.version` 只表示当前正文版本；
- 支付交易流水、真实支付渠道对账尚未实现；
- 报告审核任务超时、自动流转和通知尚未实现；
- 通知偏好、外部推送和审计不可变保护仍属于后续能力。

这些边界不影响当前 V002 的 27 表结构；后续扩展需要再增加迁移，不修改已执行的 V002。
