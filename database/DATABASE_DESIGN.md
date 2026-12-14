# MedBuddy 数据库设计说明书

**项目名称：** MedBuddy 多智能体问诊助手  
**数据库名称：** `medbuddy`  
**数据库类型：** MySQL  
**目标版本：** MySQL 8.0.16  
**字符集：** `utf8mb4`  
**默认排序规则：** `utf8mb4_unicode_ci`  
**存储引擎：** InnoDB  
**当前表数量：** 25 张

> 文档依据：`database/sql/01—13` 当前初始化脚本、`database/migrations/V001_p0_p1_hardening.sql`，以及项目业务文档和前端实现。  
> 当前环境没有建立可用的只读数据库连接，因此本文的结构依据是 SQL 文件和已确认的 V001 迁移结果，**不代表本次已经连接实际数据库逐表核验**。如实际 `SHOW CREATE TABLE` 与本文不一致，应以实际数据库结构为准，并单独记录差异。

---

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

1. **患者**：维护健康档案和病例，发起 AI 问诊，与医生建立医患关系，参与 MDT 会诊，查看已审核发布的报告。
2. **医生**：管理关联患者，发起或参与 MDT 会诊，进行会诊沟通，审核 AI 问诊报告和 MDT 报告，维护个人资料。
3. **管理员**：管理账号、角色权限、医生专家信息、系统设置，并审计关键管理操作。

核心业务链路包括：

- 账号与 RBAC 权限；
- 医疗机构和科室；
- 医生、患者及多点执业；
- 患者档案与病例；
- 医患关系；
- AI 多智能体问诊；
- MDT 会诊任务、参与和工作流；
- MDT 沟通消息；
- 医疗报告审核发布；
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
- 保存 MDT 会诊任务、参与状态、工作流阶段、阶段性总结和最终意见；
- 保存统一医疗报告及审核发布状态；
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
3. **支持状态流转**：AI 问诊、MDT 会诊、报告审核、通知阅读等业务通过状态字段和 CHECK 表达。
4. **兼顾查询性能**：围绕患者时间线、会诊消息、报告列表、通知未读和审计查询建立组合索引。
5. **控制复杂度**：在关系模型、JSON 和关联表之间做取舍，不为了理论规范过度拆表。
6. **适配 MySQL 8.0.16**：使用该版本稳定支持的 JSON、CHECK、生成列、外键和唯一索引。

## 1.4 数据库设计范围

本数据库覆盖当前 13 个初始化模块：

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
- 系统设置。

不包含：

- 检查检验、影像、处方等独立医疗业务；
- 报告版本表和报告审核历史表；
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

- 会诊从待开始到进行中、已完成、已取消；
- 报告从待审核到审核中、通过或驳回，最后发布；
- 通知从已创建到已读、逻辑删除；
- 医生参与会诊从待接受、已接受、已加入、已参加、缺席。

状态字段使系统能够表达业务阶段，而不是只靠时间或前端推断。

### 会诊整体状态与工作流阶段分开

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

这两个维度不能混用：

- 会诊可能处于“进行中”且工作流在阶段 3；
- 会诊可能“已完成”但尚未归档；
- 会诊可能已归档，归档状态由 `archived_at`、归档人和归档版本表达，而不是把 `status` 改成“已归档”。

### 报告审核状态与发布时间分开

`medical_report.review_status` 表达审核状态：

- 0 待审核；
- 1 审核通过；
- 2 审核驳回；
- 3 审核中。

`published_at` 表达发布：

- `review_status=1 AND published_at IS NULL`：审核通过待发布；
- `review_status=1 AND published_at IS NOT NULL`：已发布；
- `review_status=0/2/3`：不得发布。

这样不需要额外增加“待发布”“已发布”两个审核状态，也保留了审核通过和正式签发之间的业务间隔。

### 为什么使用 CHECK

CHECK 用于保证单行字段的状态组合合法，例如：

- 已读必须有 `read_at`；
- 未读必须无 `read_at`；
- 已删除必须有 `deleted_at`；
- 已归档必须有归档人、时间和版本；
- 待审核报告的审核字段必须为空；
- 审核通过必须有审核人和审核时间。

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
- 文件存储标识唯一。

### CHECK

保证字段级组合合法，尤其是状态与时间字段的对应关系。

### 索引

提升列表、时间线、消息顺序、未读统计和审计检索性能，同时为外键提供索引支持。

### 事务

