# MedBuddy 数据库设计说明书

**项目名称：** MedBuddy 多智能体问诊助手  
**数据库名称：** `medbuddy`  
**数据库类型：** MySQL  
**目标版本：** MySQL 8.0.16  
**字符集：** `utf8mb4`  
**默认排序规则：** `utf8mb4_unicode_ci`  
**存储引擎：** InnoDB  
**当前表数量：** 27 张  
**当前迁移版本：** V002



## 目录

- [第一章 数据库设计概述](#第一章数据库设计概述)
- [第二章 数据库总体设计思路](#第二章数据库总体设计思路)
- [第三章 数据库模块划分](#第三章数据库模块划分)
- [第四章 数据库表结构设计](#第四章数据库表结构设计)
- [第五章 数据库表之间的关系](#第五章数据库表之间的关系)
- [第六章 核心业务数据流程](#第六章核心业务数据流程)
- [第七章 重要字段与状态字典](#第七章重要字段与状态字典)
- [第八章 数据库约束和安全设计](#第八章数据库约束和安全设计)
- [第九章 数据库索引设计说明](#第九章数据库索引设计说明)
- [第十章 数据库初始化与迁移说明](#第十章数据库初始化与迁移说明)
- [第十一章 数据库设计总结](#第十一章数据库设计总结)
- [附录 A 待确认事项与文档边界](#附录-a-待确认事项与文档边界)
- [附录 B 数据库对象命名清单与自检](#附录-b-数据库对象命名清单与自检)

---

# 第一章 数据库设计概述

## 1.1 项目业务背景

MedBuddy 是一个面向患者、医生和管理员的多智能体 AI 问诊助手。系统将 AI 问诊、MDT 多学科会诊、医患沟通、医疗报告审核和医疗数据管理整合到同一平台，目标不是替代医生诊断，而是提供病例整理、辅助分析、协作沟通和报告流转能力。

项目主要服务三类用户：

1. **患者**：维护健康档案和病例，发起 AI 问诊，选择审核医生并支付解锁报告，与医生建立医患关系，参与 MDT 会诊并确认收费方案。
2. **医生**：管理关联患者，发起或参与 MDT 会诊，进行会诊沟通，确认收费方案和最终意见，审核 AI 问诊报告，维护个人资料。
3. **管理员**：管理账号、角色权限、医生专家信息、系统设置，管理 AI 报告价格和支付订单，并审计关键管理操作。

核心业务链路包括：

- 账号与 RBAC 权限；
- 医疗机构和科室；
- 医生、患者及多点执业；
- 患者档案与病例；
- 医患关系；
- AI 多智能体问诊；
- MDT 会诊任务、参与、收费确认和 AI 协作；
- MDT 沟通消息与 ASR 原始对话；
- 医疗报告审核、审核任务和支付解锁；
- AI 报告平台定价与支付订单；
- 文件元数据；
- 站内通知；
- 管理员审计；
- 系统设置。

## 1.2 数据库在系统中的作用

数据库承担以下职责：

- 保存账号、角色、权限和用户身份映射；
- 保存患者、医生、机构、科室等主数据；
- 保存患者健康档案、病例、医患关系；
- 保存 AI 问诊会话和完整消息；
- 保存 MDT 会诊任务、参与状态、工作流阶段、收费确认、AI 协作状态、阶段性总结和最终意见；
- 保存 MDT 原始对话、ASR 原始转写和人工修正文本；
- 保存统一医疗报告及审核状态；
- 保存报告审核任务、审核结果和审核历史；
- 保存 AI 报告价格来源、支付订单、金额快照和支付状态；
- 保存附件元数据和外部存储标识；
- 保存通知、审计和系统运行参数。

数据库不负责：

- 实时音视频流；
- AI 模型训练和推理；
- 文件二进制内容；
- 短信、邮件和第三方推送；
- 前端页面状态。

## 1.3 数据库设计目标

1. **完整支撑业务主链路**：患者、医生、管理员从登录到业务闭环所需的数据都能落库。
2. **保证关键关系完整**：用主键、外键、唯一约束维护实体关系，避免孤儿记录和重复关系。
3. **支持状态流转**：AI 问诊、MDT 会诊、收费确认、报告审核任务、支付订单、通知阅读等业务通过状态字段和 CHECK 表达。
4. **兼顾查询性能**：围绕患者时间线、会诊消息、报告列表、审核任务、支付订单、通知未读和审计查询建立组合索引。
5. **控制复杂度**：在关系模型、JSON 和关联表之间做取舍，不为了理论规范过度拆表。
6. **适配 MySQL 8.0.16**：使用该版本稳定支持的 JSON、CHECK、生成列、外键和唯一索引。

## 1.4 数据库设计范围

本数据库覆盖当前 13 个初始化模块和 V002 增量迁移，共 27 张表：

- 账号与权限；
- 机构与科室；
- 医生与患者；
- 患者健康档案与病例；
- 医患关系；
- AI 问诊；
- MDT 会诊及工作流；
- MDT 会诊沟通；
- 医疗报告；
- 文件资源；
- 消息通知；
- 管理员审计；
- 系统设置；
- 报告审核任务；
- AI 报告定价与支付订单；
- MDT 收费、AI 协作和 ASR 原始消息。

不包含：

- 检查检验、影像、处方等独立医疗业务；
- 报告正文版本表；
- 独立支付流水表；
- 独立专家申请表；
- 独立 AI 分析运行表；
- MDT 调度表；
- 患者补充资料明细表；
- 视频会议信令和媒体表。

## 1.5 技术选型与原因

### MySQL 8.0.16

选择 MySQL 作为关系型数据库，原因包括：

- 项目业务实体关系明确，适合关系模型；
- 医疗数据需要事务、外键和唯一约束；
- 项目已有 Spring Boot + MySQL 技术路线；
- MySQL 8.0.16 原生支持 JSON、CHECK、生成列，满足当前设计；
- InnoDB 支持事务、行级锁、外键和崩溃恢复。

### InnoDB

所有表使用 InnoDB，原因是：

- 需要事务保证 MDT + 报告等跨表业务；
- 需要外键保护历史医疗数据；
- 需要行级锁支持并发会诊和报告审核；
- 需要较好的并发读写能力。

### utf8mb4 / utf8mb4_unicode_ci

- 中文姓名、科室、报告正文需要完整 Unicode；
- emoji 和部分特殊字符需要 `utf8mb4`；
- `utf8mb4_unicode_ci` 用于常规业务文本的大小写不敏感排序和比较；
- 文件 `storage_key` 单独使用 `utf8mb4_bin`，保证对象存储 key 区分大小写。

---

# 第二章 数据库总体设计思路

## 2.1 关系型数据库设计

系统存在大量明确的一对一、一对多和多对多关系：

- 一个账号最多对应一个医生资料或一个患者资料；
- 一个患者可以有多条病例、多次 AI 问诊、多次 MDT 会诊；
- 一个医生可以参与多场 MDT；
- 一个角色拥有多个权限；
- 一个账号可以有多个角色；
- 一份报告只能来自一次 AI 问诊或一次 MDT 会诊。

这些关系适合使用关系表、主键、外键和唯一约束表达。对于高频查询的关联字段建立组合索引，而不是把所有关系塞进 JSON。

## 2.2 模块化设计

SQL 文件按业务域拆分，而不是按页面拆分：

- 账号权限独立，避免每个业务模块重复实现登录和角色；
- 机构科室独立，供医生执业关系和病例引用；
- 医生患者独立，作为所有医疗业务的主体；
- AI 问诊、MDT、报告分别独立，避免报告表变成所有业务的大杂烩；
- 报告审核任务、支付订单作为报告审核和访问的增量子模块，通过 V002 独立补充；
- 通知、审计、系统设置独立，作为平台能力。

模块化的好处：

- 初始化顺序明确；
- 外键依赖清晰；
- 单模块修改不影响其他模块；
- 便于后端按模块拆分 Service。

## 2.3 规范化与适度反规范化

### 使用主键和外键

每张表使用 `BIGINT UNSIGNED AUTO_INCREMENT` 主键，保证稳定标识。业务编号（如 `account_no`、`doctor_no`、`consultation_no`、`report_no`）只作为唯一业务键，不作为外键目标。

使用外键保证：

- 医生属于真实账号；
- 患者属于真实账号；
- 病例、问诊、会诊、报告不会引用不存在的患者或医生；
- 删除主数据时不会留下孤儿业务记录。

### 使用关联表表达多对多

- `account_role`：账号与角色；
- `role_permission`：角色与权限。

关联表使用复合唯一键避免重复授权，同时保留代理主键 `id`，便于后续审计和扩展。

### 为什么部分业务使用 JSON

JSON 用于以下场景：

- 健康档案的过敏史、慢病史、手术史；
- 病例的症状、用药、随访；
- 医生擅长领域；
- 医疗报告正文；
- MDT 阶段总结；
- MDT 最终综合意见；
- 审计详情；
- 系统配置值。

这些内容的结构可能随业务变化，且通常按整份读取而不是按子字段高频过滤，因此使用 JSON 比建立大量子表更合适。

### 避免重复保存账号和人员信息

- 不把账号姓名、角色重复写入每个业务表；
- 医生、患者通过 `account_id` 关联统一账号；
- 操作人、审核人、确认人只保存医生或账号 ID；
- 审计日志不重复保存操作人姓名和角色，避免人员信息变化后历史日志失真。

### 没有为了理论规范过度拆表

- 患者健康档案使用一张表 + JSON，而不是过敏、慢病、手术各建一张表；
- 报告正文使用 JSON，而不是报告章节表 + 条目表；
- 通知使用一张表，不建通知分类表；
- 系统设置使用 key-value，不为每个设置项建一列或建多张表。

## 2.4 状态管理设计

### 为什么需要状态字段

医疗业务存在明显生命周期：

- 会诊从待开始到进行中、已完成、已取消，AI 协作状态从 idle 到 confirmed；
- 报告从待审核到审核中、通过或退回；
- 报告审核任务从待接受到接受、拒绝、完成或取消；
- 支付订单从待支付到支付成功、关闭或退款；
- MDT 收费方案从待患者确认到已确认，医生调价后重新待确认；
- 通知从已创建到已读、逻辑删除；
- 医生参与会诊从待接受、已接受、已加入、已参加、缺席。

状态字段使系统能够表达业务阶段，而不是只靠时间或前端推断。

### 会诊整体状态、工作流阶段与 AI 协作分开

`mdt_consultation.status`：

- 0 待开始；
- 1 进行中；
- 2 已完成；
- 3 已取消。

`mdt_consultation.stage`：

- 1 病例整理与任务分配；
- 2 专科独立分析；
- 3 多方讨论与互动；
- 4 阶段性总结；
- 5 综合意见与医生确认。

`mdt_consultation.collaboration_status`：

- 0 idle；
- 1 pending；
- 2 analyzing；
- 3 awaiting_review；
- 4 revising；
- 5 confirmed。

归档继续由 `archived_at`、`archived_by`、`archived_version` 表达，不增加 archived 状态值。

这些维度不能混用：

- 会诊可能处于“进行中”且工作流在阶段 3；
- 会诊可能“已完成”但尚未归档；
- 会诊可能已归档，归档状态由三个 archived 字段表达，而不是把 `status` 改成“已归档”；
- AI 协作状态为 `confirmed` 不等于已归档；
- `stage` 保留为旧工作流阶段字段，AI 协作的展示步骤继续由 `ai_step / ai_round` 补充。

### 报告审核状态、审核任务与访问条件分开

`medical_report.review_status` 表达审核状态：

- 0 待审核；
- 1 审核通过；
- 2 审核退回/驳回；
- 3 审核中。

`report_review_task` 表达审核任务：

- 0 pending_accept；
- 1 accepted；
- 2 rejected；
- 3 completed；
- 4 cancelled。

`report_review_task.outcome` 仅在 completed 时使用：

- 1 approved；
- 2 returned。

审核医生字段分开保存：

- `reviewer_doctor_id`：当前正式审核医生；
- `preferred_reviewer_doctor_id`：患者意向审核医生。

报告审核任务通过 `active_report_id` 生成列和唯一索引，保证同一报告同时最多一个活动任务；历史任务继续保留。

`published_at` 不再作为唯一的开放或访问判断条件，主要用于记录患者首次满足开放条件的时间。当前报告访问规则为：

- AI 问诊报告：审核通过且存在有效 paid 订单；
- 免费 MDT 报告：审核通过且 `fee_type=0`；
- 收费 MDT 报告：审核通过且存在有效 paid 订单；
- 支付成功本身不改变报告审核状态。

`payment_order` 状态独立维护：

- 0 pending；
- 1 paid；
- 2 closed；
- 3 refunded。

### 为什么使用 CHECK

CHECK 用于保证单行字段的状态组合合法，例如：

- 已读必须有 `read_at`；
- 未读必须无 `read_at`；
- 已删除必须有 `deleted_at`；
- 已归档必须有归档人、时间和版本；
- 待审核报告的审核字段必须为空；
- 审核通过必须有审核人和审核时间；
- `report_review_task` 的 completed 必须有 `completed_at`、`closed_at` 和 outcome；
- `report_review_task` 的 rejected/cancelled 只能有 `closed_at`；
- 支付订单状态必须与支付、关闭、退款时间组合一致；
- MDT 免费金额必须为 0，收费金额必须大于 0；
- MDT 确认金额必须与确认时间成对出现，且等于当前 `fee_amount`；
- 患者拒绝原因必须与 `patient_participation=3` 对应；
- 医生拒绝原因必须与 `participation_status=2` 对应；
- ASR 和人工修正消息必须有非空 `raw_content` 且为文本消息。

CHECK 不能替代跨表权限校验，但可以在数据库层拦截大量明显非法的字段组合。

## 2.5 数据一致性设计

### 主键

防止重复记录，并为外键、索引和业务引用提供稳定标识。

### 外键

保证引用完整性：

- 报告不能引用不存在的患者或医生；
- 会诊不能引用不存在的患者；
- 消息不能引用不存在的会诊；
- 文件不能引用不存在的消息。

### 唯一约束

防止业务重复：

- 一个账号只能有一个医生资料；
- 一个医生与患者最多一条医患关系；
- 一个 AI 问诊或 MDT 会诊最多一份报告；
- 同一会诊的阶段总结/最终意见版本号唯一；
- 同一会诊内消息顺序号唯一；
- 文件存储标识唯一；
- 同一报告同时最多一个活动审核任务；
- 同一报告同时最多一笔活动支付订单；
- 订单编号唯一，支付交易号在非空时唯一。

活动唯一性通过生成列 `active_report_id` + 唯一索引实现：审核任务在 pending_accept/accepted、支付订单在 pending/paid 时生成列等于 `report_id`，其余状态为 NULL；历史任务和历史订单因 NULL 不阻塞唯一索引。审核任务、支付订单和报告审核状态仍由后端事务协同维护。

### CHECK

保证字段级组合合法，尤其是状态与时间字段的对应关系。

### 索引

提升列表、时间线、消息顺序、未读统计和审计检索性能，同时为外键提供索引支持。

### 事务

数据库之外的业务一致性由 Spring Boot Service 层完成，例如：

- 创建 MDT 主表和发起医生记录同事务；
- MDT 患者收费确认、任务参与状态和确认金额同事务；
- 医生调价清除确认状态、增加 `fee_revision` 同事务；
- 最终意见确认、MDT 报告自动审核和免费报告开放同事务；
- 报告审核通过、审核任务完成和支付订单创建同事务；
- 报告退回、审核任务完成和报告状态回退同事务；
- 患者更换审核医生时，旧任务取消和新任务创建同事务；
- 支付回调幂等更新支付订单；
- 创建通知与业务事件同事务；
- 归档和最终意见确认同事务。

## 2.6 JSON 字段设计

当前 JSON 字段及用途：

| 表 | 字段 | 用途 |
|---|---|---|
| `doctor` | `specialties` | 医生擅长领域数组 |
| `patient_health_profile` | `allergies` | 过敏史 |
| `patient_health_profile` | `chronic_diseases` | 慢性病 |
| `patient_health_profile` | `medical_history` | 既往病史 |
| `patient_health_profile` | `surgeries` | 手术史 |
| `patient_case` | `symptoms` | 症状 |
| `patient_case` | `medications` | 用药 |
| `patient_case` | `follow_ups` | 随访 |
| `mdt_stage_summary` | `content` | 阶段总结正文 |
| `mdt_final_opinion` | `content` | AI 原始综合意见 |
| `mdt_final_opinion` | `review_content` | 医生审核后的综合意见 |
| `medical_report` | `report_content` | 报告正文 |
| `audit_log` | `detail` | 非敏感操作详情 |
| `system_setting` | `setting_value` | 配置值 |

设计原则：

- JSON 只保存结构化但不需要高频独立查询的业务内容；
- 需要外键、唯一约束、状态约束的内容仍使用普通列；
- 数据库保证 JSON 语法合法，具体键和值由后端 DTO/JSON Schema 校验；
- 不使用 JSON 默认值表达式；
- 需要按 JSON 内部字段筛选时，由后端评估是否增加生成列或独立表。

# 第三章 数据库模块划分

当前初始化脚本为 `01—13`，创建 25 张基础表；V002 增量迁移新增 `report_review_task`、`payment_order` 两张表，并修改 4 张现有表，当前数据库共 27 张表。`database/migrations/V001_p0_p1_hardening.sql` 是旧库升级的历史迁移脚本，不是独立业务模块。

| 模块编号 | SQL 文件 | 模块职责 | 包含表 | 主要关联 |
|---|---|---|---|---|
| 01 | `01_account_permission.sql` | 统一账号、角色、权限和 RBAC 关联 | `account`、`role`、`permission`、`account_role`、`role_permission` | 医生、患者、管理员、审计、通知、系统设置 |
| 02 | `02_organization_department.sql` | 医疗机构和两级科室 | `organization`、`department` | 医生执业关系、病例科室 |
| 03 | `03_doctor_patient.sql` | 医生、患者基本资料和多点执业 | `doctor`、`doctor_affiliation`、`patient` | 账号、机构、科室、所有医疗业务 |
| 04 | `04_patient_profile_case.sql` | 患者健康档案和病例 | `patient_health_profile`、`patient_case` | 患者、医生、科室 |
| 05 | `05_doctor_patient_relation.sql` | 医患关系申请、邀请和建立 | `doctor_patient_relation` | 医生、患者 |
| 06 | `06_ai_consultation.sql` | AI 多智能体问诊会话和消息 | `ai_consultation`、`ai_consultation_message` | 患者、文件、报告 |
| 07 | `07_mdt_consultation.sql` | MDT 任务、医生参与、阶段总结、最终意见 | `mdt_consultation`、`mdt_consultation_doctor`、`mdt_stage_summary`、`mdt_final_opinion` | 患者、医生、报告、消息 |
| 08 | `08_mdt_consultation_message.sql` | MDT 沟通消息、可见性和审核 | `mdt_consultation_message` | MDT、医生、患者、文件 |
| 09 | `09_medical_report.sql` | 统一 AI/MDT 报告、审核状态和访问控制 | `medical_report` | AI 问诊、MDT、医生、患者 |
| 10 | `10_file_resource.sql` | AI/MDT 消息附件元数据 | `file_resource` | AI 消息、MDT 消息 |
| 11 | `11_message_notification.sql` | 站内通知、已读和逻辑删除 | `message_notification` | 账号及多态业务记录 |
| 12 | `12_audit_log.sql` | 管理员关键操作审计 | `audit_log` | 账号及多态业务对象 |
| 13 | `13_system_setting.sql` | 管理员可在线修改的全局运行参数 | `system_setting` | 账号 |
| V002 | `V002_business_workflow.sql` | 报告审核任务、支付订单、MDT 收费与 AI 协作、ASR 消息、报告意向审核与推荐科室 | 新增 `report_review_task`、`payment_order`；修改 `mdt_consultation`、`mdt_consultation_doctor`、`mdt_consultation_message`、`medical_report` | 报告、医生、科室、MDT、账号 |

模块划分原则：

- 账号权限是基础设施，最先创建；
- 机构科室先于医生执业和病例；
- 医生患者先于 AI、MDT、报告；
- MDT 主表先于 MDT 消息和总结；
- AI/MDT 先于统一报告；
- 文件依赖 AI/MDT 消息；
- 通知、审计、系统设置依赖账号；
- 报告审核任务和支付订单作为报告审核、报告访问的增量能力，通过 V002 迁移补充。

---

# 第四章 数据库表结构设计

本章按实际模块顺序介绍 27 张表。字段信息以 `01—13` 初始化 DDL 和 V002 增量迁移 DDL 为依据。  
字段“是否为空”中，“否”表示 `NOT NULL`；“是”表示允许 `NULL`。  
默认值中的 `CURRENT_TIMESTAMP` 表示数据库当前时间。

## 4.1 `account`：统一账号表

### 1. 表的用途

保存患者、医生、管理员的统一登录账号。具体身份由 `account_role` 关联的角色决定，不在账号表重复保存角色。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 账号主键 |
| `account_no` | VARCHAR(32) | 否 | 无 | UK | 账号业务编号 |
| `username` | VARCHAR(64) | 否 | 无 | UK | 登录用户名 |
| `phone` | VARCHAR(20) | 是 | NULL | UK | 手机号，可为空但唯一 |
| `email` | VARCHAR(128) | 是 | NULL | UK | 邮箱，可为空但唯一 |
| `password_hash` | VARCHAR(255) | 否 | 无 | - | 密码哈希，禁止明文 |
| `display_name` | VARCHAR(64) | 否 | 无 | - | 显示姓名/昵称 |
| `status` | TINYINT UNSIGNED | 否 | 1 | - | 0 禁用、1 启用、2 锁定 |
| `last_login_at` | DATETIME | 是 | NULL | - | 最后登录时间 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`account_no`、`username`、`phone`、`email`；
- 普通：`status`、`created_at`。

### 4. 外键关系

无外键。账号是被其他模块引用的主体。

### 5. CHECK 约束

当前 DDL 没有为 `status` 增加 CHECK，0/1/2 的合法性由后端和权限层控制。

### 6. 业务规则

- 患者、医生、管理员共用一个账号体系；
- 密码只保存哈希；
- 手机号、邮箱为空时必须写 SQL `NULL`，不要写空字符串，否则会与唯一索引冲突；
- 账号的业务身份由 `account_role` 决定；
- 账号状态由后端登录和权限校验使用。

## 4.2 `role`：角色表

### 1. 表的用途

保存 RBAC 角色，例如患者、医生/专家、管理员。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 角色主键 |
| `role_code` | VARCHAR(50) | 否 | 无 | UK | 角色编码 |
| `role_name` | VARCHAR(64) | 否 | 无 | - | 角色名称 |
| `description` | VARCHAR(255) | 是 | NULL | - | 角色说明 |
| `is_system` | TINYINT UNSIGNED | 否 | 0 | - | 是否内置角色，0 否、1 是 |
| `status` | TINYINT UNSIGNED | 否 | 1 | - | 0 禁用、1 启用 |
| `sort_order` | INT | 否 | 0 | - | 展示排序 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`role_code`；
- 普通：`status`、`sort_order`。

### 4. 外键关系

无外键。

### 5. CHECK 约束

无数据库 CHECK。`is_system` 和 `status` 的取值由后端控制。

### 6. 业务规则

- 内置角色建议至少包含 `patient`、`doctor`、`admin`；
- 角色停用由后端校验；
- 角色不物理删除，避免破坏历史账号角色。

## 4.3 `permission`：权限表

### 1. 表的用途

保存“模块 + 操作”的权限项，例如报告审核、患者档案查看。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 权限主键 |
| `permission_code` | VARCHAR(100) | 否 | 无 | UK | 权限编码 |
| `permission_name` | VARCHAR(100) | 否 | 无 | - | 权限名称 |
| `module_code` | VARCHAR(50) | 否 | 无 | - | 模块编码 |
| `module_name` | VARCHAR(64) | 否 | 无 | - | 模块名称 |
| `action_code` | VARCHAR(32) | 否 | 无 | - | 操作编码 |
| `description` | VARCHAR(255) | 是 | NULL | - | 权限说明 |
| `status` | TINYINT UNSIGNED | 否 | 1 | - | 0 禁用、1 启用 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`permission_code`；
- 普通：`module_code`、`status`。

### 4. 外键关系

无外键。

### 5. CHECK 约束

无数据库 CHECK。`status` 由后端控制。

### 6. 业务规则

- 一条权限表示一个模块操作；
- 权限编码由后端初始化，不在本表固化枚举；
- 角色与权限通过 `role_permission` 关联。

## 4.4 `account_role`：账号角色关联表

### 1. 表的用途

实现账号与角色的多对多关系，是 RBAC 的身份入口。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 关联主键 |
| `account_id` | BIGINT UNSIGNED | 否 | 无 | FK → `account.id` | 账号 |
| `role_id` | BIGINT UNSIGNED | 否 | 无 | FK → `role.id` | 角色 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 分配时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(account_id, role_id)`；
- 普通：`role_id`。

### 4. 外键关系

- `account_id → account.id`，删除 RESTRICT，更新 CASCADE；
- `role_id → role.id`，删除 RESTRICT，更新 CASCADE。

### 5. CHECK 约束

无。

### 6. 业务规则

- 一个账号可以有多个角色；
- 同一账号不能重复分配同一角色；
- 删除账号或角色前必须先处理关联关系。

## 4.5 `role_permission`：角色权限关联表

### 1. 表的用途

实现角色与权限的多对多关系，是 RBAC 的授权入口。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 关联主键 |
| `role_id` | BIGINT UNSIGNED | 否 | 无 | FK → `role.id` | 角色 |
| `permission_id` | BIGINT UNSIGNED | 否 | 无 | FK → `permission.id` | 权限 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 授权时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(role_id, permission_id)`；
- 普通：`permission_id`。

### 4. 外键关系

- `role_id → role.id`，删除 RESTRICT，更新 CASCADE；
- `permission_id → permission.id`，删除 RESTRICT，更新 CASCADE。

### 5. CHECK 约束

无。

### 6. 业务规则

- 一个角色可以有多个权限；
- 同一权限不能重复授予同一角色；
- 后端按账号角色和角色权限计算最终权限集合。

## 4.6 `organization`：医疗机构表

### 1. 表的用途

保存医院、诊所等医疗机构。当前可以只有一家机构，但结构支持多机构扩展。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 机构主键 |
| `organization_code` | VARCHAR(50) | 否 | 无 | UK | 机构编码 |
| `organization_name` | VARCHAR(128) | 否 | 无 | - | 机构名称 |
| `organization_type` | VARCHAR(32) | 否 | `hospital` | - | 机构类型 |
| `contact_phone` | VARCHAR(32) | 是 | NULL | - | 联系电话 |
| `address` | VARCHAR(255) | 是 | NULL | - | 地址 |
| `description` | VARCHAR(500) | 是 | NULL | - | 机构简介 |
| `status` | TINYINT UNSIGNED | 否 | 1 | - | 0 停用、1 启用 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`organization_code`；
- 普通：`status`、`organization_name`。

### 4. 外键关系

无。

### 5. CHECK 约束

- `chk_organization_status`：`status IN (0,1)`。

### 6. 业务规则

- 机构通过 `status` 逻辑停用；
- 停用机构前必须先停用其启用中的科室；
- `organization_type` 是开放字符串，不在数据库固定枚举。

## 4.7 `department`：科室表

### 1. 表的用途

保存医疗机构下的两级科室。一级科室 `parent_id IS NULL`，二级科室指向同一机构的一级科室。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 科室主键 |
| `organization_id` | BIGINT UNSIGNED | 否 | 无 | FK → `organization.id` | 所属机构 |
| `dept_code` | VARCHAR(50) | 否 | 无 | UK（机构内） | 科室编码 |
| `dept_name` | VARCHAR(100) | 否 | 无 | UK（机构内） | 科室名称 |
| `parent_id` | BIGINT UNSIGNED | 是 | NULL | 组合 FK | 上级科室，NULL 表示一级 |
| `description` | VARCHAR(500) | 是 | NULL | - | 科室简介 |
| `sort_order` | INT | 否 | 0 | - | 展示排序 |
| `status` | TINYINT UNSIGNED | 否 | 1 | - | 0 停用、1 启用 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(organization_id, id)`，用于复合外键；
- 唯一：`(organization_id, dept_code)`；
- 唯一：`(organization_id, dept_name)`；
- 普通：`(organization_id, parent_id)`、`status`、`(organization_id, sort_order)`。

### 4. 外键关系

- `organization_id → organization.id`，RESTRICT/RESTRICT；
- `(organization_id, parent_id) → department(organization_id, id)`，RESTRICT/RESTRICT，保证父科室属于同一机构。

### 5. CHECK 约束

- `chk_department_status`：`status IN (0,1)`；
- `chk_department_sort_order`：`sort_order >= 0`。

### 6. 业务规则

- 最多两级科室；
- 不能自引用；
- 不能形成三级；
- 不能跨机构建立父子关系；
- 停用一级科室前必须先停用子科室；
- 触发器是数据库兜底，应用层必须使用 READ COMMITTED，并在事务开始后先锁定 `organization` 行，再写 `department`；
- MySQL 8.0.16 触发器中不能对触发表使用 `SELECT ... FOR UPDATE`，因此通过锁定 `organization` 行串行化层级变更。

## 4.8 `doctor`：医生基本资料表

### 1. 表的用途

保存医生的基本身份和职业资料。机构、科室和多点执业由 `doctor_affiliation` 表达。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 医生主键 |
| `account_id` | BIGINT UNSIGNED | 否 | 无 | UK，FK → `account.id` | 账号 |
| `doctor_no` | VARCHAR(32) | 否 | 无 | UK | 医生业务编号 |
| `real_name` | VARCHAR(64) | 否 | 无 | - | 真实姓名 |
| `gender` | VARCHAR(16) | 否 | `unknown` | - | male/female/unknown |
| `title` | VARCHAR(50) | 是 | NULL | - | 职称 |
| `phone` | VARCHAR(20) | 是 | NULL | - | 联系电话 |
| `email` | VARCHAR(128) | 是 | NULL | - | 电子邮箱 |
| `bio` | VARCHAR(1000) | 是 | NULL | - | 个人简介 |
| `specialties` | JSON | 是 | NULL | - | 擅长领域数组 |
| `years_experience` | TINYINT UNSIGNED | 否 | 0 | - | 从业年限 |
| `status` | TINYINT UNSIGNED | 否 | 1 | - | 0 停用、1 启用 |
| `joined_at` | DATETIME | 是 | NULL | - | 入驻/入职时间 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`account_id`、`doctor_no`；
- 普通：`real_name`、`phone`、`status`。

### 4. 外键关系

- `account_id → account.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_doctor_gender`：性别合法值；
- `chk_doctor_years_experience`：`years_experience <= 80`；
- `chk_doctor_status`：`status IN (0,1)`。

### 6. 业务规则

- 一个账号最多一个医生资料；
- 医生科室和机构不在本表重复，通过 `doctor_affiliation` 关联；
- `specialties` 只负责展示和搜索候选，不代替专家资质审核；
- 医生资质审核和专家申请属于后续 P2 能力，不在当前表结构中实现。

## 4.9 `doctor_affiliation`：医生机构科室执业关系表

### 1. 表的用途

支持一个医生在多个机构、多个科室执业，并记录机构内工号和职称。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 执业关系主键 |
| `doctor_id` | BIGINT UNSIGNED | 否 | 无 | FK → `doctor.id` | 医生 |
| `organization_id` | BIGINT UNSIGNED | 否 | 无 | FK → `organization.id` | 机构 |
| `department_id` | BIGINT UNSIGNED | 否 | 无 | 组合 FK | 科室 |
| `employee_no` | VARCHAR(50) | 是 | NULL | UK（机构内） | 机构工号 |
| `title` | VARCHAR(50) | 是 | NULL | - | 机构内职称 |
| `is_primary` | TINYINT UNSIGNED | 否 | 0 | - | 是否主要执业机构 |
| `status` | TINYINT UNSIGNED | 否 | 1 | - | 0 停用、1 启用 |
| `start_date` | DATE | 是 | NULL | - | 执业开始日期 |
| `end_date` | DATE | 是 | NULL | - | 执业结束日期 |
| `active_primary_doctor_id` | BIGINT UNSIGNED | 是 | 生成值 | UK | 主要执业唯一性辅助列 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(doctor_id, organization_id, department_id)`；
- 唯一：`(organization_id, employee_no)`；
- 唯一：`active_primary_doctor_id`；
- 普通：`(organization_id, department_id)`、`status`。

### 4. 外键关系

- `doctor_id → doctor.id`，RESTRICT/RESTRICT；
- `organization_id → organization.id`，RESTRICT/RESTRICT；
- `(organization_id, department_id) → department(organization_id, id)`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_affiliation_is_primary`：`is_primary IN (0,1)`；
- `chk_affiliation_status`：`status IN (0,1)`；
- `chk_affiliation_date_range`：结束日期不早于开始日期。

### 6. 业务规则

- 同一医生在同一机构同一科室不能重复；
- 同一机构工号唯一；工号为 `NULL` 时允许存在多个；
- 一个医生最多一条启用且为主要执业的关系，由生成列唯一索引保证；
- 停用的执业关系不能直接重新插入，应恢复原记录；
- 医生机构、科室以本表为准，不在 `doctor` 重复。

## 4.10 `patient`：患者基本资料表

### 1. 表的用途

保存患者的基本身份、身体指标和联系信息。健康史和偏好由 `patient_health_profile` 保存。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 患者主键 |
| `account_id` | BIGINT UNSIGNED | 否 | 无 | UK，FK → `account.id` | 账号 |
| `patient_no` | VARCHAR(32) | 否 | 无 | UK | 患者业务编号 |
| `real_name` | VARCHAR(64) | 否 | 无 | - | 真实姓名 |
| `gender` | VARCHAR(16) | 否 | `unknown` | - | male/female/unknown |
| `birth_date` | DATE | 是 | NULL | - | 出生日期 |
| `phone` | VARCHAR(20) | 是 | NULL | - | 联系电话 |
| `address` | VARCHAR(255) | 是 | NULL | - | 联系地址 |
| `blood_type` | VARCHAR(8) | 是 | NULL | - | A/B/AB/O/unknown |
| `height_cm` | DECIMAL(5,2) | 是 | NULL | - | 身高 |
| `weight_kg` | DECIMAL(5,2) | 是 | NULL | - | 体重 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`account_id`、`patient_no`；
- 普通：`real_name`、`phone`。

### 4. 外键关系

- `account_id → account.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_patient_gender`：性别合法值；
- `chk_patient_blood_type`：血型合法值；
- `chk_patient_height_cm`：30–300；
- `chk_patient_weight_kg`：1–500。

### 6. 业务规则

- 一个账号最多一个患者资料；
- 年龄由 `birth_date` 计算，不单独存储；
- 身份证信息暂不纳入，后续如需保存必须使用独立加密方案；
- 患者不直接绑定机构，机构和科室在病例中按次记录。

## 4.11 `patient_health_profile`：患者健康档案表

### 1. 表的用途

与 `patient` 一对一保存长期健康信息、紧急联系人和患者通知/共享偏好。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 健康档案主键 |
| `patient_id` | BIGINT UNSIGNED | 否 | 无 | UK，FK → `patient.id` | 患者 |
| `allergies` | JSON | 是 | NULL | - | 过敏史数组 |
| `chronic_diseases` | JSON | 是 | NULL | - | 慢性病数组 |
| `medical_history` | JSON | 是 | NULL | - | 既往病史数组 |
| `surgeries` | JSON | 是 | NULL | - | 手术史数组 |
| `emergency_contact_name` | VARCHAR(64) | 是 | NULL | - | 紧急联系人 |
| `emergency_contact_relation` | VARCHAR(32) | 是 | NULL | - | 与患者关系 |
| `emergency_contact_phone` | VARCHAR(20) | 是 | NULL | - | 紧急联系人电话 |
| `message_notification` | TINYINT UNSIGNED | 否 | 1 | - | 是否接收消息提醒 |
| `report_notification` | TINYINT UNSIGNED | 否 | 1 | - | 是否接收报告提醒 |
| `follow_up_notification` | TINYINT UNSIGNED | 否 | 0 | - | 是否接收随访提醒 |
| `share_medical_records` | TINYINT UNSIGNED | 否 | 0 | - | 是否允许共享病历 |
| `research_consent` | TINYINT UNSIGNED | 否 | 0 | - | 是否同意科研使用 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`patient_id`，保证一人一份档案。

### 4. 外键关系

- `patient_id → patient.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_health_message_notification`：消息提醒 0/1；
- `chk_health_report_notification`：报告提醒 0/1；
- `chk_health_follow_up_notification`：随访提醒 0/1；
- `chk_health_share_medical_records`：共享病历 0/1；
- `chk_health_research_consent`：科研授权 0/1。

### 6. 业务规则

- 健康档案不重复患者姓名、血型、身高等基础字段；
- JSON 字段由应用初始化为空数组，数据库不使用 JSON 默认表达式；
- 患者通知和共享偏好在本表保存；
- 患者只能查看和修改自己的档案。

## 4.12 `patient_case`：患者病例表

### 1. 表的用途

保存患者每次就诊/随访形成的病例。一个患者可以有多条病例。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 病例主键 |
| `patient_id` | BIGINT UNSIGNED | 否 | 无 | FK → `patient.id` | 患者 |
| `case_no` | VARCHAR(32) | 否 | 无 | UK | 病例编号 |
| `visit_date` | DATETIME | 否 | 无 | - | 就诊时间 |
| `department_id` | BIGINT UNSIGNED | 是 | NULL | FK → `department.id` | 科室 |
| `doctor_id` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 医生 |
| `visit_type` | VARCHAR(16) | 否 | `other` | - | initial/follow_up/other |
| `chief_complaint` | TEXT | 是 | NULL | - | 主诉 |
| `symptoms` | JSON | 是 | NULL | - | 症状数组 |
| `diagnosis` | VARCHAR(500) | 是 | NULL | - | 诊断结果 |
| `treatment` | TEXT | 是 | NULL | - | 治疗建议 |
| `medications` | JSON | 是 | NULL | - | 用药数组 |
| `follow_ups` | JSON | 是 | NULL | - | 随访数组 |
| `status` | VARCHAR(32) | 否 | `follow_up` | - | 随访中/待复诊/已结案 |
| `notes` | TEXT | 是 | NULL | - | 备注 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`case_no`；
- 普通：`(patient_id, visit_date)`、`department_id`、`doctor_id`、`status`。

### 4. 外键关系

- `patient_id → patient.id`，RESTRICT/RESTRICT；
- `department_id → department.id`，RESTRICT/RESTRICT；
- `doctor_id → doctor.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_patient_case_visit_type`：`initial/follow_up/other`；
- `chk_patient_case_status`：`follow_up/pending_revisit/closed`。

### 6. 业务规则

- 病例必须属于患者；
- 科室和医生允许为空，便于 AI 问诊或待分配病例先落库；
- 用药、随访、症状使用 JSON，避免为每次病例建立大量子表；
- 病例状态只表达病例管理阶段，不等同于就诊状态。

## 4.13 `doctor_patient_relation`：医患关系表

### 1. 表的用途

保存医生与患者之间的邀请/申请和正式关联关系。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 关系主键 |
| `doctor_id` | BIGINT UNSIGNED | 否 | 无 | UK 组合，FK | 医生 |
| `patient_id` | BIGINT UNSIGNED | 否 | 无 | UK 组合，FK | 患者 |
| `initiator` | VARCHAR(16) | 否 | 无 | - | doctor/patient |
| `status` | VARCHAR(16) | 否 | `pending` | - | pending/accepted/rejected/cancelled |
| `message` | VARCHAR(500) | 是 | NULL | - | 申请/邀请留言 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `handled_at` | DATETIME | 是 | NULL | - | 处理时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(doctor_id, patient_id)`；
- 普通：`(patient_id, status)`、`(doctor_id, status)`。

### 4. 外键关系

- `doctor_id → doctor.id`，RESTRICT/RESTRICT；
- `patient_id → patient.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_relation_initiator`：`doctor/patient`；
- `chk_relation_status`：`pending/accepted/rejected/cancelled`。

### 6. 业务规则

- 同一医生与患者只保留一条关系；
- 被拒绝或取消后再次申请，更新原记录，不新增；
- 只有 `accepted` 代表正式医患关系；
- 医生只能查询 `accepted` 关系的患者。

## 4.14 `ai_consultation`：AI 问诊主表

### 1. 表的用途

保存一次 AI 多智能体问诊的主记录。一个患者可以多次问诊。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 问诊主键 |
| `consultation_no` | VARCHAR(32) | 否 | 无 | UK | 问诊编号 |
| `patient_id` | BIGINT UNSIGNED | 否 | 无 | FK → `patient.id` | 患者 |
| `title` | VARCHAR(200) | 否 | 无 | - | 问诊标题 |
| `chief_complaint` | TEXT | 是 | NULL | - | 患者主诉 |
| `status` | TINYINT UNSIGNED | 否 | 0 | - | 0 进行中、1 已完成、2 已取消 |
| `started_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 开始时间 |
| `ended_at` | DATETIME | 是 | NULL | - | 结束时间 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`consultation_no`；
- 普通：`(patient_id, started_at)`、`status`。

### 4. 外键关系

- `patient_id → patient.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_ai_consultation_status`：0/1/2；
- `chk_ai_consultation_time`：结束时间不早于开始时间。

### 6. 业务规则

- 问诊结束后才允许生成报告；
- 问诊状态只是会话状态，不等于报告状态；
- 同一患者可以有多条问诊历史。

## 4.15 `ai_consultation_message`：AI 问诊消息表

### 1. 表的用途

保存 AI 问诊中的患者、主智能体、专业智能体和系统消息。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 消息主键 |
| `consultation_id` | BIGINT UNSIGNED | 否 | 无 | FK → `ai_consultation.id` | 问诊 |
| `sender_type` | TINYINT UNSIGNED | 否 | 无 | - | 1 患者、2 AI 主、3 AI 专科、4 系统 |
| `agent_name` | VARCHAR(100) | 是 | NULL | - | AI 智能体名称 |
| `content_type` | TINYINT UNSIGNED | 否 | 1 | - | 1 文本、2 图片、3 文件 |
| `content` | TEXT | 是 | NULL | - | 消息文本或说明 |
| `sequence_no` | INT UNSIGNED | 否 | 无 | UK 组合 | 问诊内顺序 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 发送时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(consultation_id, sequence_no)`；
- 普通：`(consultation_id, created_at)`。

### 4. 外键关系

- `consultation_id → ai_consultation.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_ai_message_sender_type`：1–4；
- `chk_ai_message_content_type`：1–3；
- `chk_ai_message_sequence_no`：`sequence_no >= 1`。

### 6. 业务规则

- 消息按 `sequence_no` 排序；
- 图片/文件只记录消息类型和文本说明，二进制由 `file_resource` 和外部存储处理；
- 系统消息使用 `sender_type=4`，内容类型仍为文本；
- 不保存模型内部推理。

## 4.16 `mdt_consultation`：MDT 会诊主表

### 1. 表的用途

保存 MDT 会诊任务、会诊整体状态、患者参与状态、工作流阶段、收费方案、AI 协作状态和归档信息。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 会诊主键 |
| `consultation_no` | VARCHAR(32) | 否 | 无 | UK | 会诊编号 |
| `patient_id` | BIGINT UNSIGNED | 否 | 无 | FK → `patient.id` | 患者 |
| `topic` | VARCHAR(200) | 否 | 无 | - | 会诊主题 |
| `reason` | TEXT | 是 | NULL | - | 会诊原因 |
| `scheduled_at` | DATETIME | 否 | 无 | - | 预约时间 |
| `status` | TINYINT UNSIGNED | 否 | 0 | - | 0 待开始、1 进行中、2 已完成、3 已取消 |
| `stage` | TINYINT UNSIGNED | 否 | 1 | - | 工作流阶段 1–5 |
| `patient_participation` | TINYINT UNSIGNED | 否 | 0 | - | 患者参与状态 0–6 |
| `started_at` | DATETIME | 是 | NULL | - | 实际开始 |
| `ended_at` | DATETIME | 是 | NULL | - | 实际结束 |
| `archived_at` | DATETIME | 是 | NULL | - | 归档时间 |
| `archived_by` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 归档医生 |
| `archived_version` | INT UNSIGNED | 是 | NULL | - | 归档采用的最终意见版本 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |
| `fee_type` | TINYINT UNSIGNED | 否 | 0 | - | 0 免费、1 收费 |
| `fee_amount` | DECIMAL(10,2) | 否 | 0.00 | - | 当前收费金额 |
| `fee_confirmed_amount` | DECIMAL(10,2) | 是 | NULL | - | 患者确认金额快照 |
| `fee_confirmed_at` | DATETIME | 是 | NULL | - | 患者确认收费方案时间 |
| `fee_revision` | INT UNSIGNED | 否 | 0 | - | 医生调整收费方案次数 |
| `invite_message` | VARCHAR(500) | 是 | NULL | - | 会诊邀请留言 |
| `chief_complaint` | TEXT | 是 | NULL | - | 患者主诉/病情摘要 |
| `patient_decline_reason` | VARCHAR(500) | 是 | NULL | - | 患者拒绝会诊原因，`patient_participation=3` 时填写 |
| `collaboration_status` | TINYINT UNSIGNED | 否 | 0 | - | 0 idle、1 pending、2 analyzing、3 awaiting_review、4 revising、5 confirmed |
| `ai_step` | TINYINT UNSIGNED | 否 | 0 | - | AI 协作展示步骤 0–6 |
| `ai_round` | INT UNSIGNED | 否 | 0 | - | AI 重新讨论轮次 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`consultation_no`；
- 普通：`(patient_id, status)`、`status`、`scheduled_at`、`archived_by`。

### 4. 外键关系

- `patient_id → patient.id`，RESTRICT/RESTRICT；
- `archived_by → doctor.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_mdt_consultation_status`：整体状态 0–3；
- `chk_mdt_patient_participation`：患者参与 0–6；
- `chk_mdt_consultation_stage`：阶段 1–5；
- `chk_mdt_consultation_time`：结束时间不早于开始时间；
- `chk_mdt_consultation_archive_fields`：三个归档字段全空或全非空；
- `chk_mdt_consultation_archive_state`：归档时 `status=2`、`stage=5`、`archived_version>=1`；
- `chk_mdt_consultation_fee_type_amount`：免费金额必须为 0，收费金额必须大于 0；
- `chk_mdt_consultation_fee_confirmed`：确认金额与确认时间成对出现，确认金额等于当前 `fee_amount`，免费确认金额为 0、收费确认金额大于 0；
- `chk_mdt_consultation_fee_revision`：`fee_revision >= 0`；
- `chk_mdt_consultation_patient_decline`：`patient_participation=3` 时患者拒绝原因非空，其他状态为空；
- `chk_mdt_consultation_collaboration_status`：AI 协作状态 0–5；
- `chk_mdt_consultation_ai_step`：AI 展示步骤 0–6；
- `chk_mdt_consultation_ai_round`：`ai_round >= 0`。

### 6. 业务规则

- 发起医生不重复存放在主表，由 `mdt_consultation_doctor.role_type=1` 唯一表达；
- 患者参与状态与整体状态分离；
- 收费方案由医生确定，免费会诊金额为 0，收费会诊金额大于 0；
- 患者接受邀请前必须明确确认收费方案，确认金额和确认时间成对保存；
- 医生调价时清除原确认状态并增加 `fee_revision`，患者必须重新确认；
- 患者拒绝原因写入主表 `patient_decline_reason`，仅与 `patient_participation=3` 对应；
- 医生拒绝原因写入 `mdt_consultation_doctor.decline_reason`，不与患者拒绝原因混用；
- AI 协作状态只使用 0–5，归档由 `archived_at/archived_by/archived_version` 表达，不增加 archived 状态值；
- 归档版本对应的最终意见存在、已确认等跨表规则由后端事务校验；
- 归档操作人必须是有效参与医生，由后端权限校验。

## 4.17 `mdt_consultation_doctor`：会诊医生关联表

### 1. 表的用途

保存 MDT 参与医生、发起医生角色、接受/拒绝/加入/参加/缺席状态，以及医生拒绝参与原因。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 关联主键 |
| `consultation_id` | BIGINT UNSIGNED | 否 | 无 | UK 组合，FK | 会诊 |
| `doctor_id` | BIGINT UNSIGNED | 否 | 无 | UK 组合，FK | 医生 |
| `role_type` | TINYINT UNSIGNED | 否 | 2 | - | 1 发起、2 参与 |
| `participation_status` | TINYINT UNSIGNED | 否 | 0 | - | 0 待接受、1 已接受、2 已拒绝、3 已加入、4 已参加、5 缺席 |
| `invited_at` | DATETIME | 是 | NULL | - | 邀请时间 |
| `responded_at` | DATETIME | 是 | NULL | - | 回复时间 |
| `joined_at` | DATETIME | 是 | NULL | - | 加入时间 |
| `initiator_consultation_id` | BIGINT UNSIGNED | 是 | 生成值 | UK | 发起医生唯一性辅助列 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |
| `decline_reason` | VARCHAR(500) | 是 | NULL | - | 医生拒绝参与原因，`participation_status=2` 时填写 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(consultation_id, doctor_id)`；
- 唯一：`initiator_consultation_id`；
- 普通：`(doctor_id, participation_status)`。

### 4. 外键关系

- `consultation_id → mdt_consultation.id`，RESTRICT/RESTRICT；
- `doctor_id → doctor.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_mdt_doctor_role_type`：角色 1/2；
- `chk_mdt_doctor_participation`：参与状态 0–5；
- `chk_mdt_doctor_role_participation`：
  - 发起医生允许 1/3/4/5，不允许 0/2；
  - 参与医生允许 0–5；
- `chk_mdt_doctor_decline_reason`：`participation_status=2` 时拒绝原因非空，其他状态为空。

### 6. 业务规则

- 发起医生必须写入本表，`role_type=1`，初始 `participation_status=1`；
- 同一会诊同一医生只能一条；
- 生成列保证同一会诊最多一名发起医生；
- 主表与发起医生关联记录必须同事务创建；
- 至少一名发起医生由后端创建事务保证，数据库只保证最多一名；
- 医生拒绝时使用 `participation_status=2` 并填写 `decline_reason`，拒绝原因保存在医生参与记录，不放在 MDT 主表。

## 4.18 `mdt_stage_summary`：MDT 阶段性总结表

### 1. 表的用途

保存 MDT 工作流第 4 阶段的阶段性总结及医生确认结果，支持多版本。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 总结主键 |
| `consultation_id` | BIGINT UNSIGNED | 否 | 无 | UK 组合，FK | 会诊 |
| `version` | INT UNSIGNED | 否 | 无 | UK 组合 | 版本 |
| `status` | TINYINT UNSIGNED | 否 | 0 | - | 0 待医生确认、1 已确认 |
| `content` | JSON | 否 | 无 | - | 总结正文 |
| `confirmed_by` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 确认医生 |
| `confirmed_at` | DATETIME | 是 | NULL | - | 确认时间 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(consultation_id, version)`；
- 普通：`confirmed_by`。

### 4. 外键关系

- `consultation_id → mdt_consultation.id`，RESTRICT/RESTRICT；
- `confirmed_by → doctor.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_mdt_stage_summary_version`：`version >= 1`；
- `chk_mdt_stage_summary_status`：0/1；
- `chk_mdt_stage_summary_confirmed`：
  - 0：确认人和确认时间均为空；
  - 1：确认人和确认时间均非空。

### 6. 业务规则

- 同一会诊版本号唯一；
- 新总结生成新版本，旧版本保留；
- 医生确认后 status=1；
- JSON 结构由后端校验，通常包含 overview、consensus、disagreements、openQuestions、nextSteps；
- 本表只保存总结，不保存阶段调度和 AI 运行细节。

## 4.19 `mdt_final_opinion`：MDT 最终综合意见表

### 1. 表的用途

保存 MDT 最终综合意见的 AI 原始版、医生审核版和确认结果，支持多版本。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 意见主键 |
| `consultation_id` | BIGINT UNSIGNED | 否 | 无 | UK 组合，FK | 会诊 |
| `version` | INT UNSIGNED | 否 | 无 | UK 组合 | 版本 |
| `status` | TINYINT UNSIGNED | 否 | 0 | - | 0 待医生审核、1 审核版本已保存、2 已确认 |
| `content` | JSON | 否 | 无 | - | AI 原始意见 |
| `review_content` | JSON | 是 | NULL | - | 医生审核后的意见 |
| `reviewed_by` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 审核版本医生 |
| `reviewed_at` | DATETIME | 是 | NULL | - | 审核版本保存时间 |
| `confirmed_by` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 确认医生 |
| `confirmed_at` | DATETIME | 是 | NULL | - | 确认时间 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(consultation_id, version)`；
- 普通：`reviewed_by`、`confirmed_by`。

### 4. 外键关系

- `consultation_id → mdt_consultation.id`，RESTRICT/RESTRICT；
- `reviewed_by → doctor.id`，RESTRICT/RESTRICT；
- `confirmed_by → doctor.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_mdt_final_opinion_version`：`version >= 1`；
- `chk_mdt_final_opinion_status`：0/1/2；
- `chk_mdt_final_opinion_fields`：
  - 0：review_content、reviewed_by、reviewed_at、confirmed_by、confirmed_at 全空；
  - 1：review_content、reviewed_by、reviewed_at 非空；confirmed_by、confirmed_at 为空；
  - 2：五个审核与确认字段全部非空。

### 6. 业务规则

- status=0 对应前端 `generateFinalOpinion()` 生成 AI 原始意见；
- status=1 对应前端 `saveFinalReview()` 保存医生审核版本，前端界面可显示“审核中”；
- status=2 对应前端 `confirmFinalOpinion()` 医生确认；
- 同一会诊版本号唯一；
- `content` 和 `review_content` 通常包含 caseSummary、specialistOpinions、doctorDiscussion、analysis、risks、followUp；
- 归档时 `mdt_consultation.archived_version` 必须指向已确认的版本，由后端校验。

## 4.20 `mdt_consultation_message`：MDT 会诊消息表

### 1. 表的用途

统一保存 MDT 中医生的公开/内部讨论、患者消息、患者补充资料、AI 主智能体/专业智能体意见、系统消息、ASR 原始转写和人工修正文本。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 消息主键 |
| `consultation_id` | BIGINT UNSIGNED | 否 | 无 | FK → `mdt_consultation.id` | 会诊 |
| `sender_type` | TINYINT UNSIGNED | 否 | 无 | - | 1 医生、2 患者、3 AI 主、4 AI 专科、5 系统 |
| `doctor_id` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 医生发送者 |
| `patient_id` | BIGINT UNSIGNED | 是 | NULL | FK → `patient.id` | 患者发送者 |
| `agent_name` | VARCHAR(100) | 是 | NULL | - | AI 智能体名称 |
| `message_category` | TINYINT UNSIGNED | 否 | 1 | - | 1 普通交流、2 患者补充资料 |
| `visibility_type` | TINYINT UNSIGNED | 否 | 1 | - | 1 公开、2 内部 |
| `review_status` | TINYINT UNSIGNED | 否 | 0 | - | 0 无需审核、1 待审核、2 已通过、3 已驳回 |
| `content_type` | TINYINT UNSIGNED | 否 | 1 | - | 1 文本、2 图片、3 文件、4 系统消息 |
| `content` | TEXT | 是 | NULL | - | 消息文本/说明 |
| `sequence_no` | INT UNSIGNED | 否 | 无 | UK 组合 | 会诊内顺序 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `content_origin` | TINYINT UNSIGNED | 否 | 1 | - | 1 人工输入、2 ASR 原始转写、3 人工修正 |
| `raw_content` | TEXT | 是 | NULL | - | ASR 原始文本或修正前原文 |
| `occurred_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 实际发言时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`(consultation_id, sequence_no)`；
- 普通：`(consultation_id, visibility_type, review_status)`、`doctor_id`、`patient_id`。

### 4. 外键关系

- `consultation_id → mdt_consultation.id`，RESTRICT/RESTRICT；
- `doctor_id → doctor.id`，RESTRICT/RESTRICT；
- `patient_id → patient.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_mdt_message_sender_type`：1–5；
- `chk_mdt_message_category`：1/2；
- `chk_mdt_message_visibility`：1/2；
- `chk_mdt_message_review_status`：0–3；
- `chk_mdt_message_content_type`：1–4；
- `chk_mdt_message_sequence_no`：≥1；
- `chk_mdt_message_sender_identity`：医生消息有 doctor_id，患者消息有 patient_id，AI/系统两者为空；
- `chk_mdt_message_agent_name`：AI 消息必须非空且非纯空格，其他发送者为空；
- `chk_mdt_message_patient_supplement`：补充资料只能患者发送且公开；
- `chk_mdt_message_patient_visibility`：患者消息只能公开；
- `chk_mdt_message_system_content`：系统发送者与系统内容类型一致；
- `chk_mdt_message_review_combination`：AI 内部 review=0；AI 公开 review=1/2/3；医生/患者/系统 review=0；
- `chk_mdt_message_content_origin`：内容来源只允许 1/2/3；
- `chk_mdt_message_content_origin_raw`：ASR 原始/人工修正必须有非空 `raw_content` 且 `content_type=1`；普通消息 `raw_content` 必须为空。

### 6. 业务规则

- 医生消息必须来自当前会诊有效参与医生，由后端校验；
- 患者消息的 patient_id 必须等于会诊患者，由后端校验；
- 患者只能读取公开消息；
- AI 公开消息必须审核通过才展示给患者；
- AI 内部消息和医生内部讨论不能返回给患者；
- 患者补充资料使用 `message_category=2`，不另建表；
- 图片/文件消息的二进制由 `file_resource` 关联；
- ASR 原始转写和人工修正使用同一消息表，`content_origin=2/3` 时保留非空 `raw_content`；
- 人工修正只更新 `content`，不覆盖 `raw_content`；
- AI 公开消息继续使用 `sender_type=3/4` 区分，不增加第四种 `content_origin`；
- 普通消息和 AI 公开消息 `content_origin=1`，`raw_content` 为空。

## 4.21 `medical_report`：医疗报告表

### 1. 表的用途

统一保存 AI 问诊报告和 MDT 会诊报告，支持审核任务分配、审核、退回、重新提交，以及按审核和支付条件开放报告。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 报告主键 |
| `report_no` | VARCHAR(40) | 否 | 无 | UK | 报告编号 |
| `report_type` | TINYINT UNSIGNED | 否 | 无 | - | 1 AI 报告、2 MDT 报告 |
| `patient_id` | BIGINT UNSIGNED | 否 | 无 | FK → `patient.id` | 患者 |
| `reviewer_doctor_id` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 当前正式审核医生 |
| `ai_consultation_id` | BIGINT UNSIGNED | 是 | NULL | UK，FK → `ai_consultation.id` | AI 来源 |
| `mdt_consultation_id` | BIGINT UNSIGNED | 是 | NULL | UK，FK → `mdt_consultation.id` | MDT 来源 |
| `title` | VARCHAR(200) | 否 | 无 | - | 报告标题 |
| `summary` | TEXT | 是 | NULL | - | 报告摘要 |
| `report_content` | JSON | 否 | 无 | - | 报告正文 |
| `review_status` | TINYINT UNSIGNED | 否 | 0 | - | 0 待审核、1 通过、2 驳回、3 审核中 |
| `reviewer_comment` | TEXT | 是 | NULL | - | 审核意见；待审核必须为空 |
| `review_started_at` | DATETIME | 是 | NULL | - | 审核开始时间 |
| `reviewed_at` | DATETIME | 是 | NULL | - | 审核完成时间 |
| `published_at` | DATETIME | 是 | NULL | - | 首次满足开放条件的时间（字段名保持 published_at） |
| `version` | INT UNSIGNED | 否 | 1 | - | 当前正文版本号 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |
| `preferred_reviewer_doctor_id` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 患者意向审核医生 |
| `recommended_department_id` | BIGINT UNSIGNED | 是 | NULL | FK → `department.id` | AI 报告推荐科室 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`report_no`、`ai_consultation_id`、`mdt_consultation_id`；
- 普通：`(patient_id, review_status, published_at)`、`(reviewer_doctor_id, review_status)`、`(report_type, review_status, updated_at)`；
- V002 新增普通索引：`preferred_reviewer_doctor_id`、`recommended_department_id`。

### 4. 外键关系

- `patient_id → patient.id`，RESTRICT/RESTRICT；
- `reviewer_doctor_id → doctor.id`，RESTRICT/RESTRICT；
- `ai_consultation_id → ai_consultation.id`，RESTRICT/RESTRICT；
- `mdt_consultation_id → mdt_consultation.id`，RESTRICT/RESTRICT；
- `preferred_reviewer_doctor_id → doctor.id`，RESTRICT/RESTRICT；
- `recommended_department_id → department.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_medical_report_type`：报告类型 1/2；
- `chk_medical_report_source`：
  - AI 报告必须有 `ai_consultation_id`，MDT 来源为空；
  - MDT 报告必须有 `mdt_consultation_id`，AI 来源为空；
- `chk_medical_report_review_status`：0/1/2/3；
- `chk_medical_report_review_fields`：
  - 0：review_started_at、reviewed_at、published_at、reviewer_comment 为空；reviewer 可为空或已指定，preferred 可为空或已指定；
  - 3：reviewer、review_started_at 非空；reviewed_at、published_at 为空；
  - 1：reviewer、review_started_at、reviewed_at 非空；published_at 可选；
  - 2：reviewer、review_started_at、reviewed_at 非空；published_at 为空；
- `chk_medical_report_review_time`：审核开始时间不晚于审核完成时间；
- `chk_medical_report_version`：version ≥1；
- `chk_medical_report_publish_time`：只有 review_status=1 才允许写入开放时间，且开放时间不早于审核时间。

### 6. 业务规则

- 同一 AI 问诊或 MDT 会诊只能一份报告；
- 报告来源患者必须与 `patient_id` 一致，由后端校验；
- AI/MDT 来源必须已完成，由后端校验；
- `reviewer_doctor_id` 表示当前正式审核医生；
- `preferred_reviewer_doctor_id` 表示患者意向审核医生，允许与正式审核医生同时存在；
- `recommended_department_id` 用于无关联医生时的推荐科室，不自动建立医患关系；
- AI 报告通过 `report_review_task` 保存审核任务及历史，MDT 报告不创建审核任务；
- MDT 报告由最终意见确认自动完成审核；
- 患者访问完整报告必须同时满足审核条件和支付/免费条件：
  - AI 报告：`review_status=1` 且存在有效 paid 订单；
  - 免费 MDT：`review_status=1` 且 `fee_type=0`；
  - 收费 MDT：`review_status=1` 且存在有效 paid 订单；
- `published_at` 记录首次满足开放条件的时间，但不再单独作为访问判断条件；
- 驳回后修改原报告重新提交，不创建新报告；
- 重新提交时清空审核人、审核意见、开始时间、完成时间、开放时间，状态回 0，版本保留编辑后的值；
- 支付成功不改变报告 `review_status`；
- 没有报告正文版本表，`version` 只是当前正文版本号；审核历史由 `report_review_task` 和审计日志承担。

## 4.22 `file_resource`：文件资源表

### 1. 表的用途

保存 AI 问诊消息和 MDT 消息的图片/文件元数据。文件二进制不进入 MySQL。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 文件资源主键 |
| `original_filename` | VARCHAR(255) | 否 | 无 | - | 原始文件名 |
| `storage_key` | VARCHAR(500) | 否 | 无 | UK | 存储标识，列级排序规则 `utf8mb4_bin`，区分大小写 |
| `mime_type` | VARCHAR(100) | 否 | 无 | - | MIME 类型 |
| `file_size_bytes` | BIGINT UNSIGNED | 否 | 无 | - | 文件大小，必须 >0 |
| `ai_consultation_message_id` | BIGINT UNSIGNED | 是 | NULL | FK → `ai_consultation_message.id` | AI 消息附件 |
| `mdt_consultation_message_id` | BIGINT UNSIGNED | 是 | NULL | FK → `mdt_consultation_message.id` | MDT 消息附件 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`storage_key`；
- 普通：`ai_consultation_message_id`、`mdt_consultation_message_id`。

### 4. 外键关系

- `ai_consultation_message_id → ai_consultation_message.id`，RESTRICT/RESTRICT；
- `mdt_consultation_message_id → mdt_consultation_message.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_file_resource_source`：两个消息字段必须且只能有一个非空；
- `chk_file_resource_size`：文件大小 >0；
- `chk_file_resource_filename`：文件名不能为空或纯空格；
- `chk_file_resource_storage_key`：存储标识不能为空或纯空格；
- `chk_file_resource_mime_type`：MIME 不能为空或纯空格。

### 6. 业务规则

- 一个消息可以关联多个文件；
- 一个文件只能关联一条消息；
- 文件上传者通过关联消息的发送者确定，不单独保存；
- 文件下载必须由后端根据消息可见性和业务权限校验；
- `storage_key` 使用 `utf8mb4_bin`，对象存储 key 区分大小写。

## 4.23 `message_notification`：站内消息通知表

### 1. 表的用途

保存站内通知，支持通知列表、未读统计、已读和逻辑删除。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 通知主键 |
| `recipient_account_id` | BIGINT UNSIGNED | 否 | 无 | FK → `account.id` | 接收账号 |
| `notification_type` | TINYINT UNSIGNED | 否 | 无 | - | 1–7 通知类型 |
| `title` | VARCHAR(200) | 否 | 无 | - | 通知标题 |
| `content` | VARCHAR(1000) | 否 | 无 | - | 通知内容 |
| `related_type` | TINYINT UNSIGNED | 否 | 无 | - | 1 医患关系、2 MDT、3 报告 |
| `related_id` | BIGINT UNSIGNED | 否 | 无 | - | 多态业务记录 ID |
| `is_read` | TINYINT UNSIGNED | 否 | 0 | - | 0 未读、1 已读 |
| `read_at` | DATETIME | 是 | NULL | - | 阅读时间 |
| `is_deleted` | TINYINT UNSIGNED | 否 | 0 | - | 0 未删除、1 已删除 |
| `deleted_at` | DATETIME | 是 | NULL | - | 删除时间 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |

### 3. 主键和索引

- 主键：`id`；
- 普通：`(recipient_account_id, is_deleted, created_at)`；
- 普通：`(recipient_account_id, is_deleted, is_read, created_at)`；
- 普通：`(related_type, related_id)`。

### 4. 外键关系

- `recipient_account_id → account.id`，RESTRICT/RESTRICT；
- `related_id` 不建外键，属于多态业务关联。

### 5. CHECK 约束

- `chk_notification_type`：1–7；
- `chk_notification_related_type`：1–3；
- `chk_notification_related_mapping`：通知类型与业务类型匹配；
- `chk_notification_read`：0/1；
- `chk_notification_read_at`：未读无时间，已读有时间；
- `chk_notification_deleted`：0/1；
- `chk_notification_deleted_at`：未删除无时间，已删除有时间；
- `chk_notification_title`：标题非空；
- `chk_notification_content`：内容非空。

### 6. 业务规则

- 一条通知只对应一个接收账号；
- 同一事件通知多个用户时，为每个用户创建一条记录；
- 用户删除采用逻辑删除；
- `related_type + related_id` 用于跳转，存在性和访问权限由后端校验；
- 不负责短信、邮件和外部推送。

## 4.24 `audit_log`：管理员审计日志表

### 1. 表的用途

保存管理员对用户、医生审核、角色权限、系统设置等关键操作的追加式审计记录。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 日志主键 |
| `operator_account_id` | BIGINT UNSIGNED | 否 | 无 | FK → `account.id` | 操作人账号 |
| `operation_module` | VARCHAR(50) | 否 | 无 | - | 操作模块 |
| `operation_type` | VARCHAR(50) | 否 | 无 | - | 操作类型 |
| `target_type` | VARCHAR(50) | 是 | NULL | - | 被操作对象类型 |
| `target_id` | BIGINT UNSIGNED | 是 | NULL | - | 被操作对象 ID |
| `operation_description` | VARCHAR(1000) | 否 | 无 | - | 操作描述 |
| `operation_result` | TINYINT UNSIGNED | 否 | 无 | - | 1 成功、2 失败 |
| `detail` | JSON | 是 | NULL | - | 非敏感操作详情 |
| `ip_address` | VARCHAR(45) | 是 | NULL | - | IPv4/IPv6 |
| `user_agent` | VARCHAR(500) | 是 | NULL | - | 浏览器/设备 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |

### 3. 主键和索引

- 主键：`id`；
- 普通：`(operator_account_id, created_at)`、`(operation_module, created_at)`、`(target_type, target_id, created_at)`、`(operation_result, created_at)`。

### 4. 外键关系

- `operator_account_id → account.id`，RESTRICT/RESTRICT；
- `target_type/target_id` 不建外键，属于多态审计对象。

### 5. CHECK 约束

- `chk_audit_log_module`：模块非空；
- `chk_audit_log_type`：操作类型非空；
- `chk_audit_log_description`：描述非空；
- `chk_audit_log_target_type`：对象类型为空或非空白；
- `chk_audit_log_target_pair`：有 target_id 时必须有 target_type；
- `chk_audit_log_result`：操作结果 1/2。

### 6. 业务规则

- 成功和失败操作都记录；
- 追加式设计，无 `updated_at`；
- 不保存密码、令牌、密钥；
- 数据库没有触发器阻止 UPDATE/DELETE，普通业务不得提供修改/删除接口，应用账号只授予 INSERT/SELECT；
- `operation_module`、`operation_type` 是开放字符串，便于扩展。

## 4.25 `system_setting`：系统设置表

### 1. 表的用途

保存管理员可在线修改、服务重启后仍需生效的全局运行参数。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `setting_key` | VARCHAR(100) | 否 | 无 | PK | 配置键 |
| `setting_value` | JSON | 否 | 无 | - | 配置值 |
| `description` | VARCHAR(255) | 是 | NULL | - | 配置说明 |
| `updated_by_account_id` | BIGINT UNSIGNED | 是 | NULL | FK → `account.id` | 最后修改人 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`setting_key`；
- 普通：`updated_by_account_id`。

### 4. 外键关系

- `updated_by_account_id → account.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_system_setting_key`：配置键不能为空或纯空格。

### 6. 业务规则

允许的全局配置键：

- `platform.name`；
- `mdt.timeout_minutes`；
- `report.review_hours`；
- `ai_report.price`；
- `system.maintenance_mode`；
- `security.login_fail_limit`；
- `security.password_expire_days`；
- `security.force_mfa`。

不保存：

- 管理员个人通知偏好；
- 医生/患者个人通知偏好；
- 主题、侧边栏；
- 数据库密码、JWT 密钥、AI Key、对象存储密钥等敏感信息。

## 4.26 `report_review_task`：报告审核任务表

### 1. 表的用途

保存 AI 问诊报告的审核任务、审核结果和完整历史；MDT 报告不创建独立审核任务。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 审核任务主键 |
| `report_id` | BIGINT UNSIGNED | 否 | 无 | FK → `medical_report.id` | 所属报告 |
| `doctor_id` | BIGINT UNSIGNED | 否 | 无 | FK → `doctor.id` | 审核医生 |
| `status` | TINYINT UNSIGNED | 否 | 0 | - | 0 pending_accept、1 accepted、2 rejected、3 completed、4 cancelled |
| `outcome` | TINYINT UNSIGNED | 是 | NULL | - | 1 approved、2 returned，仅 completed 时填写 |
| `reason` | VARCHAR(500) | 是 | NULL | - | 医生拒绝任务或任务取消原因 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 任务创建时间 |
| `accepted_at` | DATETIME | 是 | NULL | - | 医生接受任务时间 |
| `completed_at` | DATETIME | 是 | NULL | - | 审核任务实际完成时间，仅 completed 时填写 |
| `closed_at` | DATETIME | 是 | NULL | - | 任务关闭时间，completed/rejected/cancelled 时填写 |
| `active_report_id` | BIGINT UNSIGNED | 是 | 生成值 | UK | 活动任务唯一性辅助列，pending_accept/accepted 时等于 report_id |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`active_report_id`；
- 普通：`(report_id, status)`、`(doctor_id, status)`、`(status, created_at)`；
- `active_report_id` 唯一索引保证同一报告同时最多一个活动任务。

### 4. 外键关系

- `report_id → medical_report.id`，RESTRICT/RESTRICT；
- `doctor_id → doctor.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_report_review_task_status`：status 只允许 0–4；
- `chk_report_review_task_outcome`：
  - completed 时 outcome 非空且只允许 1/2；
  - 非 completed 时 outcome 必须为空；
- `chk_report_review_task_times`：
  - pending_accept：accepted_at、completed_at、closed_at 均为空；
  - accepted：accepted_at 非空，completed_at、closed_at 为空；
  - rejected：accepted_at、completed_at 为空，closed_at 非空；
  - completed：accepted_at、completed_at、closed_at 均非空；
  - cancelled：completed_at 为空，closed_at 非空，accepted_at 可为空或保留；
- `chk_report_review_task_time_order`：
  - completed_at 不晚于 closed_at；
  - accepted_at 不晚于 completed_at；
  - cancelled 状态下如有 accepted_at，则 accepted_at 不晚于 closed_at。

### 6. 业务规则

- 只用于 AI 问诊报告；MDT 报告由最终意见确认自动完成审核，不创建本表记录；
- 同一报告同时最多一个 pending_accept 或 accepted 任务；
- completed、rejected、cancelled 任务保留历史，不物理删除；
- 患者更换审核医生时，旧活动任务转为 cancelled，新任务另建；
- 报告 `reviewer_doctor_id` 表示当前正式审核医生，`preferred_reviewer_doctor_id` 表示意向审核医生；
- 任务完成时：
  - approved 对应报告审核通过；
  - returned 对应报告退回修改；
- 医生拒绝任务（rejected）不等于报告审核退回（returned）；
- 审核通过后，AI 报告生成支付订单；退回不生成订单；
- 不重复保存患者、报告类型和报告标题，通过 `report_id` 关联报告。

## 4.27 `payment_order`：支付订单表

### 1. 表的用途

保存 AI 报告和收费 MDT 报告的支付订单、下单金额快照、支付状态、支付渠道和历史订单。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 订单主键 |
| `order_no` | VARCHAR(40) | 否 | 无 | UK | 订单编号 |
| `report_id` | BIGINT UNSIGNED | 否 | 无 | FK → `medical_report.id` | 所属报告 |
| `amount` | DECIMAL(10,2) | 否 | 无 | - | 下单金额快照 |
| `currency` | CHAR(3) | 否 | CNY | - | 币种 |
| `status` | TINYINT UNSIGNED | 否 | 0 | - | 0 pending、1 paid、2 closed、3 refunded |
| `price_source` | TINYINT UNSIGNED | 否 | 无 | - | 1 AI 平台价格、2 MDT 患者确认金额 |
| `payment_channel` | VARCHAR(50) | 是 | NULL | - | 支付渠道 |
| `payment_trade_no` | VARCHAR(100) | 是 | NULL | UK（非空时唯一） | 支付交易号 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `paid_at` | DATETIME | 是 | NULL | - | 支付时间 |
| `closed_at` | DATETIME | 是 | NULL | - | 关闭时间 |
| `refunded_at` | DATETIME | 是 | NULL | - | 退款时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |
| `active_report_id` | BIGINT UNSIGNED | 是 | 生成值 | UK | 活动订单唯一性辅助列，pending/paid 时等于 report_id |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`order_no`；
- 唯一：`active_report_id`；
- 唯一：`payment_trade_no`；
- 普通：`(report_id, status)`、`(status, created_at)`、`paid_at`；
- `active_report_id` 唯一索引保证同一报告同时最多一笔 pending 或 paid 订单。

### 4. 外键关系

- `report_id → medical_report.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_payment_order_status`：订单状态只允许 0–3；
- `chk_payment_order_amount`：amount 必须大于 0；
- `chk_payment_order_price_source`：price_source 只允许 1/2；
- `chk_payment_order_times`：
  - pending：paid_at、closed_at、refunded_at 均为空；
  - paid：paid_at 非空，closed_at、refunded_at 为空；
  - closed：closed_at 非空，paid_at、refunded_at 为空；
  - refunded：paid_at、refunded_at 非空，closed_at 为空；
- `chk_payment_order_time_order`：paid_at 不晚于 refunded_at。

### 6. 业务规则

- 一个报告允许保留多笔历史订单，但同一时间最多一笔 pending 或 paid 订单；
- 金额为下单时快照，不从报告或 MDT 当前收费动态读取；
- AI 报告使用平台统一价格，price_source=1；
- 收费 MDT 使用患者确认金额，price_source=2；
- 免费 MDT 不创建支付订单；
- 支付成功不改变报告 `review_status`；
- 关闭、退款后允许重新创建订单；
- 关闭/退款不删除医疗报告和历史订单；
- 不冗余保存患者、报告类型和报告标题，通过 `report_id` 关联报告；
- 不新增支付流水表。

# 第五章 数据库表之间的关系

## 5.1 关系类型概览

### 一对一

- `account` 1 — 0..1 `doctor`；
- `account` 1 — 0..1 `patient`；
- `patient` 1 — 0..1 `patient_health_profile`。

### 一对多

- `patient` 1 — N `patient_case`；
- `patient` 1 — N `ai_consultation`；
- `ai_consultation` 1 — N `ai_consultation_message`；
- `patient` 1 — N `mdt_consultation`；
- `mdt_consultation` 1 — N `mdt_consultation_doctor`；
- `mdt_consultation` 1 — N `mdt_stage_summary`；
- `mdt_consultation` 1 — N `mdt_final_opinion`；
- `mdt_consultation` 1 — N `mdt_consultation_message`；
- `mdt_consultation_message` 1 — N `file_resource`；
- `ai_consultation_message` 1 — N `file_resource`；
- `medical_report` 1 — N `report_review_task`；
- `doctor` 1 — N `report_review_task`；
- `medical_report` 1 — N `payment_order`；
- `doctor` 1 — N `medical_report`（意向审核医生）；
- `department` 1 — N `medical_report`（推荐科室）；
- `account` 1 — N `message_notification`；
- `account` 1 — N `audit_log`。

### 多对多

- `account` N — N `role`，通过 `account_role`；
- `role` N — N `permission`，通过 `role_permission`。

### 多态关联

- `message_notification.related_id` 根据 `related_type` 指向不同业务表；
- `audit_log.target_id` 根据 `target_type` 指向不同业务对象；
- `file_resource` 使用两个可空消息外键实现“二选一”的附件关联。

### JSON 内部结构

以下字段内部有业务结构，但不是独立关系表：

- `doctor.specialties`；
- `patient_health_profile.allergies/chronic_diseases/medical_history/surgeries`；
- `patient_case.symptoms/medications/follow_ups`；
- `mdt_stage_summary.content`；
- `mdt_final_opinion.content/review_content`；
- `medical_report.report_content`；
- `audit_log.detail`；
- `system_setting.setting_value`。

> ER 图使用实际表名；关系线对应实际外键或明确标注的逻辑关联。为避免图过于庞大，图中不展开全部属性，完整字段见第四章，外键列见附录 B.2。

## 5.2 账号、权限与人员关系图

```mermaid
erDiagram
  account ||--o{ account_role : has
  role ||--o{ account_role : assigned
  role ||--o{ role_permission : grants
  permission ||--o{ role_permission : included
  account ||--o| doctor : doctor_profile
  account ||--o| patient : patient_profile
  patient ||--o| patient_health_profile : has
  patient ||--o{ patient_case : has
  doctor ||--o{ patient_case : treats
  department ||--o{ patient_case : located_in
  doctor ||--o{ doctor_patient_relation : relates
  patient ||--o{ doctor_patient_relation : relates
  organization ||--o{ department : contains
  department ||--o{ department : parent_child
  doctor ||--o{ doctor_affiliation : works_at
  organization ||--o{ doctor_affiliation : employs
  department ||--o{ doctor_affiliation : assigns
```

说明：

- `doctor` 和 `patient` 都通过 `account_id` 关联统一账号；
- 医生与机构/科室的多对多关系通过 `doctor_affiliation`；
- `department` 的自关联只允许两级，具体由触发器和应用层校验。

## 5.3 AI 问诊、医疗报告、审核任务与支付订单关系图

```mermaid
erDiagram
  patient ||--o{ ai_consultation : starts
  ai_consultation ||--o{ ai_consultation_message : contains
  ai_consultation_message ||--o{ file_resource : ai_attachment
  ai_consultation ||--o| medical_report : ai_source
  patient ||--o{ medical_report : owns
  doctor ||--o{ medical_report : reviews
  doctor ||--o{ medical_report : preferred_reviewer
  department ||--o{ medical_report : recommended_department
  medical_report ||--o{ report_review_task : has
  doctor ||--o{ report_review_task : reviews
  medical_report ||--o{ payment_order : has
```

说明：

- 一个 AI 问诊可以有多条消息；
- 一个 AI 问诊最多一份报告，由 `ai_consultation_id` 唯一索引保证；
- 报告患者和来源患者一致性由后端校验；
- 文件附件通过 `file_resource.ai_consultation_message_id` 关联消息；
- 一个报告可以有多条历史审核任务，但活动任务由 `active_report_id` 唯一索引限制为最多一条；
- 一个报告可以有多笔历史支付订单，但活动订单由 `active_report_id` 唯一索引限制为最多一笔；
- `preferred_reviewer_doctor_id` 是意向审核医生，`reviewer_doctor_id` 是当前正式审核医生；
- `recommended_department_id` 用于无关联医生时的推荐科室，不自动建立医患关系。

## 5.4 MDT 会诊关系图

```mermaid
erDiagram
  patient ||--o{ mdt_consultation : participates
  doctor ||--o{ mdt_consultation : archives
  mdt_consultation ||--o{ mdt_consultation_doctor : has
  doctor ||--o{ mdt_consultation_doctor : joins
  mdt_consultation ||--o{ mdt_stage_summary : has
  doctor ||--o{ mdt_stage_summary : confirms
  mdt_consultation ||--o{ mdt_final_opinion : has
  doctor ||--o{ mdt_final_opinion : reviews
  mdt_consultation ||--o{ mdt_consultation_message : contains
  doctor ||--o{ mdt_consultation_message : sends
  patient ||--o{ mdt_consultation_message : sends
  mdt_consultation_message ||--o{ file_resource : mdt_attachment
  mdt_consultation ||--o| medical_report : mdt_source
```

说明：

- `mdt_consultation_doctor` 中 `role_type=1` 表示发起医生，最多一名；
- `mdt_consultation.archived_version` 逻辑指向 `mdt_final_opinion.version`，不建立外键；
- 一个 MDT 会诊最多一份报告，由 `mdt_consultation_id` 唯一索引保证；
- 阶段总结和最终意见都可以有多个版本；
- 患者和医生消息通过 `sender_type`、`doctor_id`、`patient_id` 和 CHECK 保证身份组合；
- 收费方案、患者确认金额、确认时间和调价次数保存在 `mdt_consultation` 主表，不新增独立收费表；
- AI 协作状态、步骤和轮次保存在 `mdt_consultation`，最终意见仍使用 `mdt_final_opinion`；
- MDT 报告由最终意见确认自动完成审核，不创建 `report_review_task`；
- 收费 MDT 报告确认后创建 `payment_order`，免费 MDT 报告确认后直接开放。

## 5.5 系统管理关系图

```mermaid
erDiagram
  account ||--o{ audit_log : operates
  account ||--o{ message_notification : receives
  account ||--o{ system_setting : updates
  doctor_patient_relation ||--o{ message_notification : logical_related
  mdt_consultation ||--o{ message_notification : logical_related
  medical_report ||--o{ message_notification : logical_related
```

说明：

- 最后三条是**业务多态跳转关系**，`message_notification.related_id` 没有外键；
- 实际存在性、接收人权限和跳转权限由后端校验；
- `audit_log.target_type/target_id` 同样是多态对象，没有外键；
- `system_setting.updated_by_account_id` 是唯一真实外键，用于记录最后修改人。

---

# 第六章 核心业务数据流程

## 6.1 用户与权限流程

```text
账号创建/注册
→ account
→ account_role
→ role
→ role_permission
→ permission
→ 后端计算权限集合
→ 进入患者/医生/管理员页面
```

数据库负责：

- 账号唯一；
- 账号-角色唯一；
- 角色-权限唯一；
- 角色、权限、账号外键存在。

后端负责：

- 密码哈希校验；
- 账号状态检查；
- 角色状态和权限状态检查；
- 登录失败锁定、Token、会话；
- 页面和接口权限。

## 6.2 医患关系流程

```text
医生邀请患者 / 患者申请医生
→ doctor_patient_relation(status=pending, initiator=doctor/patient)
→ 对方接受/拒绝
→ accepted / rejected
→ accepted 后医生可查询关联患者
```

数据库保证：

- 同一医生与患者只有一条关系；
- `initiator` 只能是 doctor/patient；
- `status` 只能是 pending/accepted/rejected/cancelled；
- 医生、患者外键存在。

后端负责：

- 谁可以发起；
- 谁可以处理；
- 被拒绝后再次申请时更新原记录；
- `accepted` 后才允许医生访问患者管理数据；
- 医生接受患者关联或患者接受医生邀请后，可为该患者待审 AI 报告创建 `report_review_task`。MDT 报告不创建审核任务。

## 6.3 AI 问诊与 AI 报告流程

```text
患者发起问诊
→ ai_consultation(status=0)
→ ai_consultation_message 逐条保存
→ 问诊结束(status=1, ended_at)
→ 创建 medical_report(report_type=1, ai_consultation_id, review_status=0)

患者选择审核医生
  ├─ 已有 accepted 医患关系
  │    → medical_report.reviewer_doctor_id 写入
  │    → 创建 report_review_task(pending_accept)
  └─ 无 accepted 医患关系
       → 创建医患关系申请/邀请
       → medical_report.preferred_reviewer_doctor_id 写入
       → 医生接受关联后再创建 report_review_task

医生接受审核任务
→ report_review_task(status=1)
→ medical_report.review_status=3, review_started_at

审核通过
→ report_review_task(status=3, outcome=1, completed_at, closed_at)
→ medical_report.review_status=1, reviewed_at
→ 创建 payment_order(status=0, amount=平台价格快照)

患者支付
→ payment_order(status=1, paid_at)
→ medical_report.published_at = 首次开放时间
→ 患者查看完整报告

审核退回
→ report_review_task(status=3, outcome=2, completed_at, closed_at)
→ medical_report.review_status=2, reviewed_at
→ 不创建支付订单
→ 修改后重新提交：medical_report 回 0，创建新的审核任务
```

数据库保证：

- 一次问诊多条消息；
- 消息顺序唯一；
- 消息类型合法；
- 报告来源唯一；
- 报告审核字段组合合法；
- 报告审核任务状态与时间组合合法；
- 同一报告同时最多一个活动审核任务；
- 来源、审核医生、患者外键存在；
- 同一报告同时最多一笔活动支付订单。

后端负责：

- 问诊是否已完成；
- 报告患者是否与问诊患者一致；
- 患者是否与该医生存在 accepted 医患关系；
- 审核医生权限和任务归属；
- 审核任务状态机、报告状态机；
- 审核通过时生成订单、退回时不生成订单；
- 平台价格读取和订单金额快照；
- 报告访问权限；
- 防止 AI 直接审核通过或开放报告。

## 6.4 MDT 会诊流程

```text
医生发起会诊
→ mdt_consultation(status=0, stage=1, fee_type, fee_amount)
→ mdt_consultation_doctor(role_type=1, participation_status=1)
→ 邀请其他医生
→ mdt_consultation_doctor(role_type=2, participation_status=0)
→ 邀请患者
→ mdt_consultation.patient_participation=1
→ 医生接受/拒绝 → participation_status=1/2，拒绝写医生 decline_reason
→ 患者接受/拒绝 → patient_participation=2/3，患者拒绝写 patient_decline_reason
→ 患者明确确认收费方案
   → fee_confirmed_amount = fee_amount
   → fee_confirmed_at 非空
→ 进入会诊
→ status=1, started_at
→ 保存 mdt_consultation_message
→ 附件写入 file_resource
→ 工作流 stage 1–5
→ 阶段总结 mdt_stage_summary
→ 医生结束会诊，进入 AI 协作
   → collaboration_status: idle → pending → analyzing
   → 最终意见 mdt_final_opinion
   → 医生可保存审核版本，可要求重新讨论
   → collaboration_status: awaiting_review → revising → analyzing
→ 医生确认最终意见
   → mdt_final_opinion.status=2
   → 生成 MDT 报告
   → MDT 报告自动完成审核(review_status=1)
   → 不创建 report_review_task
   → 会诊完成(status=2, ended_at, stage=5)
   → 免费：published_at 写入，患者可查看
   → 收费：创建 payment_order(status=0)，患者支付后开放
→ 最终意见已确认后归档(archived_at/archived_by/archived_version)
```

顺序说明：

- 收费方案由医生确定，免费会诊金额为 0，收费会诊金额大于 0；
- 患者必须确认收费方案，未确认不能进入会诊室、不能结束会诊；
- 医生调价会清空 `fee_confirmed_amount/fee_confirmed_at` 并增加 `fee_revision`，患者必须重新确认；
- AI 协作状态只使用 0–5，归档由 archived 字段表达；
- 最终意见确认时生成报告并自动完成 MDT 报告审核，不进入 `report_review_task`；
- 归档要求最终意见已确认，归档不是报告生成或患者支付的前置条件；
- 报告自动审核、患者支付开放和会诊归档是相关但独立的流程；
- 数据库不强制这些顺序，后端事务和状态机负责。

### 多个不同层级的状态

| 层级 | 字段 | 取值作用 |
|---|---|---|
| 会诊整体 | `mdt_consultation.status` | 0 待开始、1 进行中、2 已完成、3 已取消 |
| 工作流阶段 | `mdt_consultation.stage` | 1 病例整理、2 专科分析、3 多方讨论、4 阶段总结、5 综合意见 |
| 患者参与 | `mdt_consultation.patient_participation` | 0 待邀请、1 已邀请、2 已接受、3 已拒绝、4 已加入、5 已参加、6 缺席 |
| 医生参与 | `mdt_consultation_doctor.participation_status` | 0 待接受、1 已接受、2 已拒绝、3 已加入、4 已参加、5 缺席 |
| 收费确认 | `fee_type`、`fee_amount`、`fee_confirmed_amount`、`fee_confirmed_at`、`fee_revision` | 免费/收费、当前金额、患者确认快照和调价次数 |
| AI 协作 | `mdt_consultation.collaboration_status` | 0 idle、1 pending、2 analyzing、3 awaiting_review、4 revising、5 confirmed |
| AI 展示进度 | `mdt_consultation.ai_step`、`ai_round` | 展示步骤和重新讨论轮次 |
| 阶段总结 | `mdt_stage_summary.status` | 0 待医生确认、1 已确认 |
| 最终意见 | `mdt_final_opinion.status` | 0 待医生审核、1 审核版本已保存、2 已确认 |
| 归档 | `archived_at`、`archived_by`、`archived_version` | 是否归档及归档版本 |

这些状态不能合并：

- 会诊进行中可以在阶段 3；
- 会诊已完成但未归档；
- 患者拒绝不自动取消会诊；
- 医生拒绝不自动取消会诊；
- 最终意见已确认不等于收费 MDT 报告已完成支付；
- 最终意见已确认会生成 MDT 报告并自动完成审核，但不创建审核任务；
- 归档不等于报告已支付解锁。

数据库 CHECK 只保证单行状态组合，跨表状态机由后端事务控制。

## 6.5 医疗报告审核与开放流程

```text
AI 报告生成
→ review_status=0, reviewer_doctor_id 为空
→ 患者选择审核医生

  ├─ 已有关联医生
  │    → report_review_task(status=0, pending_accept)
  │    → reviewer_doctor_id 写入
  └─ 无关联医生
       → preferred_reviewer_doctor_id 写入
       → 先建立医患关联
       → 医生接受后创建 report_review_task

医生接受任务
→ report_review_task(status=1)
→ report.review_status=3, review_started_at

审核通过
→ report_review_task(status=3, outcome=1)
→ report.review_status=1, reviewed_at
→ payment_order(status=0)

审核退回
→ report_review_task(status=3, outcome=2)
→ report.review_status=2, reviewed_at
→ 不创建支付订单

报告重新提交
→ report.review_status=0
→ 清空审核字段
→ 创建新的 report_review_task
→ 旧任务保留历史

医生拒绝任务
→ report_review_task(status=2)
→ 清除正式审核医生和意向审核医生
→ report.review_status=0

患者更换审核医生
→ 旧活动任务 status=4 cancelled
→ 创建新任务
→ 旧任务保留历史
```

MDT 报告流程：

```text
医生确认最终意见
→ 生成 medical_report(report_type=2)
→ report.review_status=1
→ 写入 reviewer_doctor_id/review_started_at/reviewed_at
→ 不创建 report_review_task
→ 免费 MDT：published_at 写入，直接开放
→ 收费 MDT：创建 payment_order(status=0)
```

状态映射：

| 业务状态 | 数据库表达 |
|---|---|
| 待选择审核医生 | `review_status=0`，无活动任务，`reviewer_doctor_id` 为空 |
| 待关联医生 | `review_status=0`，无活动任务，`preferred_reviewer_doctor_id` 非空 |
| 等待医生接受任务 | 活动 `report_review_task.status=0` |
| 医生审核中 | 活动 `report_review_task.status=1`，`review_status=3` |
| 审核通过 | `review_status=1`，AI 报告对应任务 completed/outcome=approved |
| 审核退回 | `review_status=2`，任务 completed/outcome=returned |
| 审核任务被拒绝 | 任务 `status=2`，报告回到待选择状态 |
| 患者换医生 | 旧任务 `status=4`，新任务保留 |
| MDT 报告审核完成 | `review_status=1`，无 `report_review_task` |
| 报告可查看 | 审核通过 + 有效 paid 订单，或免费 MDT 审核通过 |

说明：

- `reviewer_doctor_id` 是当前正式审核医生，`preferred_reviewer_doctor_id` 是患者意向审核医生；
- 报告审核任务通过 `active_report_id` 生成列和唯一索引限制同一报告同时最多一个活动任务；
- 审核任务状态与报告状态由后端事务同步，数据库只校验单行字段组合；
- 支付状态与审核状态相互独立，支付成功不修改 `review_status`；
- `published_at` 记录首次开放时间，不能单独作为患者访问判断条件；
- 报告版本表没有建立，`version` 只是当前正文版本号；完整任务历史由 `report_review_task` 保存。

## 6.6 文件上传流程

```text
选择文件
→ 文件服务保存二进制，返回 storage_key
→ 后端写入 file_resource
   original_filename
   storage_key
   mime_type
   file_size_bytes
   ai_consultation_message_id 或 mdt_consultation_message_id
→ 消息详情按消息 ID 查询文件
→ 下载时后端校验消息可见性和业务权限
→ 从外部存储读取二进制
```

数据库不保存：

- 文件二进制；
- 真实磁盘路径；
- 访问令牌；
- 外部存储密钥。

`storage_key` 唯一且区分大小写，避免不同对象 key 被误判为同一文件。

## 6.7 消息通知流程

```text
业务事件发生
→ 在业务事务中写入 message_notification
→ 接收人查询通知列表
→ 未读统计
→ 标记已读：is_read=1, read_at
→ 逻辑删除：is_deleted=1, deleted_at
→ 点击通知：related_type + related_id
→ 后端校验业务记录存在性和访问权限
→ 跳转
```

数据库保证：

- 通知类型与关联类型匹配；
- 已读/未读与时间一致；
- 删除/未删除与时间一致；
- 标题和内容非空；
- 接收账号外键存在。

后端负责：

- 生成哪些通知；
- 通知接收人；
- 多态关联记录是否存在；
- 接收人是否有权限跳转。

## 6.8 管理员操作审计

```text
管理员执行关键操作
→ 业务事务
→ 写入 audit_log
   operator_account_id
   operation_module
   operation_type
   target_type/target_id
   operation_result
   detail
→ 管理端查询审计记录
```

数据库保证：

- 操作人账号存在；
- 模块、类型、描述非空；
- 有 target_id 时必须有 target_type；
- 操作结果 1/2。

数据库不保证：

- 只有管理员能写；
- 已写入日志不可修改/删除；
- 敏感信息不进入 detail。

这些由后端权限、应用账号授权和代码规范保证。`audit_log` 没有 `updated_at`，也不设计更新接口。

---

## 6.9 支付订单与报告开放流程

```text
AI 报告审核通过
→ payment_order(status=0, amount=平台价格快照, price_source=1)

收费 MDT 报告审核确认
→ payment_order(status=0, amount=fee_confirmed_amount, price_source=2)

免费 MDT 报告审核确认
→ 不创建 payment_order
→ published_at 写入，直接开放

患者支付
→ payment_order.status=1, paid_at, payment_trade_no
→ medical_report.published_at = 首次开放时间
→ 患者满足访问条件

管理员关闭未支付订单
→ payment_order.status=2, closed_at

管理员退款已支付订单
→ payment_order.status=3, refunded_at
→ 报告和历史订单保留
→ 患者不再满足完整报告访问条件
```

数据库保证：

- 订单金额是下单快照；
- 同一报告可保留多笔不同状态的历史订单，但同一时间最多一笔 pending 或 paid 订单；
- 订单状态与支付、关闭、退款时间组合合法；
- 支付成功不修改报告审核状态；
- 退款或关闭后允许重新创建订单；
- 免费 MDT 不创建订单。

后端负责：

- 读取 AI 平台价格或 MDT 患者确认金额；
- 计算价格来源；
- 防止同一报告重复创建活动订单；
- 支付回调幂等；
- 关闭、退款权限和审计；
- 在返回报告正文前再次校验审核、免费/支付条件；
- 退款/关闭后拒绝完整报告访问。

数据库不新增支付流水表，当前订单表保存订单金额快照、支付渠道和交易号。

# 第七章 重要字段与状态字典

## 7.1 账号与权限

| 字段 | 编码 | 含义 | 数据库约束/说明 |
|---|---|---|---|
| `account.status` | 0 | 禁用 | 无 CHECK，由后端控制 |
| `account.status` | 1 | 启用 | 无 CHECK |
| `account.status` | 2 | 锁定 | 无 CHECK |
| `role.status` | 0 | 禁用 | 无 CHECK，由后端控制 |
| `role.status` | 1 | 启用 | 无 CHECK |
| `role.is_system` | 0 | 非内置 | 无 CHECK |
| `role.is_system` | 1 | 内置 | 无 CHECK |
| `permission.status` | 0 | 禁用 | 无 CHECK，由后端控制 |
| `permission.status` | 1 | 启用 | 无 CHECK |

## 7.2 机构、科室、医生、患者

| 字段 | 编码 | 含义 | 数据库约束/说明 |
|---|---|---|---|
| `organization.status` | 0/1 | 停用/启用 | CHECK |
| `department.status` | 0/1 | 停用/启用 | CHECK |
| `doctor.gender` | male/female/unknown | 性别 | CHECK |
| `doctor.status` | 0/1 | 停用/启用 | CHECK |
| `doctor_affiliation.is_primary` | 0/1 | 非主要/主要执业 | CHECK |
| `doctor_affiliation.status` | 0/1 | 停用/启用 | CHECK |
| `patient.gender` | male/female/unknown | 性别 | CHECK |
| `patient.blood_type` | A/B/AB/O/unknown | 血型 | CHECK，允许 NULL |

## 7.3 患者健康档案与病例

| 字段 | 编码 | 含义 | 数据库约束/说明 |
|---|---|---|---|
| `patient_health_profile.message_notification` | 0/1 | 消息提醒 | CHECK |
| `patient_health_profile.report_notification` | 0/1 | 报告提醒 | CHECK |
| `patient_health_profile.follow_up_notification` | 0/1 | 随访提醒 | CHECK |
| `patient_health_profile.share_medical_records` | 0/1 | 病历共享 | CHECK |
| `patient_health_profile.research_consent` | 0/1 | 科研授权 | CHECK |
| `patient_case.visit_type` | initial/follow_up/other | 初诊/复诊/其他 | CHECK |
| `patient_case.status` | follow_up | 随访中 | CHECK |
| `patient_case.status` | pending_revisit | 待复诊 | CHECK |
| `patient_case.status` | closed | 已结案 | CHECK |

## 7.4 医患关系

| 字段 | 编码 | 含义 | 数据库约束/说明 |
|---|---|---|---|
| `doctor_patient_relation.initiator` | doctor | 医生发起 | CHECK |
| `doctor_patient_relation.initiator` | patient | 患者发起 | CHECK |
| `doctor_patient_relation.status` | pending | 待处理 | CHECK |
| `doctor_patient_relation.status` | accepted | 已接受 | CHECK |
| `doctor_patient_relation.status` | rejected | 已拒绝 | CHECK |
| `doctor_patient_relation.status` | cancelled | 已取消 | CHECK |

## 7.5 AI 问诊

| 字段 | 编码 | 含义 | 数据库约束/说明 |
|---|---|---|---|
| `ai_consultation.status` | 0 | 进行中 | CHECK |
| `ai_consultation.status` | 1 | 已完成 | CHECK |
| `ai_consultation.status` | 2 | 已取消 | CHECK |
| `ai_consultation_message.sender_type` | 1 | 患者 | CHECK |
| `ai_consultation_message.sender_type` | 2 | AI 主智能体 | CHECK |
| `ai_consultation_message.sender_type` | 3 | AI 专业智能体 | CHECK |
| `ai_consultation_message.sender_type` | 4 | 系统 | CHECK |
| `ai_consultation_message.content_type` | 1 | 文本 | CHECK |
| `ai_consultation_message.content_type` | 2 | 图片 | CHECK |
| `ai_consultation_message.content_type` | 3 | 文件 | CHECK |

## 7.6 MDT 会诊

### 会诊整体状态

| 字段 | 编码 | 含义 |
|---|---|---|
| `mdt_consultation.status` | 0 | 待开始 |
| `mdt_consultation.status` | 1 | 进行中 |
| `mdt_consultation.status` | 2 | 已完成 |
| `mdt_consultation.status` | 3 | 已取消 |

### 工作流阶段

| 字段 | 编码 | 含义 |
|---|---|---|
| `mdt_consultation.stage` | 1 | 病例整理与任务分配 |
| `mdt_consultation.stage` | 2 | 专科独立分析 |
| `mdt_consultation.stage` | 3 | 多方讨论与互动 |
| `mdt_consultation.stage` | 4 | 阶段性总结 |
| `mdt_consultation.stage` | 5 | 综合意见与医生确认 |

### AI 协作状态

| 字段 | 编码 | 含义 |
|---|---|---|
| `mdt_consultation.collaboration_status` | 0 | idle |
| `mdt_consultation.collaboration_status` | 1 | pending |
| `mdt_consultation.collaboration_status` | 2 | analyzing |
| `mdt_consultation.collaboration_status` | 3 | awaiting_review |
| `mdt_consultation.collaboration_status` | 4 | revising |
| `mdt_consultation.collaboration_status` | 5 | confirmed |

归档不占用 `collaboration_status` 值，仍由 `archived_at/archived_by/archived_version` 表达；`ai_step` 记录 0–6 的展示步骤，`ai_round` 记录重新讨论轮次。

### 收费确认

| 字段 | 编码/说明 | 含义 |
|---|---|---|
| `mdt_consultation.fee_type` | 0 | 免费 |
| `mdt_consultation.fee_type` | 1 | 收费 |
| `mdt_consultation.fee_confirmed_at` | 非空 | 患者已确认收费方案 |
| `mdt_consultation.fee_confirmed_amount` | 与当前 fee_amount 一致 | 患者确认金额快照 |
| `mdt_consultation.fee_revision` | 递增整数 | 医生调价次数 |

### 患者参与状态

| 编码 | 含义 |
|---|---|
| 0 | 待邀请 |
| 1 | 已邀请 |
| 2 | 已接受 |
| 3 | 已拒绝 |
| 4 | 已加入 |
| 5 | 已参加 |
| 6 | 缺席 |

### 医生角色与参与状态

| 字段 | 编码 | 含义 |
|---|---|---|
| `mdt_consultation_doctor.role_type` | 1 | 发起医生 |
| `mdt_consultation_doctor.role_type` | 2 | 参与医生 |
| `mdt_consultation_doctor.participation_status` | 0 | 待接受 |
| `mdt_consultation_doctor.participation_status` | 1 | 已接受 |
| `mdt_consultation_doctor.participation_status` | 2 | 已拒绝 |
| `mdt_consultation_doctor.participation_status` | 3 | 已加入 |
| `mdt_consultation_doctor.participation_status` | 4 | 已参加 |
| `mdt_consultation_doctor.participation_status` | 5 | 缺席 |

### 阶段总结与最终意见

| 字段 | 编码 | 含义 |
|---|---|---|
| `mdt_stage_summary.status` | 0 | 待医生确认 |
| `mdt_stage_summary.status` | 1 | 已确认 |
| `mdt_final_opinion.status` | 0 | 待医生审核 |
| `mdt_final_opinion.status` | 1 | 医生审核版本已保存，待最终确认 |
| `mdt_final_opinion.status` | 2 | 医生已确认 |

### MDT 消息

| 字段 | 编码 | 含义 |
|---|---|---|
| `mdt_consultation_message.sender_type` | 1 | 医生 |
| `mdt_consultation_message.sender_type` | 2 | 患者 |
| `mdt_consultation_message.sender_type` | 3 | AI 主智能体 |
| `mdt_consultation_message.sender_type` | 4 | AI 专业智能体 |
| `mdt_consultation_message.sender_type` | 5 | 系统 |
| `message_category` | 1 | 普通交流 |
| `message_category` | 2 | 患者补充资料 |
| `visibility_type` | 1 | 公开消息 |
| `visibility_type` | 2 | 内部消息 |
| `review_status` | 0 | 无需审核 |
| `review_status` | 1 | 待审核 |
| `review_status` | 2 | 已通过 |
| `review_status` | 3 | 已驳回 |
| `content_type` | 1 | 文本 |
| `content_type` | 2 | 图片 |
| `content_type` | 3 | 文件 |
| `content_type` | 4 | 系统消息 |
| `content_origin` | 1 | 人工输入 |
| `content_origin` | 2 | ASR 原始转写 |
| `content_origin` | 3 | 人工修正 |

## 7.7 医疗报告

| 字段 | 编码 | 含义 |
|---|---|---|
| `medical_report.report_type` | 1 | AI 问诊报告 |
| `medical_report.report_type` | 2 | MDT 会诊报告 |
| `medical_report.review_status` | 0 | 待审核 |
| `medical_report.review_status` | 1 | 审核通过 |
| `medical_report.review_status` | 2 | 审核驳回 |
| `medical_report.review_status` | 3 | 审核中 |

补充：

- `review_status=1`：报告审核通过；
- AI 报告可查看：`review_status=1` 且存在有效 paid 订单；
- 免费 MDT 报告可查看：`review_status=1` 且 `fee_type=0`；
- 收费 MDT 报告可查看：`review_status=1` 且存在有效 paid 订单；
- `published_at` 记录首次满足开放条件的时间，不再作为唯一访问判断条件；
- `review_status=0`：报告待审核，可能正在等待患者选择医生或医生接受任务；
- `review_status=2`：报告已退回，未开放；
- `review_status=3`：医生审核中。

## 7.8 文件资源

`file_resource` 没有统一“关联类型”字段，使用两个消息外键表达：

| 字段状态 | 含义 |
|---|---|
| `ai_consultation_message_id` 非空，`mdt_consultation_message_id` 为空 | AI 问诊附件 |
| `ai_consultation_message_id` 为空，`mdt_consultation_message_id` 非空 | MDT 会诊附件 |
| 两者都为空或都非空 | 数据库 CHECK 拒绝 |

## 7.9 消息通知

| 字段 | 编码 | 含义 |
|---|---|---|
| `notification_type` | 1 | 医生邀请患者 |
| `notification_type` | 2 | 患者申请关联医生 |
| `notification_type` | 3 | 医生邀请参加 MDT |
| `notification_type` | 4 | 患者收到 MDT 邀请 |
| `notification_type` | 5 | 会诊时间提醒 |
| `notification_type` | 6 | AI 问诊报告审核结果 |
| `notification_type` | 7 | MDT 会诊报告审核结果 |
| `related_type` | 1 | 医患关系 |
| `related_type` | 2 | MDT 会诊 |
| `related_type` | 3 | 医疗报告 |
| `is_read` | 0/1 | 未读/已读 |
| `is_deleted` | 0/1 | 未删除/已删除 |

通知类型与关联类型映射：

| 通知类型 | 允许的 related_type | 业务含义 |
|---|---|---|
| 1、2 | 1 | 医患关系 |
| 3、4、5 | 2 | MDT 会诊 |
| 6、7 | 3 | 医疗报告 |

## 7.10 审计与系统设置

| 字段 | 编码 | 含义 | 约束 |
|---|---|---|---|
| `audit_log.operation_result` | 1 | 成功 | CHECK |
| `audit_log.operation_result` | 2 | 失败 | CHECK |
| `audit_log.operation_module` | 开放字符串 | 操作模块 | CHECK 仅非空 |
| `audit_log.operation_type` | 开放字符串 | 操作类型 | CHECK 仅非空 |
| `system_setting.setting_key` | 开放字符串 | 配置键 | CHECK 非空 |
| `system_setting.setting_value` | JSON | 配置值 | JSON 非空 |

## 7.11 报告审核任务与支付订单

### 报告审核任务

| 字段 | 编码 | 含义 |
|---|---|---|
| `report_review_task.status` | 0 | pending_accept，等待医生接受 |
| `report_review_task.status` | 1 | accepted，医生已接受，审核中 |
| `report_review_task.status` | 2 | rejected，医生拒绝任务 |
| `report_review_task.status` | 3 | completed，审核完成 |
| `report_review_task.status` | 4 | cancelled，任务取消 |
| `report_review_task.outcome` | 1 | approved，审核通过 |
| `report_review_task.outcome` | 2 | returned，退回修改 |

补充：

- `outcome` 仅 completed 状态填写；
- completed 状态必须同时有 `completed_at`、`closed_at`；
- rejected/cancelled 状态只要求 `closed_at` 非空；
- accepted_at 在 cancelled 状态下可以为空或保留；
- MDT 报告不创建审核任务。

### 支付订单

| 字段 | 编码 | 含义 |
|---|---|---|
| `payment_order.status` | 0 | pending，待支付 |
| `payment_order.status` | 1 | paid，已支付 |
| `payment_order.status` | 2 | closed，已关闭 |
| `payment_order.status` | 3 | refunded，已退款 |
| `payment_order.price_source` | 1 | AI 平台统一价格 |
| `payment_order.price_source` | 2 | MDT 患者确认金额 |

补充：

- 同一报告同时最多一笔 pending 或 paid 订单；
- 退款、关闭后允许重新下单；
- 支付成功不改变报告审核状态；
- 订单金额为下单快照；
- 免费 MDT 不创建订单。

---

# 第八章 数据库约束和安全设计

## 8.1 外键约束与 RESTRICT

新增业务外键统一使用：

```text
ON DELETE RESTRICT
ON UPDATE RESTRICT
```

作用：

- 防止删除仍有业务引用的账号、医生、患者、会诊、报告；
- 保护历史医疗数据；
- 防止主键被修改造成关联断裂。

既有 01 的 `account_role`、`role_permission` 使用 `ON UPDATE CASCADE`，属于历史 RBAC 关联表；其他业务表按 RESTRICT 设计。

V002 新增：
- 报告审核任务与报告、医生的外键；
- 支付订单与报告的外键；
- 报告意向审核医生与医生、推荐科室与科室的外键。

## 8.2 CHECK 约束和状态合法性

数据库 CHECK 负责单行字段组合：

- 状态枚举；
- 已读/未读与时间；
- 已删除/未删除与时间；
- 归档字段完整性；
- 报告审核字段组合；
- MDT 最终意见审核/确认字段组合；
- 文件来源二选一；
- 标题、内容、存储 key 非空；
- MDT 收费类型、金额、确认金额和确认时间组合；
- MDT 患者/医生拒绝原因与参与状态组合；
- MDT AI 协作状态、展示步骤和轮次；
- ASR 原始/人工修正文本和 `content_type=1` 组合；
- 报告审核任务状态、审核结果和完成/关闭时间组合；
- 支付订单状态、金额、价格来源和支付/关闭/退款时间组合。

CHECK 不负责：

- 状态转换是否允许；
- 跨表记录是否存在；
- 接收人/操作人是否有权限；
- 来源业务是否已经完成；
- 报告患者是否与来源患者一致。

## 8.3 唯一索引和重复数据防护

关键唯一约束：

- 账号编号、用户名、手机号、邮箱；
- 医生/患者账号一对一；
- 医生/患者业务编号；
- 医患关系医生+患者；
- AI/MDT 报告来源；
- 报告编号；
- 阶段总结/最终意见会诊+版本；
- 会诊消息/问诊消息顺序；
- 文件存储标识；
- 角色/权限编码；
- 账号角色、角色权限关联；
- 同一报告同时最多一个活动审核任务；
- 同一报告同时最多一笔活动支付订单；
- 订单编号；
- 支付交易号（非空时）。

## 8.4 组合索引和查询性能

组合索引服务于：

- 患者问诊历史；
- 患者病例时间线；
- 会诊消息顺序；
- 医生参与会诊；
- 患者报告列表；
- 报告审核任务列表；
- 支付订单列表；
- 未读通知；
- 审计操作历史；
- 机构科室列表。

## 8.5 敏感数据保存边界

数据库保存：

- 密码哈希，不保存明文密码；
- 患者基本资料，不保存身份证明文；
- 报告正文，不保存 AI 内部推理；
- 审计详情，不保存密码、令牌、密钥。

敏感信息不得进入：

- `audit_log.detail`；
- `system_setting.setting_value`；
- 日志和前端 Mock。

数据库不保存：

- JWT 私钥；
- AI API Key；
- 对象存储密钥；
- 数据库连接密码；
- 短信/邮件服务密钥。

## 8.6 患者访问边界

后端必须校验：

- 患者只能查看自己的患者资料、病例、问诊、MDT 和报告；
- 患者只能查看满足开放条件的完整报告：
  - AI 报告：`review_status=1` 且存在有效 paid 支付订单；
  - 免费 MDT：`review_status=1` 且 `fee_type=0`；
  - 收费 MDT：`review_status=1` 且存在有效 paid 支付订单；
- `published_at` 只是首次开放时间，不能单独作为访问条件；
- 支付成功、退款或关闭不改变报告 `review_status`；
- 患者只能查看 `mdt_consultation_message.visibility_type=1` 的消息；
- AI 公开消息必须 `review_status=2` 才展示；
- 患者不能查看 MDT 内部消息和 AI 内部推理。

数据库通过外键和 CHECK 只能保证数据结构合法，不能替代上述权限判断。

## 8.7 医生访问边界

后端必须校验：

- 医生只能访问自己关联的患者；
- 医生只能访问自己参与或发起的 MDT；
- 医生只能处理分配给自己的 AI 报告审核任务，不提供公共待认领队列；
- 医生接受关联后，只能为其负责的待审 AI 报告创建审核任务；
- 医生内部讨论和 AI 内部消息只对有效参与医生开放；
- 医生上传/下载附件必须属于其可访问的消息；
- MDT 报告审核随最终意见确认完成，医生不通过审核任务重复审核 MDT 报告。

## 8.8 文件下载权限

文件表只保存元数据。下载时后端必须：

1. 根据 `ai_consultation_message_id` 或 `mdt_consultation_message_id` 找到消息；
2. 校验当前账号是否为消息所属问诊/会诊的有权用户；
3. 校验消息可见性；
4. 再通过外部存储读取二进制；
5. 不把 `storage_key` 直接暴露为公共 URL。

## 8.9 审计日志保护

`audit_log` 没有 `updated_at`，按追加式设计：

- 普通业务功能不提供 UPDATE/DELETE 接口；
- 应用数据库账号只授予 INSERT/SELECT；
- 需要数据库级强制时，可后续增加保护触发器或独立审计库；
- 当前表结构本身不能阻止高权限账号修改。

## 8.10 数据库、Service、权限层职责

| 层 | 负责 |
|---|---|
| 数据库 DDL | 字段、类型、NULL、默认值、主键、外键、唯一、CHECK、索引 |
| 数据库事务 | 单事务内的原子性、外键存在性、唯一性 |
| Spring Service | 跨表状态机、来源完成校验、患者一致性、审核任务权限、审核权限、MDT 收费确认、最终意见审核、归档版本、通知生成、支付订单和报告访问条件 |
| 权限层 | 患者/医生/管理员访问控制、文件下载、通知跳转、审计写入 |
| 外部基础设施 | 对象存储、AI 模型、WebRTC、邮件/短信 |

V002 新增职责：

- 数据库保证审核任务、支付订单各自的活动唯一性，报告状态组合、收费组合、ASR 组合和拒绝原因组合；
- Spring Service 保证报告状态和审核任务状态同步、患者与医生关系校验、AI 协作状态推进、最终意见确认生成报告、MDT 报告自动审核、订单创建和金额快照；
- 权限层负责患者报告访问、管理员订单关闭/退款和医生审核任务归属。

## 8.11 支付状态与报告审核状态边界

- `medical_report` 不保存支付状态字段，支付状态统一由 `payment_order` 表达；
- AI 报告及收费 MDT 报告审核通过后生成 pending 订单，患者支付成功后生成 paid 订单；
- 免费 MDT 不生成订单；
- 支付成功不修改报告 `review_status`；
- 退款、关闭不删除报告或历史订单，但会使报告不再满足完整报告访问条件；
- 同一报告同时最多一笔 pending 或 paid 订单，退款或关闭后允许重新下单；
- `published_at` 只表示首次满足开放条件的时间，不能替代支付状态查询；
- `report_review_task` 与 `payment_order` 是两个独立的活动唯一约束对象，不能互相替代。

---

# 第九章 数据库索引设计说明

## 9.1 账号与权限

| 查询需求 | 索引 |
|---|---|
| 登录账号查询 | `uk_account_username` |
| 账号编号查询 | `uk_account_account_no` |
| 手机号/邮箱查询 | `uk_account_phone`、`uk_account_email` |
| 账号状态列表 | `idx_account_status` |
| 账号创建时间排序 | `idx_account_created_at` |
| 角色编码查询 | `uk_role_code` |
| 权限编码查询 | `uk_permission_code` |
| 账号角色查询 | `uk_account_role(account_id, role_id)`、`idx_account_role_role_id` |
| 角色权限查询 | `uk_role_permission(role_id, permission_id)`、`idx_role_permission_permission_id` |

组合索引字段顺序说明：

- `(account_id, role_id)` 先按账号过滤，适合“某账号有哪些角色”；
- `role_id` 单列索引服务“某角色被哪些账号使用”；
- `(role_id, permission_id)` 先按角色过滤，适合“某角色有哪些权限”；
- `permission_id` 单列索引服务反查授权。

## 9.2 机构、科室、医生

| 查询需求 | 索引 |
|---|---|
| 机构编码 | `uk_organization_code` |
| 机构状态/名称 | `idx_organization_status`、`idx_organization_name` |
| 机构内科室编码/名称 | `uk_department_org_code`、`uk_department_org_name` |
| 机构科室树 | `idx_department_parent(organization_id, parent_id)` |
| 科室排序 | `idx_department_sort(organization_id, sort_order)` |
| 医生姓名/电话/状态 | `idx_doctor_real_name`、`idx_doctor_phone`、`idx_doctor_status` |
| 医生机构科室 | `idx_affiliation_org_dept` |
| 医生主要执业 | `uk_affiliation_active_primary` |

`(organization_id, parent_id)` 先机构后父科室，适合查询某机构下的一级/二级科室；`(organization_id, sort_order)` 适合同一机构内排序。

## 9.3 患者与医患关系

| 查询需求 | 索引 |
|---|---|
| 患者姓名/电话 | `idx_patient_real_name`、`idx_patient_phone` |
| 患者账号 | `uk_patient_account_id` |
| 患者病例时间线 | `idx_patient_case_patient_visit(patient_id, visit_date)` |
| 病例科室/医生/状态 | `idx_patient_case_department_id`、`idx_patient_case_doctor_id`、`idx_patient_case_status` |
| 医患关系按患者状态 | `idx_relation_patient_status(patient_id, status)` |
| 医患关系按医生状态 | `idx_relation_doctor_status(doctor_id, status)` |

## 9.4 AI 问诊

| 查询需求 | 索引 |
|---|---|
| 患者问诊历史 | `idx_ai_consultation_patient_started(patient_id, started_at)` |
| 问诊状态 | `idx_ai_consultation_status` |
| 问诊消息顺序 | `uk_ai_message_consultation_sequence(consultation_id, sequence_no)` |
| 消息按时间读取 | `idx_ai_message_consultation_created(consultation_id, created_at)` |

消息的 `sequence_no` 唯一索引同时保证顺序和并发去重；时间索引用于按创建时间读取。

## 9.5 MDT 会诊

| 查询需求 | 索引 |
|---|---|
| 患者会诊列表 | `idx_mdt_consultation_patient_status(patient_id, status)` |
| 会诊状态 | `idx_mdt_consultation_status` |
| 预约时间 | `idx_mdt_consultation_scheduled_at` |
| 归档医生 | `idx_mdt_consultation_archived_by` |
| 会诊参与医生 | `uk_mdt_doctor_consultation_doctor(consultation_id, doctor_id)` |
| 医生参与列表 | `idx_mdt_doctor_participation(doctor_id, participation_status)` |
| 发起医生唯一 | `uk_mdt_doctor_initiator(initiator_consultation_id)` |
| 阶段总结版本 | `uk_mdt_stage_summary_consultation_version` |
| 最终意见版本 | `uk_mdt_final_opinion_consultation_version` |
| 最终意见审核/确认医生 | `idx_mdt_final_opinion_reviewed_by`、`idx_mdt_final_opinion_confirmed_by` |
| 会诊消息顺序 | `uk_mdt_message_consultation_sequence` |
| 公开/审核消息 | `idx_mdt_message_consultation_visibility` |
| 医生/患者消息 | `idx_mdt_message_doctor_id`、`idx_mdt_message_patient_id` |

## 9.6 医疗报告

| 查询需求 | 索引 |
|---|---|
| 报告编号 | `uk_medical_report_no` |
| 报告来源唯一 | `uk_medical_report_ai_source`、`uk_medical_report_mdt_source` |
| 患者报告列表/状态过滤 | `idx_medical_report_patient_status(patient_id, review_status, published_at)` |
| 医生审核列表 | `idx_medical_report_reviewer_status(reviewer_doctor_id, review_status)` |
| 按类型和工作台筛选 | `idx_medical_report_type_status(report_type, review_status, updated_at)` |
| 意向审核医生 | `idx_medical_report_preferred_reviewer` |
| 推荐科室 | `idx_medical_report_recommended_department` |

报告基础查询条件：

```text
patient_id = ?
review_status = 1
```

完整报告访问还需要进一步满足：

- AI 报告：存在有效 paid 订单；
- 免费 MDT：`fee_type=0`；
- 收费 MDT：存在有效 paid 订单。

组合索引负责缩小报告范围；订单有效性和免费条件由后端结合 `payment_order` 与 `mdt_consultation` 校验。`published_at` 可以作为首次开放时间展示，但不能单独作为访问条件。

## 9.7 报告审核任务与支付订单

| 查询需求 | 索引 |
|---|---|
| 报告审核任务列表 | `idx_report_review_task_report_status(report_id, status)` |
| 医生审核任务列表 | `idx_report_review_task_doctor_status(doctor_id, status)` |
| 按状态和创建时间筛选任务 | `idx_report_review_task_status_created(status, created_at)` |
| 同一报告最多一个活动任务 | `uk_report_review_task_active_report(active_report_id)` |
| 报告支付订单列表 | `idx_payment_order_report_status(report_id, status)` |
| 按状态和创建时间筛选订单 | `idx_payment_order_status_created(status, created_at)` |
| 按支付时间查询订单 | `idx_payment_order_paid_at(paid_at)` |
| 同一报告最多一笔活动订单 | `uk_payment_order_active_report(active_report_id)` |
| 订单编号 | `uk_payment_order_no(order_no)` |
| 支付交易号 | `uk_payment_order_trade_no(payment_trade_no)` |

`active_report_id` 是生成列，只有活动状态（审核任务的 pending_accept/accepted、支付订单的 pending/paid）才等于 `report_id`；历史数据为 NULL，因此唯一索引不会阻塞历史任务或历史订单。

## 9.8 文件、通知、审计

| 查询需求 | 索引 |
|---|---|
| AI 消息附件 | `idx_file_resource_ai_message` |
| MDT 消息附件 | `idx_file_resource_mdt_message` |
| 文件 storage_key 查找 | `uk_file_resource_storage_key` |
| 通知列表 | `idx_notification_recipient_list(recipient_account_id, is_deleted, created_at)` |
| 未读通知 | `idx_notification_recipient_unread(recipient_account_id, is_deleted, is_read, created_at)` |
| 按业务对象追通知 | `idx_notification_related(related_type, related_id)` |
| 管理员操作历史 | `idx_audit_log_operator_time` |
| 按模块查审计 | `idx_audit_log_module_time` |
| 按对象查审计 | `idx_audit_log_target_time` |
| 失败操作 | `idx_audit_log_result_time` |
| 配置修改人 | `idx_system_setting_updated_by` |

## 9.9 JSON 索引说明

当前没有为 JSON 内部字段建立索引：

- `doctor.specialties` 目前只用于展示；
- 报告正文、阶段总结、最终意见按整份读取；
- 健康档案和病例 JSON 不按内部数组元素过滤；
- 如未来需要按擅长领域筛选，可评估生成列索引或独立标签表。

---

# 第十章 数据库初始化与迁移说明

## 10.1 当前 SQL 文件

初始化目录：

```text
database/sql/01_account_permission.sql
database/sql/02_organization_department.sql
database/sql/03_doctor_patient.sql
database/sql/04_patient_profile_case.sql
database/sql/05_doctor_patient_relation.sql
database/sql/06_ai_consultation.sql
database/sql/07_mdt_consultation.sql
database/sql/08_mdt_consultation_message.sql
database/sql/09_medical_report.sql
database/sql/10_file_resource.sql
database/sql/11_message_notification.sql
database/sql/12_audit_log.sql
database/sql/13_system_setting.sql
```

`01—13` 是基础初始化脚本，共创建 25 张基础表。

历史迁移：

```text
database/migrations/V001_p0_p1_hardening.sql
```

V001 用于旧版 01—12 数据库升级到 25 表结构，是历史迁移记录。

当前增量迁移：

```text
database/migrations/V002_business_workflow.sql
```

V002 在 25 张基础表上新增 `report_review_task`、`payment_order` 两张表，并修改 4 张现有表，当前数据库达到 27 张表。

V002 配套检查脚本：

```text
database/migrations/V002_precheck.sql   -- 迁移前只读检查
database/migrations/V002_verify.sql    -- 迁移后只读验证
```

## 10.2 全新数据库

按 `01—13` 顺序执行基础初始化，然后执行 V002：

```text
01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 → 09 → 10 → 11 → 12 → 13 → V002
```

预期 27 张表。

不执行 `V001_p0_p1_hardening.sql`，因为 `01—13` 已经包含 V001 对应结构；V002 用于补充报告审核任务、支付订单和 MDT 业务字段。

如果后续将 V002 合并进初始化脚本，需要同步更新 V002 迁移说明和本章文件列表，避免全新库和增量库产生不同结构。

## 10.3 旧版数据库迁移

如果数据库已经执行过旧版 01—12，需要升级：

1. 只读核对实际表、字段、CHECK、外键和索引；
2. 备份数据库；
3. 执行 `V001_p0_p1_hardening.sql` 一次，升级到 25 张表；
4. 执行 `V002_precheck.sql` 检查 V002 前置条件；
5. 执行 `V002_business_workflow.sql` 一次，升级到 27 张表；
6. 执行 `V002_verify.sql` 验证。

V001 已包含 `system_setting` 创建，因此旧库升级时不要再单独执行 `13_system_setting.sql`。

## 10.4 已完成 V001 的当前数据库

当前 `medbuddy` 数据库已经完成 V001 和 V002，共 27 张表：

- 不重复执行 V001；
- 不重复执行 V002；
- 不重新执行 `01—13`；
- 保留 V001 作为历史迁移记录，保留 V002 作为当前增量迁移记录；
- 修改业务数据时直接按当前 27 表结构操作。

当前 27 表结构由以下两部分组成：

- V001 对应的 25 张基础表；
- V002 新增的 2 张表及 17 个新增字段。

V002 不修改 V001 文件，不删除或重建现有表。

## 10.5 `CREATE TABLE IF NOT EXISTS` 的风险

所有初始化脚本使用 `CREATE TABLE IF NOT EXISTS`，它只保证表存在，**不会**为已存在的旧表补列、补 CHECK、补外键或补索引。

因此：

- 不能通过重跑初始化脚本升级旧库；
- 旧库必须使用 V001/V002 或单独 ALTER 迁移；
- 初始化脚本和迁移脚本不能混为同一份文件；
- V002 迁移脚本不是幂等脚本，不能重复执行；
- V002 执行前必须备份，并先运行 V002_precheck.sql；
- V002 执行后必须运行 V002_verify.sql。

当前 `01—13` 仍是 25 表基础结构，V002 是独立的增量迁移脚本；全新数据库需要执行 `01—13` 后再执行 V002。

## 10.6 初始化、迁移和实际数据库的关系

```text
初始化脚本 01—13
  = 25 张基础表

V001_p0_p1_hardening.sql
  = 旧版 22 表数据库升级到 25 表结构的历史记录

V002_business_workflow.sql
  = 25 表结构升级到 27 表结构的当前增量迁移

当前实际数据库
  = 已执行 V001 + V002 的 27 表结构
```

`V002_verify.sql` 用于确认 27 张表、2 张新表、17 个新增字段、5 个外键、19 个新增 CHECK、2 个生成列和新唯一索引；原有 25 张表必须继续存在。

---

# 第十一章 数据库设计总结

## 11.1 设计优点

1. **模块边界清晰**：账号、机构、人员、问诊、MDT、报告、审核任务、支付订单、文件、通知、审计分离。
2. **关系约束完整**：关键实体使用外键和唯一索引，减少孤儿数据和重复关系。
3. **状态设计分层**：会诊整体状态、工作流阶段、AI 协作状态、收费确认、患者参与、医生参与、总结状态、最终意见状态和归档状态分开。
4. **MDT 工作流可追溯**：阶段总结和最终意见按版本保存，支持 AI 原始版和医生审核版；ASR 原文和人工修正文本分别保留。
5. **统一报告模型**：AI 报告和 MDT 报告共用一张表，通过来源类型和唯一来源字段防止重复。
6. **审核任务可追溯**：AI 报告审核任务通过 `report_review_task` 保存完整历史，活动任务由生成列唯一约束限制。
7. **支付与审核分离**：支付订单有独立状态、金额快照和活动订单约束，支付成功不改变报告审核状态。
8. **文件与二进制分离**：数据库只保存文件元数据和外部存储 key。
9. **通知和审计独立**：既支持站内通知，也能记录管理员关键操作。
10. **JSON 适度使用**：适合健康档案、报告正文、阶段总结和系统配置，不把所有内容拆成大量子表。

## 11.2 设计取舍

- 报告只保留当前版本号和正文，不建报告正文版本表；审核任务历史由 `report_review_task` 保存，历史版本能力留给后续需求。
- 医生擅长领域使用 JSON，不建专业方向关联表；当前不按擅长领域建立复杂筛选。
- 专家申请、资质审核和附件材料属于后续 P2 能力，当前未建独立专家申请表。
- MDT 调度、AI 运行细节、患者补充资料结构化字段未独立建表，分别由消息内容和后端业务承载。
- 报告访问条件由审核状态、MDT 收费和支付订单联合判断，不在报告表冗余支付状态。
- 通知和审计的多态关联不建外键，由后端校验对象存在性和访问权限。
- 科室采用两级结构，不建立无限层级树。

## 11.3 当前边界

数据库不负责：

- 真实音视频流，MDT 视频由 WebRTC/媒体服务负责；
- AI 模型训练和模型内部计算；
- 对象存储本身和文件传输；
- 短信、邮件、第三方推送；
- 前端页面状态和本地 Mock；
- 实时协作信令。

## 11.4 后续可扩展方向

- 报告正文版本历史；
- 专家申请、资质审核和资质附件；
- AI 智能体运行记录和证据结构；
- MDT 调度记录；
- 患者补充资料结构化字段；
- 支付交易流水和真实支付渠道对账；
- 报告审核任务超时和自动流转记录；
- 通知偏好和外部推送；
- 更细的审计不可变保护。

---

