# MedBuddy 核心业务流程分析

> 更新时间：2026-12-19  
> 依据：当前前端 `frontend/` 的页面、Store 和 Mock 实现。  
> 说明：当前全部为前端 Mock；文中“后端”指后续 Spring Boot 应承担的职责，不代表已实现。  
> 当前数据库已通过 V002 增量迁移达到 27 张表；本文仍按前端 Mock 与业务规则描述流程，数据库实现以实际迁移为准。

---

## 1. 患者 AI 问诊与报告流程

### 1.1 完整流程

```text
患者登录
  → /consultation
  → 描述症状、发送消息/附件
  → 主智能体调度
  → 专科智能体回复
  → 主智能体生成阶段性小结
  → 患者结束问诊
  → 生成待审核 AI 报告
  → 跳转 /reports?reportId=...&selectReviewer=1
  → 患者选择审核医生
      ├─ 已有 accepted 关联医生：直接选择
      └─ 无关联医生：系统按科室推荐 → 患者申请 → 医生接受关联
  → 生成报告审核任务
  → 医生接受任务
  → 医生审核
      ├─ 退回修改：报告 returned，不生成支付订单
      │       → 医生修改后重新提交
      │       → 生成新的审核任务，旧任务保留
      └─ 审核通过：报告 approved
              → 生成支付订单
              → 患者模拟支付
              → 支付成功
              → 完整报告解锁
```

### 1.2 前端步骤

| 步骤 | 页面/Store | 行为 | 产生的数据 |
|---|---|---|---|
| 1 | `/consultation` | 患者输入/附件 | 页面内存消息 |
| 2 | `PatientConsultationView` | 脚本调度主智能体/专科智能体 | 页面内存消息 |
| 3 | 结束问诊 | 确认结束 | `ended=true` |
| 4 | `reportsStore.addConsultationReport()` | 创建 AI 报告 | `reportType=ai_consultation`，`status=pending_review`，`reviewerId=null`，`feeType=platform` |
| 5 | `/reports` | 打开报告列表/审核医生选择弹窗 | 报告 |
| 6 | `ReportReviewerDialog` | 选择审核医生 | `doctorRelations` 查询、`reportsStore.requestReviewer()` |
| 7 | 无关联医生时 | 发起医患关联申请 | `doctorRelations.applyToDoctor()`，报告 `preferredReviewerId` |
| 8 | 医生接受关联 | `reportsStore.onRelationAccepted()` | 生成 `pending_accept` 审核任务 |
| 9 | 医生 `/report-review` | 接受任务 | 任务 `accepted`，报告 `reviewing` |
| 10 | 医生审核 | 通过/退回 | 通过后生成订单；退回不生成订单 |
| 11 | 患者 `/reports` | 查看报告/支付 | 订单状态变化，支付后解锁 |

### 1.3 审核医生选择规则

- 患者有多个 accepted 关联医生：
  - 只从 accepted 关联医生中选择；
  - 选择后创建审核任务；
  - 任务初始状态为 `pending_accept`。
- 患者没有 accepted 关联医生：
  - 按报告 `department` 推荐医生；
  - 推荐不自动建立关系；
  - 患者选择后，若没有医患关系，只发起 `pending` 关联申请；
  - 此时报告 `reviewerId` 仍为空，不生成正式审核任务；
  - 医生接受关联后，`onRelationAccepted()` 才生成正式审核任务。
- 如果医生已向患者发出邀请：
  - 患者选择该医生时可接受邀请并建立关系；
  - 建立后立即生成审核任务。
- 更换审核医生：
  - 旧任务转 `cancelled`，保留历史；
  - 新任务转 `pending_accept`；
  - 不覆盖原任务。

### 1.4 退回与重新提交

```text
报告 reviewing
  → 医生退回
  → 报告 returned / 任务 completed + outcome=returned
  → 不创建支付订单
  → 医生修改报告
  → 重新提交
  → 报告 pending_review
  → 生成新的审核任务 pending_accept
  → 旧审核任务保留在 report.reviewTasks
```

患者不需要为退回报告支付。

### 1.5 当前限制