数据库之外的业务一致性由 Spring Boot Service 层完成，例如：

- 创建 MDT 主表和发起医生记录同事务；
- 结束会诊和生成报告同事务或幂等流程；
- 报告审核状态和审核记录同事务；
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

当前初始化脚本为 `01—13`，共创建 25 张表。`database/migrations/V001_p0_p1_hardening.sql` 是历史迁移脚本，不是独立业务模块。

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
| 09 | `09_medical_report.sql` | 统一 AI/MDT 报告、审核、发布 | `medical_report` | AI 问诊、MDT、医生、患者 |
| 10 | `10_file_resource.sql` | AI/MDT 消息附件元数据 | `file_resource` | AI 消息、MDT 消息 |
| 11 | `11_message_notification.sql` | 站内通知、已读和逻辑删除 | `message_notification` | 账号及多态业务记录 |
| 12 | `12_audit_log.sql` | 管理员关键操作审计 | `audit_log` | 账号及多态业务对象 |
| 13 | `13_system_setting.sql` | 管理员可在线修改的全局运行参数 | `system_setting` | 账号 |

模块划分原则：

- 账号权限是基础设施，最先创建；
- 机构科室先于医生执业和病例；
- 医生患者先于 AI、MDT、报告；
- MDT 主表先于 MDT 消息和总结；
- AI/MDT 先于统一报告；
- 文件依赖 AI/MDT 消息；
- 通知、审计、系统设置依赖账号。

---

# 第四章 数据库表结构设计

本章按实际模块顺序介绍 25 张表。字段信息以当前初始化 DDL 为依据。  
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

保存 MDT 会诊任务、会诊整体状态、患者参与状态、工作流阶段和归档信息。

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
- `chk_mdt_consultation_archive_state`：归档时 `status=2`、`stage=5`、`archived_version>=1`。

### 6. 业务规则

- 发起医生不重复存放在主表，由 `mdt_consultation_doctor.role_type=1` 唯一表达；
- 患者参与状态与整体状态分离；
- 归档不是新状态值，而是 `archived_at/archived_by/archived_version` 三个字段；
- 归档版本对应的最终意见存在、已确认等跨表规则由后端事务校验；
- 归档操作人必须是有效参与医生，由后端权限校验。

## 4.17 `mdt_consultation_doctor`：会诊医生关联表

### 1. 表的用途

保存 MDT 参与医生、发起医生角色、接受/拒绝/加入/参加/缺席状态。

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
  - 参与医生允许 0–5。

### 6. 业务规则

- 发起医生必须写入本表，`role_type=1`，初始 `participation_status=1`；
- 同一会诊同一医生只能一条；
- 生成列保证同一会诊最多一名发起医生；
- 主表与发起医生关联记录必须同事务创建；
- 至少一名发起医生由后端创建事务保证，数据库只保证最多一名。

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

统一保存 MDT 中医生的公开/内部讨论、患者消息、患者补充资料、AI 主智能体/专业智能体意见和系统消息。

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
- `chk_mdt_message_review_combination`：AI 内部 review=0；AI 公开 review=1/2/3；医生/患者/系统 review=0。

### 6. 业务规则

- 医生消息必须来自当前会诊有效参与医生，由后端校验；
- 患者消息的 patient_id 必须等于会诊患者，由后端校验；
- 患者只能读取公开消息；
- AI 公开消息必须审核通过才展示给患者；
- AI 内部消息和医生内部讨论不能返回给患者；
- 患者补充资料使用 `message_category=2`，不另建表；
- 图片/文件消息的二进制由 `file_resource` 关联。

## 4.21 `medical_report`：医疗报告表

### 1. 表的用途

统一保存 AI 问诊报告和 MDT 会诊报告，支持审核、驳回、重新提交和发布。

### 2. 字段结构

