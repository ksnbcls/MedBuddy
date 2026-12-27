# MedBuddy 后端需求分析

> 更新时间：2026-12-19  
> 目标：为后续 Spring Boot + MySQL 实现提供业务能力、权限边界和前后端交互依据。  
> 当前状态：前端三端 Mock 业务闭环已基本完成；数据库已通过 V002 增量迁移达到 27 张表，包含报告审核任务、支付订单、MDT 收费/AI 协作和 ASR 字段。

---

## 1. 后端总体职责

后端应成为以下业务的唯一可信数据源：

1. 账号、角色、认证与会话；
2. 患者健康档案与病例；
3. 医生/科室/机构目录；
4. 医患关系申请、邀请与接受；
5. AI 问诊会话、消息、附件、报告；
6. AI 报告审核医生选择、审核任务、审核通过/退回/重新提交；
7. AI 报告平台统一定价与支付订单；
8. MDT 会诊任务、收费方案、患者确认、参与医生、消息、最终意见；
9. MDT 报告自动审核、免费开放/收费支付开放；
10. 报告正文、支付状态和患者访问权限的联合校验；
11. 附件存储与访问控制；
12. 通知、待办和 dashboard 统计；
13. 管理员用户、专家、权限、价格设置、订单查询和审计日志。

前端 Pinia Store 只能作为状态缓存，**不能作为真实权限或财务边界**。

---

## 2. 角色权限要求

### 2.1 患者

可访问：

- 本人账号、患者档案、健康档案、紧急联系人、通知偏好；
- 本人 AI 问诊会话、消息、报告；
- 本人报告审核进度、支付订单；
- 本人 MDT 邀请、收费方案、会诊任务、公开消息、补充资料；
- 本人 MDT 报告和订单；
- 本人医患关系申请和邀请；
- 本人报告正文：仅满足审核/支付/免费条件时；
- 本人通知。

禁止：

- 访问其他患者任何记录；
- 支付前查看 AI 报告或收费 MDT 报告完整正文；
- 查看未审核通过的报告正文；
- 查看 AI 内部推理、医生内部讨论、审核内部记录；
- 直接结束或归档医生创建的 MDT；
- 伪造审核状态、订单状态或支付成功；
- 修改 AI 报告平台价格。

### 2.2 医生/专家

可访问：

- 本人账号、医生资料、执业信息；
- 与本人 accepted 的医患关系患者；
- 本人发起/参与/被分配的 MDT；
- 会诊医生讨论、AI 公开协作内容、患者补充资料；
- 分配给本人的 AI 报告审核任务；
- 已由主治医生完成最终意见确认的 MDT 报告；
- 本人负责报告的内容和审核操作；
- 本人参与会诊的原始对话、ASR 记录和修正记录。

禁止：

- 查看无关联患者完整档案；
- 查看未分配给本人的 AI 报告并直接审核；
- 修改 AI 报告平台价格；
- 修改患者已确认的 MDT 收费金额；
- 代替患者确认收费方案或支付；
- 修改已开放报告正文；
- 绕过审核任务直接通过 AI 报告。

### 2.3 管理员

可访问：

- 用户管理、专家入驻审核；
- 角色/权限配置；
- 系统设置；
- AI 问诊报告统一价格；
- 支付订单列表、筛选、详情；
- 模拟关闭/退款；
- 审计日志；
- 平台统计。

建议：

- 管理员不能直接改写临床报告正文；
- 管理员订单退款/关闭必须写审计；
- 管理员不得通过管理系统绕过支付或审核状态直接开放报告。

### 2.4 数据范围

建议在角色上叠加数据范围：

- `SELF`：本人；
- `LINKED_PATIENTS`：本人关联患者；
- `MDT_PARTICIPANT`：本人参与 MDT；
- `ASSIGNED_REPORT`：分配给本人的审核任务；
- `REPORT_OWNER`：患者本人报告；
- `ADMIN_OPERATION`：管理员运营；
- `ALL`：仅在明确允许时使用。

---

## 3. 后端业务模块

### 3.1 认证与账号

能力：

- 患者登录/注册/找回密码；
- 医生、管理员登录；
- 密码哈希、状态校验、登录失败锁定；
- 当前用户 `GET /me`；
- 账号与 patient/doctor 身份映射；
- 管理员禁用账号后会话失效；
- 登录审计。

返回至少包含：

```text
accountId
role
name
patientId
doctorId
token
```

### 3.2 患者档案与病例

能力：

- 患者基本资料/健康档案/紧急联系人/通知偏好；
- 手机号、身份证脱敏；
- 患者病例列表、详情；
- 医生只可查看与本人存在关系或会诊关系的患者必要信息；
- 病例写入来源后续确认。