- 前端仍没有 `AIConsultation` 主记录；问诊消息只存在页面内存。
- 报告 `sourceId` 仍为 `CONSULT-<时间戳>`，不是真实问诊 ID。
- AI 内容仍是关键词脚本模拟。
- 报告审核医生选择只在前端 Store 内完成，后续应由后端强制校验关联关系和任务归属。

---

## 2. MDT 会诊流程

### 2.1 完整流程

```text
主治医生进入 /mdt
  → 选择患者
  → 填写主题/目的/病情摘要/时间/邀请留言
  → 设置收费方式
      ├─ 免费：feeType=free，feeAmount=0
      └─ 收费：feeType=paid，feeAmount>0
  → 创建 MDT 任务
  → 患者会诊中心看到收费方案
  → 患者明确勾选确认后接受邀请
      → feeConfirmedAmount
      → feeConfirmedAt
  → 医生结束会诊
  → AI 协作工作区
  → AI 多轮协作
  → 最终综合意见待医生审核
  → 主治医生编辑/确认最终意见
      → MDT 报告自动完成审核
      → 免费：直接开放
      → 收费：生成支付订单
  → 患者报告中心支付（收费时）
  → 患者查看完整报告
  → 医生归档
```

### 2.2 创建任务

实现：`MdtView.submitCreate()`、`mdtStore.createTask()`。

创建字段：

| 字段 | 说明 |
|---|---|
| patientId | 患者 |
| topic | 会诊主题 |
| reason | 会诊原因/目的 |
| scheduledAt | 预约时间 |
| inviteMessage | 邀请留言 |
| doctorIds | 邀请医生 |
| chiefDoctorId | 主治/发起医生 |
| feeType | `free` / `paid` |
| feeAmount | 收费金额，免费为 0 |
| summary | 病例摘要/主诉 |
| inviteMessage | 邀请留言 |

创建后：

- 共享任务 `taskStatus=scheduled`；
- `participation=invited`；
- 收费确认字段为空；
- 医生端工作区写入本地任务并持久化；
- 医生端新建任务和收费信息刷新后保留。

### 2.3 患者的收费确认

页面：`PatientMdtCenterView`、`PatientMdtRoomView`。

规则：

- 邀请卡片必须显示免费/收费方案和金额；
- 患者点击接受时打开收费确认弹窗；
- 必须勾选明确确认；
- 免费会诊也要确认“已知晓免费”；
- 收费会诊要确认具体金额；
- 确认后写入：
  - `feeConfirmedAmount`；
  - `feeConfirmedAt`；
- 未确认收费不能进入会诊室；
- 未确认收费不能结束会诊。

医生调整收费：

- 主治医生可以调整未完成/未取消任务的收费方案；
- 调整后：
  - 原 `feeConfirmedAmount`、`feeConfirmedAt` 清空；
  - `feeRevision + 1`；
  - 患者会诊中心重新显示“待确认收费方案”；
  - 患者必须重新确认；
  - 未重新确认前不能进入会诊室/结束会诊；
  - 已生成的支付订单金额不变。

### 2.4 AI 协作与最终意见

医生结束会诊后：

- `collaborationStatus` 从 `idle → pending → analyzing → awaiting_review`；
- 页面视频区移除，AI 协作工作区占据主区域；
- 六步：
  1. 病例整理；
  2. 专科独立分析；
  3. 多方讨论；
  4. 综合总结；
  5. 医生审核；
  6. 报告归档；
- 展示智能体、专科意见、讨论、冲突、修正、共识和最终综合报告；
- AI 原始意见与医生审核版本均保留；
- 医生可：
  - 编辑/保存审核版本；
  - 要求重新讨论；
  - 确认最终意见；
  - 归档；
- 重新讨论生成新版本，旧版本保留；
- AI 完成时生成 `mdt_final_opinion`。

### 2.5 MDT 报告自动审核

当前规则：

- 主治医生确认最终综合意见时：
  - 同时完成 MDT 正式报告审核；
  - 报告 `review_status = approved`；
  - 记录 reviewer、reviewedAt；
  - 不创建额外 `report_review_task`；
- 不要求主治医生再次进入报告审核中心确认；
- 免费 MDT：
  - 报告审核确认后直接开放；
  - 不生成支付订单；
- 收费 MDT：
  - 报告确认后创建支付订单；
  - 订单金额取患者确认金额；
  - 患者支付成功后开放。