| 字段名 | 数据类型 | 是否为空 | 默认值 | 主键/外键/唯一约束 | 字段说明 |
|---|---|---|---|---|---|
| `id` | BIGINT UNSIGNED | 否 | 自增 | PK | 报告主键 |
| `report_no` | VARCHAR(40) | 否 | 无 | UK | 报告编号 |
| `report_type` | TINYINT UNSIGNED | 否 | 无 | - | 1 AI 报告、2 MDT 报告 |
| `patient_id` | BIGINT UNSIGNED | 否 | 无 | FK → `patient.id` | 患者 |
| `reviewer_doctor_id` | BIGINT UNSIGNED | 是 | NULL | FK → `doctor.id` | 审核医生 |
| `ai_consultation_id` | BIGINT UNSIGNED | 是 | NULL | UK，FK → `ai_consultation.id` | AI 来源 |
| `mdt_consultation_id` | BIGINT UNSIGNED | 是 | NULL | UK，FK → `mdt_consultation.id` | MDT 来源 |
| `title` | VARCHAR(200) | 否 | 无 | - | 报告标题 |
| `summary` | TEXT | 是 | NULL | - | 报告摘要 |
| `report_content` | JSON | 否 | 无 | - | 报告正文 |
| `review_status` | TINYINT UNSIGNED | 否 | 0 | - | 0 待审核、1 通过、2 驳回、3 审核中 |
| `reviewer_comment` | TEXT | 是 | NULL | - | 审核意见；待审核必须为空 |
| `review_started_at` | DATETIME | 是 | NULL | - | 审核开始时间 |
| `reviewed_at` | DATETIME | 是 | NULL | - | 审核完成时间 |
| `published_at` | DATETIME | 是 | NULL | - | 发布时间 |
| `version` | INT UNSIGNED | 否 | 1 | - | 当前正文版本号 |
| `created_at` | DATETIME | 否 | CURRENT_TIMESTAMP | - | 创建时间 |
| `updated_at` | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | - | 更新时间 |

### 3. 主键和索引

- 主键：`id`；
- 唯一：`report_no`、`ai_consultation_id`、`mdt_consultation_id`；
- 普通：`(patient_id, review_status, published_at)`、`(reviewer_doctor_id, review_status)`、`(report_type, review_status, updated_at)`。

### 4. 外键关系

- `patient_id → patient.id`，RESTRICT/RESTRICT；
- `reviewer_doctor_id → doctor.id`，RESTRICT/RESTRICT；
- `ai_consultation_id → ai_consultation.id`，RESTRICT/RESTRICT；
- `mdt_consultation_id → mdt_consultation.id`，RESTRICT/RESTRICT。

### 5. CHECK 约束

- `chk_medical_report_type`：报告类型 1/2；
- `chk_medical_report_source`：
  - AI 报告必须有 `ai_consultation_id`，MDT 来源为空；
  - MDT 报告必须有 `mdt_consultation_id`，AI 来源为空；
- `chk_medical_report_review_status`：0/1/2/3；
- `chk_medical_report_review_fields`：
  - 0：review_started_at、reviewed_at、published_at、reviewer_comment 为空；reviewer 可为空或已认领；
  - 3：reviewer、review_started_at 非空；reviewed_at、published_at 为空；
  - 1：reviewer、review_started_at、reviewed_at 非空；published_at 可选；
  - 2：reviewer、review_started_at、reviewed_at 非空；published_at 为空；
- `chk_medical_report_review_time`：审核开始时间不晚于审核完成时间；
- `chk_medical_report_version`：version ≥1；
- `chk_medical_report_publish_time`：只有 review_status=1 才允许发布时间，且发布时间不早于审核时间。

### 6. 业务规则

- 同一 AI 问诊或 MDT 会诊只能一份报告；
- 报告来源患者必须与 `patient_id` 一致，由后端校验；
- AI/MDT 来源必须已完成，由后端校验；
- 审核医生必须具有权限，由后端校验；
- 患者只能查询 `review_status=1 AND published_at IS NOT NULL` 的报告；
- 驳回后修改原报告重新提交，不创建新报告；
- 重新提交时清空审核人、审核意见、开始时间、完成时间、发布时间，状态回 0，版本保留编辑后的值；
- 没有报告版本表和审核历史表，`version` 只是当前正文版本号。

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
- `system.maintenance_mode`；
- `security.login_fail_limit`；
- `security.password_expire_days`；
- `security.force_mfa`。

不保存：

- 管理员个人通知偏好；
- 医生/患者个人通知偏好；
- 主题、侧边栏；
- 数据库密码、JWT 密钥、AI Key、对象存储密钥等敏感信息。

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

## 5.3 AI 问诊与医疗报告关系图

```mermaid
erDiagram
  patient ||--o{ ai_consultation : starts
  ai_consultation ||--o{ ai_consultation_message : contains
  ai_consultation_message ||--o{ file_resource : ai_attachment
  ai_consultation ||--o| medical_report : ai_source
  patient ||--o{ medical_report : owns
  doctor ||--o{ medical_report : reviews
```

说明：