当前前端病例仍是只读静态，后端可先提供查询。

### 3.3 医生、科室与医患关系

能力：

- 医生目录、机构、科室、职称、擅长领域；
- 医生账号与医生实体绑定；
- 患者申请医生；
- 医生邀请患者；
- 医生接受/拒绝患者申请；
- 患者接受/拒绝医生邀请；
- 撤销申请/邀请；
- 查询我的医生、我的患者、收到的申请；
- 关系状态保持和历史查询；
- **医生接受患者关联后，自动生成对应 AI 报告的正式审核任务。**

规则：

- 同一患者-医生最多一条有效 pending/accepted 关系；
- accepted 才进入关联列表；
- 关联申请/接受动作写审计；
- 推荐医生不等于自动建立关系；
- 关联关系是 AI 报告审核医生的前置条件。

### 3.4 AI 问诊

能力：

- 创建问诊主记录；
- 保存患者/主智能体/专科智能体消息；
- 保存附件；
- 结束问诊；
- 生成待审核 AI 报告；
- 保存问诊摘要、建议、推荐科室；
- 查询本人历史问诊；
- 医生在审核时可查看必要病例摘要，不直接暴露患者内部对话以外的隐私内容。

关键要求：

- 报告 `sourceId` 应真实引用 `ai_consultation.id`；
- AI 不能直接审核通过或发布报告；
- AI 内部推理不能返回患者；
- 患者只能访问本人问诊。

### 3.5 AI 报告审核任务

能力：

- 患者选择审核医生；
- 已有 accepted 关联：直接创建审核任务；
- 没有关联医生：先发起关联申请，医生接受后创建任务；
- 医生接受任务/拒绝任务；
- 任务超时；
- 患者更换审核医生；
- 保留历史审核任务；
- AI 报告通过/退回；
- 退回后修改并重新提交；
- 审核通过后生成支付订单。

任务状态建议：

```text
0 pending_accept
1 accepted
2 rejected
3 completed
4 cancelled
outcome: approved / returned
```

规则：

- 一个报告同一时刻最多一个活动任务；
- 更换医生时关闭旧任务，新增任务；
- 旧任务不删除；
- 审核未通过不得生成支付订单；
- 医生拒绝任务不等同于报告审核驳回；
- 医生必须被分配给该报告或拥有该任务。

### 3.6 AI 报告价格与支付

能力：

- 管理员查询/设置 AI 报告统一价格；
- 医生端不存在修改价格接口；
- 审核通过后生成订单；
- 金额写入订单快照；
- 平台后续调价不影响已存在订单；
- 患者支付/模拟支付；
- 关闭未支付订单；
- 模拟退款；
- 订单查询、筛选、详情；
- 订单金额、状态和时间持久化。

订单状态：

```text
0 pending
1 paid
2 closed
3 refunded
```

规则：

- 一份报告允许历史订单；
- 同一报告最多一个待支付/已支付有效订单；
- 已支付订单不可重复支付；
- 支付成功与报告审核状态独立；
- 支付成功后报告是否可查看由审核 + 订单联合判断；
- 退款/关闭保留报告和订单记录；
- 订单金额来源需记录：AI 平台价 / MDT 患者确认金额；
- 免费 MDT 不创建订单。

### 3.7 统一报告

能力：

- 报告创建；
- 报告版本；
- AI 报告审核状态；
- MDT 报告自动审核；
- 患者报告列表；
- 患者报告详情；
- 医生报告详情；
- 审核意见/退回原因；
- 报告历史操作；
- 患者访问权限计算；
- 报告按来源关联 AI/MDT。

审核状态：

```text
0 pending_review
1 approved
2 returned
3 reviewing
```

说明：

- 现有数据库中的 `review_status` 编号沿用；
- `published` 不再是前端新流程的唯一开放条件；
- `published_at` 作为实际开放时间；
- 审核状态不能因支付/退款被修改。

### 3.8 MDT 会诊

能力：

- 创建 MDT 任务；
- 收费方式/金额；
- 患者邀请、收费确认；
- 患者重新确认收费；
- 医生调整收费；
- 参与医生；
- 会诊消息、公开消息、补充资料；
- AI 协作状态/阶段；
- 结束会诊；
- 最终意见；
- 报告生成；
- 归档；
- 会诊记录查询。

当前规则：

- 发起医生为主治医生；
- 患者接受邀请前必须明确确认收费方案；
- 免费也会记录确认时间；
- 收费金额在患者确认后不可直接修改；
- 调价必须取消原确认并让患者重新确认；
- 未确认收费不能进入会诊室、不能结束会诊；
- 最终意见只能由主治医生确认；
- 确认最终意见时同时完成 MDT 报告审核；
- MDT 不重复走报告审核任务；
- 收费报告待支付，免费报告直接开放；
- 归档不得删除报告和订单。