### 2.6 归档

- 前置：
  - 会诊已完成；
  - 最终意见已确认；
  - 报告已生成；
- 操作：
  - `archivedAt / archivedBy / archivedVersion`；
  - 任务只读；
  - 归档不删除报告和订单。

### 2.7 会诊记录

- 数据来自统一 MDT Store；
- 待开始（`scheduled`）会诊不显示；
- 两个入口：
  - 会诊纪要；
  - 完整原始对话；
- 原始对话包括：
  - 医生文字；
  - 智能体公开交流；
  - ASR 原始转写；
  - 人工修正；
  - 发言人、实际发言时间；
- 修正文本与原始文本同时保留；
- 不展示 AI 内部思维链。

---

## 3. AI 多智能体协作流程

### 3.1 类型

1. 患者 AI 问诊：
   - 主智能体 + 心血管/呼吸/神经/用药安全/全科智能体；
   - 关键词脚本。
2. 医生 MDT：
   - 主智能体 + 专科智能体；
   - 使用 `mock/doctor/mdtAi.js`、`mdtWorkflow.js`、`mdtFinalOpinions.js`、`mdtCollaboration.js`；
   - 六步可视化。
3. 会诊记录：
   - 医生端演示记录已迁移到统一 MDT Store；
   - 旧 `records.js` 仍保留，页面不再依赖。

### 3.2 患者问诊时序

```text
患者消息
  → 主智能体理解/调度
  → 专科智能体依次回复
  → 主智能体阶段性小结
```

固定 `setTimeout` 模拟，不是真实上下文推理。

### 3.3 MDT 协作时序

```text
结束会诊
  → 病例整理
  → 专科独立分析
  → 多方讨论
  → 综合总结
  → 医生审核
  → 报告归档
```

- 重新讨论会进入 `revising` 状态；
- 医生点击开始后重新进入 `analyzing`；
- 所有“生成”内容为 Mock；
- 最终意见和报告审核状态在确认时同步。

### 3.4 消息可见性

| 内容 | 患者可见 | 保存位置 | 说明 |
|---|---|---|---|
| 患者 AI 问诊消息 | 本人 | 页面内存 | 无 AI consultation 主记录 |
| AI 问诊主/专科回复 | 本人 | 页面内存 | 报告只保存摘要/建议 |
| MDT 医生聊天 | 患者公开消息 | MDT Store | 医生发送会进入公开消息 |
| AI 内部内容 | 否 | 医生工作区/模拟数据 | 不进入患者公开流 |
| AI 公开交流 | 视可见性 | 原始消息/MDT Store | 原始对话页展示 |
| 患者 MDT 消息 | 是 | MDT Store | 患者公开消息 |
| 患者补充资料 | 医生可见 | MDT Store | 非聊天消息 |
| ASR 原始转写 | 医生记录页可见 | MDT Store | `contentOrigin=asr` |
| 人工修正 | 医生记录页可见 | MDT Store | 保留 `rawContent` |

后端应按 `visibility`、消息类型、发送者类型和审核状态过滤，不依赖前端隐藏。

---

## 4. 医患沟通流程

### 4.1 医患关系

```text
患者申请医生
  → 医生接受/拒绝
  → accepted 后进入我的医生/我的患者

或

医生邀请患者
  → 患者接受/拒绝
  → accepted 后建立关系
```

状态：`pending / accepted / rejected / cancelled`。

关系作用：

- 患者“我的医生”；
- 医生“我的患者”；
- AI 报告审核医生选择；
- 医生接受关系后自动生成待接受的 AI 报告审核任务。

### 4.2 MDT 内公开交流

```text
患者发消息
  → mdtStore.publicMessages
  → 医生患者沟通抽屉

医生公开回复
  → mdtStore.addDoctorPublicMessage()
  → 患者会诊室
```

### 4.3 患者补充资料

```text
患者会诊室
  → 症状描述/病情变化/模拟附件名
  → mdtStore.addPatientSupplement()
  → 医生患者沟通抽屉“补充资料”
```

### 4.4 当前沟通缺口

- 没有独立医患聊天会话；
- 没有消息已读、撤回、举报、敏感词；
- 没有医生内部/公开消息切换；
- 没有真实附件存储；
- 没有真实通知中心。