- 一个 AI 问诊可以有多条消息；
- 一个 AI 问诊最多一份报告，由 `ai_consultation_id` 唯一索引保证；
- 报告患者和来源患者一致性由后端校验；
- 文件附件通过 `file_resource.ai_consultation_message_id` 关联消息。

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
- 患者和医生消息通过 `sender_type`、`doctor_id`、`patient_id` 和 CHECK 保证身份组合。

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
- `accepted` 后才允许医生访问患者管理数据。

## 6.3 AI 问诊流程

```text
患者发起问诊
→ ai_consultation(status=0)
→ ai_consultation_message 逐条保存
→ 问诊结束(status=1, ended_at)
→ 创建 medical_report(report_type=1, ai_consultation_id)
→ 医生开始审核(review_status=3)
→ 审核通过(review_status=1, reviewed_at)
→ 发布(published_at)
→ 患者查询 review_status=1 且 published_at 非空
```

数据库保证：

- 一次问诊多条消息；
- 消息顺序唯一；
- 消息类型合法；
- 报告来源唯一；
- 报告审核字段组合合法；
- 来源、审核医生、患者外键存在。

后端负责：

- 问诊是否已完成；
- 报告患者是否与问诊患者一致；
- 审核医生权限；
- 审核状态机；
- 患者可见性；
- 防止 AI 直接发布。

## 6.4 MDT 会诊流程

```text
医生发起会诊
→ mdt_consultation(status=0, stage=1)
→ mdt_consultation_doctor(role_type=1, participation_status=1)
→ 邀请其他医生
→ mdt_consultation_doctor(role_type=2, participation_status=0)
→ 邀请患者
→ mdt_consultation.patient_participation=1
→ 医生接受/拒绝 → participation_status=1/2
→ 患者接受/拒绝 → patient_participation=2/3
→ 进入会诊
→ status=1, started_at
→ 保存 mdt_consultation_message
→ 附件写入 file_resource
→ 工作流 stage 1–5
→ 阶段总结 mdt_stage_summary
→ 最终意见 mdt_final_opinion
→ 保存医生审核版本(status=1)
→ 医生确认最终意见(status=2)
→ 会诊结束(status=2, ended_at)
→ 生成 medical_report 草稿(report_type=2)
→ 报告审核/发布
→ 最终意见已确认后归档(archived_at/archived_by/archived_version)
```

顺序说明：

- 报告草稿在会诊结束时生成并回写；
- 归档要求最终意见已确认，归档不是报告生成的前置条件；
- 报告审核发布和会诊归档是两条相关但独立的流程；
- 数据库不强制这些顺序，后端事务和状态机负责。

### 七个不同层级的状态

| 层级 | 字段 | 取值作用 |
|---|---|---|
| 会诊整体 | `mdt_consultation.status` | 0 待开始、1 进行中、2 已完成、3 已取消 |
| 工作流阶段 | `mdt_consultation.stage` | 1 病例整理、2 专科分析、3 多方讨论、4 阶段总结、5 综合意见 |
| 患者参与 | `mdt_consultation.patient_participation` | 0 待邀请、1 已邀请、2 已接受、3 已拒绝、4 已加入、5 已参加、6 缺席 |
| 医生参与 | `mdt_consultation_doctor.participation_status` | 0 待接受、1 已接受、2 已拒绝、3 已加入、4 已参加、5 缺席 |
| 阶段总结 | `mdt_stage_summary.status` | 0 待医生确认、1 已确认 |
| 最终意见 | `mdt_final_opinion.status` | 0 待医生审核、1 审核版本已保存、2 已确认 |
| 归档 | `archived_at`、`archived_by`、`archived_version` | 是否归档及归档版本 |

这些状态不能合并：

- 会诊进行中可以在阶段 3；
- 会诊已完成但未归档；
- 患者拒绝不自动取消会诊；
- 医生拒绝不自动取消会诊；
- 最终意见已确认不等于报告已发布；
- 归档不等于报告已发布。

数据库 CHECK 只保证单行状态组合，跨表状态机由后端事务控制。

## 6.5 医疗报告审核流程

```text
生成报告
→ review_status=0
→ 待审核 / 公共队列
→ 医生认领：reviewer_doctor_id 写入，status 仍为 0
→ 开始审核：status=3，review_started_at
→ 审核通过：status=1，reviewed_at
→ 发布：published_at
→ 患者可见

或：

→ 审核驳回：status=2，reviewed_at，published_at 为空
→ 修改原报告，version+1
→ 重新提交：status=0，清空审核字段
```