### 3.9 MDT 原始记录与 ASR

需要保存：

- 医生文字消息；
- 患者消息；
- AI 公开交流；
- ASR 原始转写；
- 人工修正文本；
- 发言人；
- 实际发言时间；
- 原始文本不被修正覆盖；
- 任务、可见性、发送者角色；
- 不向患者返回 AI 内部思维链。

前端字段：

```text
contentOrigin: typed / asr / ai_public / corrected
rawContent
occurredAt
content
```

后端建议：

- `content_origin` 区分手动输入/ASR 原文/人工修正/AI 公开；
- `raw_content` 保存 ASR 或修正前原文；
- `occurred_at` 保存实际发言时间；
- 保留 `created_at` 入库时间；
- 不为 ASR 建立独立表。

### 3.10 支付订单、报告访问和退款

报告可见条件：

- AI 报告：
  - 报告属于当前患者；
  - 审核通过；
  - 有效订单已支付。
- 免费 MDT：
  - 报告属于当前患者；
  - 审核通过；
  - 收费方案为免费。
- 收费 MDT：
  - 报告属于当前患者；
  - 审核通过；
  - 有效订单已支付。

退款/关闭：

- 报告仍保留；
- 订单仍保留；
- 不再满足完整报告访问条件；
- 审核状态不因退款/关闭改变。

### 3.11 通知、附件和 dashboard

通知：

- 会诊邀请；
- 收费方案变更要求重新确认；
- 报告审核任务分配；
- 医生拒绝审核任务；
- 支付成功；
- 报告开放/退回；
- 订单关闭/退款；
- 审核任务超时；
- 专家审核等。

附件：

- 复用 `file_resource`；
- 文件二进制外部存储；
- 业务表保存 file id；
- 患者、医生、管理员下载权限由后端校验。

Dashboard：

- 替换医生工作台、患者首页的静态数字；
- 使用真实报告/会诊/待办统计；
- 当前前端仍未完全联动。

---

## 4. 关键接口需求

以下是建议接口，当前前端未接入后端。

### 4.1 认证与用户

- `POST /api/auth/login`
- `POST /api/auth/register`
- `POST /api/auth/forgot-password`
- `GET /api/auth/me`
- `GET /api/admin/users`
- `POST /api/admin/users`
- `PUT /api/admin/users/{id}`
- `GET /api/admin/permissions`
- `PUT /api/admin/permissions`

### 4.2 患者/医生/关系

- `GET /api/patients/me`
- `PUT /api/patients/me`
- `GET /api/doctors/recommendations?department=&patientId=`
- `GET /api/doctor-relations?patientId=`
- `GET /api/doctor-relations/received?doctorId=`
- `POST /api/doctor-relations`
- `POST /api/doctor-relations/{id}/accept`
- `POST /api/doctor-relations/{id}/reject`
- `POST /api/doctor-relations/{id}/cancel`
- `GET /api/patients/{id}/cases`

### 4.3 AI 问诊与报告

- `POST /api/ai-consultations`
- `GET /api/ai-consultations/{id}`
- `POST /api/ai-consultations/{id}/messages`
- `POST /api/ai-consultations/{id}/end`
- `GET /api/reports?patientId=&type=&status=`
- `GET /api/reports/{id}`
- `POST /api/reports/{id}/reviewer-request`
- `GET /api/reports/{id}/review-tasks`
- `GET /api/review-tasks?doctorId=&status=`
- `POST /api/review-tasks/{id}/accept`
- `POST /api/review-tasks/{id}/reject`
- `POST /api/reports/{id}/review/approve`
- `POST /api/reports/{id}/review/return`
- `POST /api/reports/{id}/resubmit`

### 4.4 支付与订单

- `GET /api/system-settings/ai-report-price`
- `PUT /api/system-settings/ai-report-price`
- `GET /api/orders?type=&status=&start=&end=&keyword=`
- `GET /api/orders/{id}`
- `POST /api/orders/{id}/pay`
- `POST /api/orders/{id}/close`
- `POST /api/orders/{id}/refund`
- `GET /api/reports/{id}/payment-order`

### 4.5 MDT