---

## 5. 报告、审核任务与支付状态

### 5.1 报告状态

```text
pending_review
  → reviewing
     ├─ approved
     └─ returned → pending_review
```

- `published` 作为历史发布状态保留；
- 新 AI/MDT 报告审核通过后通常停在 `approved`；
- 患者完整报告访问由审核状态 + 支付/免费条件决定；
- `publishedAt` 记录报告实际开放时间；
- 支付成功不修改报告审核状态；
- 退款/关闭不删除报告。

### 5.2 审核任务状态

```text
pending_accept
  → accepted
     ├─ completed（outcome=approved/returned）
     └─ cancelled（患者更换医生）
  → rejected（医生拒绝任务）
```

- 一个报告最多一个活动任务；
- 历史任务保留；
- 审核医生更换不覆盖旧任务；
- AI 报告任务由患者选择医生触发；
- MDT 报告当前不创建独立审核任务。

### 5.3 支付订单状态

```text
pending
  ├─ paid
  │    └─ refunded
  └─ closed
```

- AI 报告审核通过后生成待支付订单；
- 收费 MDT 报告确认后生成待支付订单；
- 免费 MDT 不生成订单；
- 同一报告最多一个待支付/已支付有效订单；
- 历史已关闭、已退款订单可保留；
- 支持关闭未支付订单、模拟退款；
- 订单金额为下单时快照；
- 平台调价只影响后续新订单。

### 5.4 患者访问条件

- AI 报告：
  - 报告审核通过；
  - 有效支付订单已支付；
  - 患者本人。
- 免费 MDT 报告：
  - 报告审核通过；
  - 收费方案为免费；
  - 患者本人。
- 收费 MDT 报告：
  - 报告审核通过；
  - 有效支付订单已支付；
  - 患者本人。
- 退款/关闭订单：
  - 不开放完整内容；
  - 报告和历史订单保留。

> 前端使用 `billingStore.canViewReport()` 模拟判断，后端必须重新校验。

---

## 6. 管理员流程

### 6.1 AI 报告定价

```text
管理员进入 /settings
  → 查看当前 AI 问诊报告统一价格
  → 调整价格
  → 二次确认
  → 更新 billingStore.aiReportPrice
  → 后续新订单使用新价格
  → 历史订单金额不变
  → 写入审计
```

默认价格：`¥19.90`。

### 6.2 支付订单管理

```text
管理员进入 /orders
  → 查看订单统计/列表
  → 按报告类型/状态/日期/关键词筛选
  → 查看订单详情
  → 待支付订单可模拟关闭
  → 已支付订单可模拟退款
```

原则：

- 关闭/退款不删除医疗报告；
- 历史订单保留；
- 退款/关闭会关闭完整报告访问；
- 订单金额快照不随平台调价改变。

### 6.3 审计

动态审计事件包括：

- AI 报告价格调整；
- 订单创建；
- 订单支付成功；
- 订单关闭；
- 订单退款；
- AI 报告分配审核任务；
- 医生接受/拒绝审核任务；
- 报告审核通过/退回/重新提交；
- 报告开放；
- MDT 收费方案确认/调整；
- MDT 报告确认。

当前审计 Store 已持久化，但没有真实后端不可篡改记录。

### 6.4 其他管理员页面

用户管理、专家管理、角色权限仍为本地 Mock；
未实现机构/科室管理、MDT 任务管理、报告管理独立页面。

---

## 7. 流程层面的关键结论

1. 前端已经形成“AI 问诊 → 选审核医生 → 医患关联 → 审核任务 → 审核 → 支付 → 解锁”的完整 Mock 闭环。
2. MDT 已经形成“收费方案 → 患者确认 → AI 协作 → 最终意见 → 报告自动审核 → 免费/收费开放”的完整 Mock 闭环。
3. 审核、支付和报告访问必须按三个独立状态判断，不能互相替代。
4. AI 问诊仍然缺少真实问诊主记录；后续后端必须补齐 `ai_consultation` 与消息持久化。
5. MDT 医生工作区目前使用 `doctorWorkspace` 兼容快照，后续应由后端任务详情接口统一。
6. 当前前端没有真实支付、AI、视频、文件上传和后端权限；这些是后端接入时必须替换的 Mock 边界。