状态映射：

| 前端状态 | 数据库表达 |
|---|---|
| 待审核/公共队列 | `review_status=0 AND reviewer_doctor_id IS NULL` |
| 已认领待审核 | `review_status=0 AND reviewer_doctor_id IS NOT NULL` |
| 审核中 | `review_status=3` |
| 审核通过待签发 | `review_status=1 AND published_at IS NULL` |
| 已发布 | `review_status=1 AND published_at IS NOT NULL` |
| 已退回 | `review_status=2` |

后端负责状态机；数据库负责禁止非法字段组合。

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

- `review_status=1 AND published_at IS NULL`：审核通过待发布；
- `review_status=1 AND published_at IS NOT NULL`：已发布；
- `review_status=0`：允许公共队列或已认领；
- `review_status=2`：已驳回，未发布。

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

## 8.2 CHECK 约束和状态合法性

数据库 CHECK 负责单行字段组合：

- 状态枚举；
- 已读/未读与时间；
- 已删除/未删除与时间；
- 归档字段完整性；
- 报告审核字段组合；
- MDT 最终意见审核/确认字段组合；
- 文件来源二选一；
- 标题、内容、存储 key 非空。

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
- 账号角色、角色权限关联。

## 8.4 组合索引和查询性能

组合索引服务于：

- 患者问诊历史；
- 患者病例时间线；
- 会诊消息顺序；
- 医生参与会诊；
- 患者报告列表；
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
- 患者只能查看 `medical_report.review_status=1 AND published_at IS NOT NULL` 的报告；
- 患者只能查看 `mdt_consultation_message.visibility_type=1` 的消息；
- AI 公开消息必须 `review_status=2` 才展示；
- 患者不能查看 MDT 内部消息和 AI 内部推理。

数据库通过外键和 CHECK 只能保证数据结构合法，不能替代上述权限判断。

## 8.7 医生访问边界

后端必须校验：

- 医生只能访问自己关联的患者；
- 医生只能访问自己参与或发起的 MDT；
- 医生只能审核分配给自己的报告或公共队列报告；
- 医生内部讨论和 AI 内部消息只对有效参与医生开放；
- 医生上传/下载附件必须属于其可访问的消息。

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
| Spring Service | 跨表状态机、来源完成校验、患者一致性、审核权限、归档版本、通知生成 |
| 权限层 | 患者/医生/管理员访问控制、文件下载、通知跳转、审计写入 |
| 外部基础设施 | 对象存储、AI 模型、WebRTC、邮件/短信 |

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
| 患者报告列表/发布过滤 | `idx_medical_report_patient_status(patient_id, review_status, published_at)` |
| 医生审核列表 | `idx_medical_report_reviewer_status(reviewer_doctor_id, review_status)` |
| 按类型和工作台筛选 | `idx_medical_report_type_status(report_type, review_status, updated_at)` |

患者查询典型条件：

```text
patient_id = ?
review_status = 1
published_at IS NOT NULL
```

因此组合索引把 `patient_id`、`review_status`、`published_at` 放在同一索引中。

## 9.7 文件、通知、审计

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

## 9.8 JSON 索引说明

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

历史迁移：

```text
database/migrations/V001_p0_p1_hardening.sql
```

## 10.2 全新数据库

按 01—13 顺序执行：

```text
01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 → 09 → 10 → 11 → 12 → 13
```

预期 25 张表。

不执行 `V001_p0_p1_hardening.sql`，因为 01—13 已经包含最终结构。

## 10.3 旧版数据库迁移

如果数据库已经执行过旧版 01—12，需要升级：

1. 只读核对实际表、字段、CHECK、外键和索引；
2. 备份数据库；
3. 执行 `V001_p0_p1_hardening.sql` 一次；
4. 执行后核对 25 张表。

V001 已包含 `system_setting` 创建，因此旧库升级时不要再单独执行 `13_system_setting.sql`。

## 10.4 已完成 V001 的当前数据库

当前 `medbuddy` 数据库已经完成 V001：

- 不重复执行 V001；
- 不重新执行 01—13；
- 保留 V001 作为历史迁移记录；
- 修改业务数据时直接按当前 25 表结构操作。

## 10.5 `CREATE TABLE IF NOT EXISTS` 的风险

所有初始化脚本使用 `CREATE TABLE IF NOT EXISTS`，它只保证表存在，**不会**为已存在的旧表补列、补 CHECK、补外键或补索引。