- `POST /api/mdt/tasks`
- `GET /api/mdt/tasks`
- `GET /api/mdt/tasks/{id}`
- `POST /api/mdt/tasks/{id}/accept`
- `POST /api/mdt/tasks/{id}/decline`
- `POST /api/mdt/tasks/{id}/fee-confirm`
- `PUT /api/mdt/tasks/{id}/fee`
- `POST /api/mdt/tasks/{id}/messages`
- `POST /api/mdt/tasks/{id}/supplements`
- `POST /api/mdt/tasks/{id}/final-opinion`
- `POST /api/mdt/tasks/{id}/final-opinion/confirm`
- `POST /api/mdt/tasks/{id}/archive`
- `GET /api/mdt/tasks/{id}/raw-messages`
- `GET /api/mdt/tasks/{id}/record`

### 4.6 审计与文件

- `GET /api/audit-logs?module=&result=&keyword=`
- `GET /api/audit-logs/{id}`
- `POST /api/files`
- `GET /api/files/{id}`
- `POST /api/notifications`
- `GET /api/notifications`
- `PUT /api/notifications/{id}/read`

---

## 5. 关键一致性与并发要求

### 5.1 审核任务

- 报告同一时刻最多一个活动任务；
- 医生接受任务幂等；
- 患者换医生时旧任务取消、新任务创建在同一事务完成；
- 历史任务不能物理删除；
- 医生无权处理其他医生任务。

### 5.2 支付订单

- 同一报告最多一个 pending/paid 有效订单；
- 同一报告允许历史 closed/refunded 订单；
- 订单创建使用平台价快照或 MDT 确认金额快照；
- 支付回调幂等；
- 已支付订单重复回调不得重复记账；
- 退款/关闭不删除报告和历史订单；
- 平台调价不影响已创建订单。

### 5.3 MDT

- 收费确认和患者参与接受在同一事务中完成；
- 免费 MDT 也保存确认时间；
- 调价清空旧确认的状态和重新确认的时间都要保留；
- 最终意见确认与报告审核状态同步；
- 免费报告审核确认后可直接开放；
- 收费报告必须支付成功后开放；
- 医生确认最终意见不创建重复审核任务；
- 取消/归档/报告/订单必须遵循状态机。

### 5.4 报告访问

- 后端返回正文前重新校验患者、审核、收费/订单；
- 不能用前端按钮隐藏代替后端权限；
- `published_at` 不能单独作为开放依据；
- 支付状态不由报告表重复保存；
- 退款/关闭后访问条件失效。

---

## 6. 需要进一步确认的问题

1. AI 报告平台价格是否允许 0 元（免费 AI 报告）；当前前端默认 `¥19.90`。
2. MDT 收费调整是否需要单独通知患者、是否需要撤销原确认的历史记录。
3. 报告审核任务超时是否需要后台定时任务。
4. 医生拒绝审核任务后，报告是否自动回到患者可重新选择状态。
5. 报告驳回是退回修改后继续同一任务，还是完成旧任务并新建任务。
6. MDT 最终意见确认与报告审核是否完全合并，当前前端已按合并实现。
7. `published` 状态是否继续保留，还是只作为旧数据兼容状态。
8. 管理员退款是否需要真实支付渠道对接，当前仅模拟。
9. 支付订单是否需要保存 `patient_id`、`report_type`、`report_title` 快照。
10. `report_review_task` 是否需要独立表，还是继续内嵌报告 JSON；当前前端已表现为独立任务模型。
11. 是否需要把 MDT AI 协作状态持久化到数据库，当前前端使用 `collaborationStatus/aiStep/aiRound`。
12. 审计日志的操作人、模块、动作如何与现有 `audit_log` 枚举和账号体系对应。

---

## 7. 建议实施顺序

1. 先统一账号/医生/患者/关系 ID 与权限边界；
2. 补齐 AI 问诊主记录、消息和附件；
3. 接入医患关系申请/接受，并实现审核任务创建；
4. 实现 AI 报告审核任务、通过/退回/重提；
5. 实现平台价格、支付订单、支付/退款/关闭；
6. 实现 MDT 收费方案、患者确认、调价重新确认；
7. 实现 MDT 最终意见确认与报告自动审核；
8. 实现报告访问联合校验；
9. 持久化 MDT 原始对话/ASR；
10. 接入管理员订单、价格、审计和通知；
11. 替换医生/患者首页和工作台静态统计。

---

## 8. 验收底线

- 患者不能通过任何接口获取本人未满足开放条件的报告正文；
- 医生不能修改 AI 报告价格；
- 医生不能处理非本人审核任务；
- 未确认收费方案的患者不能开始/结束 MDT；
- 医生不能直接修改已确认的 MDT 收费金额；
- 一个 MDT 最终意见确认只产生一次报告审核结果；
- 支付订单金额快照不被后续调价修改；
- 免费 MDT 不产生订单；
- 退款/关闭保留医疗报告和历史订单；
- 审核、支付、报告访问状态分别管理；
- 所有关键操作写审计；
- 所有患者数据查询带归属与权限校验。