因此：

- 不能通过重跑初始化脚本升级旧库；
- 旧库必须使用 V001 或单独 ALTER 迁移；
- 初始化脚本和迁移脚本不能混为同一份文件。

## 10.6 初始化、迁移和实际数据库的关系

```text
初始化脚本 01—13
  = 面向全新数据库的最终结构

V001_p0_p1_hardening.sql
  = 面向旧版 01—12 数据库的一次性升级记录

当前实际数据库
  = 已执行 V001 的 25 表结构
```

当前环境不能建立只读数据库连接，因此本文未对实际数据库执行 `SHOW CREATE TABLE` 核验。  
上述关系依据项目 SQL 文件和已确认的迁移结果；如果实际数据库与初始化脚本不一致，应单独记录并以实际结构为准。

---

# 第十一章 数据库设计总结

## 11.1 设计优点

1. **模块边界清晰**：账号、机构、人员、问诊、MDT、报告、文件、通知、审计分离。
2. **关系约束完整**：关键实体使用外键和唯一索引，减少孤儿数据和重复关系。
3. **状态设计分层**：会诊整体状态、工作流阶段、患者参与、医生参与、总结状态、最终意见状态和归档状态分开。
4. **MDT 工作流可追溯**：阶段总结和最终意见按版本保存，支持 AI 原始版和医生审核版。
5. **统一报告模型**：AI 报告和 MDT 报告共用一张表，通过来源类型和唯一来源字段防止重复。
6. **文件与二进制分离**：数据库只保存文件元数据和外部存储 key。
7. **通知和审计独立**：既支持站内通知，也能记录管理员关键操作。
8. **JSON 适度使用**：适合健康档案、报告正文、阶段总结和系统配置，不把所有内容拆成大量子表。

## 11.2 设计取舍

- 报告只保留当前版本号和正文，不建报告版本表、审核历史表；历史版本能力留给后续需求。
- 医生擅长领域使用 JSON，不建专业方向关联表；当前不按擅长领域建立复杂筛选。
- 专家申请、资质审核和附件材料属于后续 P2 能力，当前未建独立专家申请表。
- MDT 调度、AI 运行细节、患者补充资料结构化字段未独立建表，分别由消息内容和后端业务承载。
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

- 报告版本和审核历史；
- 专家申请、资质审核和资质附件；
- AI 智能体运行记录和证据结构；
- MDT 调度记录；
- 患者补充资料结构化字段；
- 通知偏好和外部推送；
- 更细的审计不可变保护。

---

# 附录 A 待确认事项与文档边界

## A.1 实际数据库核验状态

本文未连接实际 `medbuddy` 数据库，因此：

- 未独立确认 25 张表在数据库中的实际 `SHOW CREATE TABLE`；
- 未独立确认所有 CHECK、外键和索引已生效；
- 结构依据为当前 01—13 初始化 SQL 和 V001 迁移设计；
- 项目说明中已确认 V001 执行并通过验收，但本文不将其表述为本次实际查询结果。

## A.2 SQL 与前端/文档的已知边界

| 事项 | 当前状态 |
|---|---|
| 报告版本历史 | 数据库只有 `medical_report.version` 当前版本号，没有报告版本表或审核历史表；前端历史属于展示能力，不能视为已持久化 |
| 专家申请/资质审核 | 当前无 `expert_application` 表；`doctor.specialties` 只解决擅长领域展示 |
| AI 分析过程 | 无独立 AI 运行表；AI 消息通过 `ai_consultation_message`/`mdt_consultation_message` 保存文本和智能体名称 |
| MDT 调度 | 当前无独立调度表；工作流阶段、阶段总结和最终意见有表 |
| 患者补充资料 | `mdt_consultation_message` 用 `message_category=2` 和 `content` 保存，无独立结构化字段 |
| 通知前端页面 | 前端当前未实现完整通知中心；`message_notification` 表已设计 |
| 审计不可变 | 数据库没有触发器强制禁止 UPDATE/DELETE，需应用权限和后端接口约束 |
| 系统设置初始化 | `system_setting` 表默认无数据，默认值由后端启动/数据初始化写入 |

## A.3 文档与代码不一致时的处理

如果初始化 SQL、V001、实际数据库、前端 Mock 或业务文档不一致：

1. 以实际数据库 `SHOW CREATE TABLE` 为最终结构依据；
2. 以初始化 SQL 作为全新库目标结构；
3. 以 V001 作为旧库升级记录；
4. 不把前端 Mock 字段自动视为数据库字段；
5. 单独记录差异，不直接修改历史迁移脚本；
6. 需要变更时新增迁移脚本，并同步更新初始化脚本。

---

# 附录 B 数据库对象命名清单与自检

## B.1 主要索引名称

主键名称均为 `PRIMARY`，下表按表列出唯一索引和普通索引名称，字段组成见第四章。

| 表 | 索引名称 |
|---|---|
| `account` | `uk_account_account_no`、`uk_account_username`、`uk_account_phone`、`uk_account_email`、`idx_account_status`、`idx_account_created_at` |
| `role` | `uk_role_code`、`idx_role_status`、`idx_role_sort_order` |
| `permission` | `uk_permission_code`、`idx_permission_module`、`idx_permission_status` |
| `account_role` | `uk_account_role`、`idx_account_role_role_id` |
| `role_permission` | `uk_role_permission`、`idx_role_permission_permission_id` |
| `organization` | `uk_organization_code`、`idx_organization_status`、`idx_organization_name` |
| `department` | `uk_department_org_id`、`uk_department_org_code`、`uk_department_org_name`、`idx_department_parent`、`idx_department_status`、`idx_department_sort` |
| `doctor` | `uk_doctor_account_id`、`uk_doctor_doctor_no`、`idx_doctor_real_name`、`idx_doctor_phone`、`idx_doctor_status` |
| `doctor_affiliation` | `uk_affiliation_doctor_org_dept`、`uk_affiliation_org_employee`、`uk_affiliation_active_primary`、`idx_affiliation_org_dept`、`idx_affiliation_status` |
| `patient` | `uk_patient_account_id`、`uk_patient_patient_no`、`idx_patient_real_name`、`idx_patient_phone` |
| `patient_health_profile` | `uk_health_profile_patient_id` |
| `patient_case` | `uk_patient_case_case_no`、`idx_patient_case_patient_visit`、`idx_patient_case_department_id`、`idx_patient_case_doctor_id`、`idx_patient_case_status` |
| `doctor_patient_relation` | `uk_relation_doctor_patient`、`idx_relation_patient_status`、`idx_relation_doctor_status` |
| `ai_consultation` | `uk_ai_consultation_no`、`idx_ai_consultation_patient_started`、`idx_ai_consultation_status` |
| `ai_consultation_message` | `uk_ai_message_consultation_sequence`、`idx_ai_message_consultation_created` |
| `mdt_consultation` | `uk_mdt_consultation_no`、`idx_mdt_consultation_patient_status`、`idx_mdt_consultation_status`、`idx_mdt_consultation_scheduled_at`、`idx_mdt_consultation_archived_by` |
| `mdt_consultation_doctor` | `uk_mdt_doctor_consultation_doctor`、`uk_mdt_doctor_initiator`、`idx_mdt_doctor_participation` |
| `mdt_stage_summary` | `uk_mdt_stage_summary_consultation_version`、`idx_mdt_stage_summary_confirmed_by` |
| `mdt_final_opinion` | `uk_mdt_final_opinion_consultation_version`、`idx_mdt_final_opinion_reviewed_by`、`idx_mdt_final_opinion_confirmed_by` |
| `mdt_consultation_message` | `uk_mdt_message_consultation_sequence`、`idx_mdt_message_consultation_visibility`、`idx_mdt_message_doctor_id`、`idx_mdt_message_patient_id` |
| `medical_report` | `uk_medical_report_no`、`uk_medical_report_ai_source`、`uk_medical_report_mdt_source`、`idx_medical_report_patient_status`、`idx_medical_report_reviewer_status`、`idx_medical_report_type_status` |
| `file_resource` | `uk_file_resource_storage_key`、`idx_file_resource_ai_message`、`idx_file_resource_mdt_message` |
| `message_notification` | `idx_notification_recipient_list`、`idx_notification_recipient_unread`、`idx_notification_related` |
| `audit_log` | `idx_audit_log_operator_time`、`idx_audit_log_module_time`、`idx_audit_log_target_time`、`idx_audit_log_result_time` |
| `system_setting` | `PRIMARY`（`setting_key`）、`idx_system_setting_updated_by` |

## B.2 外键名称

除 01 的账号角色/角色权限关联表更新策略为 CASCADE 外，业务外键均为 RESTRICT/RESTRICT。

| 表 | 外键名称 | 引用 |
|---|---|---|
| `account_role` | `fk_account_role_account` | `account.id` |
| `account_role` | `fk_account_role_role` | `role.id` |
| `role_permission` | `fk_role_permission_role` | `role.id` |
| `role_permission` | `fk_role_permission_permission` | `permission.id` |
| `department` | `fk_department_organization` | `organization.id` |
| `department` | `fk_department_parent` | `department(organization_id, id)` |
| `doctor` | `fk_doctor_account` | `account.id` |
| `doctor_affiliation` | `fk_affiliation_doctor` | `doctor.id` |
| `doctor_affiliation` | `fk_affiliation_organization` | `organization.id` |
| `doctor_affiliation` | `fk_affiliation_department` | `department(organization_id, id)` |
| `patient` | `fk_patient_account` | `account.id` |
| `patient_health_profile` | `fk_health_profile_patient` | `patient.id` |
| `patient_case` | `fk_patient_case_patient` | `patient.id` |
| `patient_case` | `fk_patient_case_department` | `department.id` |
| `patient_case` | `fk_patient_case_doctor` | `doctor.id` |
| `doctor_patient_relation` | `fk_relation_doctor` | `doctor.id` |
| `doctor_patient_relation` | `fk_relation_patient` | `patient.id` |
| `ai_consultation` | `fk_ai_consultation_patient` | `patient.id` |
| `ai_consultation_message` | `fk_ai_message_consultation` | `ai_consultation.id` |
| `mdt_consultation` | `fk_mdt_consultation_patient` | `patient.id` |
| `mdt_consultation` | `fk_mdt_consultation_archived_by` | `doctor.id` |
| `mdt_consultation_doctor` | `fk_mdt_doctor_consultation` | `mdt_consultation.id` |
| `mdt_consultation_doctor` | `fk_mdt_doctor_doctor` | `doctor.id` |
| `mdt_stage_summary` | `fk_mdt_stage_summary_consultation` | `mdt_consultation.id` |
| `mdt_stage_summary` | `fk_mdt_stage_summary_confirmed_by` | `doctor.id` |
| `mdt_final_opinion` | `fk_mdt_final_opinion_consultation` | `mdt_consultation.id` |
| `mdt_final_opinion` | `fk_mdt_final_opinion_reviewed_by` | `doctor.id` |
| `mdt_final_opinion` | `fk_mdt_final_opinion_confirmed_by` | `doctor.id` |
| `mdt_consultation_message` | `fk_mdt_message_consultation` | `mdt_consultation.id` |
| `mdt_consultation_message` | `fk_mdt_message_doctor` | `doctor.id` |
| `mdt_consultation_message` | `fk_mdt_message_patient` | `patient.id` |
| `medical_report` | `fk_medical_report_patient` | `patient.id` |
| `medical_report` | `fk_medical_report_reviewer` | `doctor.id` |
| `medical_report` | `fk_medical_report_ai_consultation` | `ai_consultation.id` |
| `medical_report` | `fk_medical_report_mdt_consultation` | `mdt_consultation.id` |
| `file_resource` | `fk_file_resource_ai_message` | `ai_consultation_message.id` |
| `file_resource` | `fk_file_resource_mdt_message` | `mdt_consultation_message.id` |
| `message_notification` | `fk_notification_account` | `account.id` |
| `audit_log` | `fk_audit_log_account` | `account.id` |
| `system_setting` | `fk_system_setting_account` | `account.id` |

## B.3 文档自检

| 自检项 | 结果 |
|---|---|
| 覆盖初始化模块 | 01—13，共 13 个模块 |
| 覆盖表数量 | 25 张 |
| 表名与实际初始化 DDL 名称 | 一致 |
| 字段名与 DDL 字段集合 | 静态核对一致 |
| CHECK 名称 | 初始化 DDL 中的 82 个 CHECK 名称均出现在文档中 |
| 外键名称 | 初始化 DDL 中的 40 个外键均收录于附录 B.2 |
| 索引名称 | 25 张表的唯一/普通索引均收录于附录 B.1 |
| Mermaid ER 图 | 4 张，使用实际表名 |
| 业务流程 | 账号权限、医患关系、AI、MDT、报告、文件、通知、审计 |
| 状态字典 | 已覆盖主要状态；无 CHECK 的字段明确标记由后端控制 |
| 初始化/迁移 | 已说明 01—13、V001、已完成 V001 三种路径 |
| 实际数据库连接 | 未连接，未执行 SQL |






