-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：MDT 多学科会诊
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/07_mdt_consultation.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 已执行 03_doctor_patient.sql；
--   4. 已执行 04_patient_profile_case.sql；
--   5. 已执行 05_doctor_patient_relation.sql；
--   6. 已执行 06_ai_consultation.sql。
--
-- 说明：
--   1. 本脚本创建 mdt_consultation、mdt_consultation_doctor、
--      mdt_stage_summary、mdt_final_opinion 四张表。
--   2. 不创建会诊聊天、附件、报告表；这些属于后续模块。
--   3. 发起医生不重复存放在主表中，而由医生关联表中 role_type=1 的记录唯一确定，
--      避免主表 initiator_doctor_id 与关联表记录不一致。
--   4. 创建 mdt_consultation 与发起医生的 mdt_consultation_doctor(role_type=1)
--      必须在同一个数据库事务中完成；每场会诊最终必须有且只有一名发起医生。
--   5. 同一医生与会诊只允许一条关联记录。
--   6. mdt_consultation.stage 表示 1–5 工作流阶段，status 仍表示会诊整体状态。
--   7. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ------------------------------------------------------------
-- 1. mdt_consultation：MDT 会诊主表
-- 一次会诊一条主记录；患者参与状态放在主表。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `mdt_consultation` (
  `id`                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '会诊主键',
  `consultation_no`        VARCHAR(32)     NOT NULL COMMENT '会诊编号，全局唯一，如 MDT-20261214-001',
  `patient_id`             BIGINT UNSIGNED NOT NULL COMMENT '关联 patient.id',
  `topic`                  VARCHAR(200)    NOT NULL COMMENT '会诊主题',
  `reason`                 TEXT            NULL COMMENT '会诊原因',
  `scheduled_at`           DATETIME        NOT NULL COMMENT '预约会诊时间',
  `status`                 TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '会诊任务状态：0=待开始，1=进行中，2=已完成，3=已取消',
  `stage`                  TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '当前工作流阶段：1=病例整理与任务分配，2=专科独立分析，3=多方讨论与互动，4=阶段性总结，5=综合意见与医生确认',
  `patient_participation`  TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '患者参与状态：0=待邀请，1=已邀请，2=已接受，3=已拒绝，4=已加入，5=已参加，6=缺席',
  `started_at`             DATETIME        NULL COMMENT '实际开始时间',
  `ended_at`               DATETIME        NULL COMMENT '实际结束时间',
  `archived_at`            DATETIME        NULL COMMENT '归档时间',
  `archived_by`            BIGINT UNSIGNED NULL COMMENT '归档医生 ID，关联 doctor.id',
  `archived_version`       INT UNSIGNED    NULL COMMENT '归档采用的 mdt_final_opinion.version，逻辑关联，不建单列外键',
  `created_at`             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`             DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_mdt_consultation_no` (`consultation_no`),
  KEY `idx_mdt_consultation_patient_status` (`patient_id`, `status`),
  KEY `idx_mdt_consultation_status` (`status`),
  KEY `idx_mdt_consultation_scheduled_at` (`scheduled_at`),
  KEY `idx_mdt_consultation_archived_by` (`archived_by`),

  CONSTRAINT `chk_mdt_consultation_status`
    CHECK (`status` IN (0, 1, 2, 3)),
  CONSTRAINT `chk_mdt_patient_participation`
    CHECK (`patient_participation` IN (0, 1, 2, 3, 4, 5, 6)),
  CONSTRAINT `chk_mdt_consultation_stage`
    CHECK (`stage` BETWEEN 1 AND 5),
  CONSTRAINT `chk_mdt_consultation_time`
    CHECK (
      `ended_at` IS NULL
      OR (`started_at` IS NOT NULL AND `ended_at` >= `started_at`)
    ),
  CONSTRAINT `chk_mdt_consultation_archive_fields`
    CHECK (
      (`archived_at` IS NULL AND `archived_by` IS NULL AND `archived_version` IS NULL)
      OR
      (`archived_at` IS NOT NULL AND `archived_by` IS NOT NULL AND `archived_version` IS NOT NULL)
    ),
  CONSTRAINT `chk_mdt_consultation_archive_state`
    CHECK (
      `archived_at` IS NULL
      OR (`status` = 2 AND `stage` = 5 AND `archived_version` >= 1)
    ),

  CONSTRAINT `fk_mdt_consultation_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_mdt_consultation_archived_by`
    FOREIGN KEY (`archived_by`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='MDT 会诊主表；患者参与状态存放在本表';

-- ------------------------------------------------------------
-- 2. mdt_consultation_doctor：会诊医生关联表
-- 发起医生也必须写入本表，role_type=1。
-- 用生成列 + 唯一索引保证同一会诊最多一名发起医生。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `mdt_consultation_doctor` (
  `id`                       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '会诊医生关联主键',
  `consultation_id`          BIGINT UNSIGNED NOT NULL COMMENT '关联 mdt_consultation.id',
  `doctor_id`                BIGINT UNSIGNED NOT NULL COMMENT '关联 doctor.id',
  `role_type`                TINYINT UNSIGNED NOT NULL DEFAULT 2 COMMENT '医生角色：1=发起医生，2=参与医生',
  `participation_status`     TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '医生参与状态：0=待接受，1=已接受，2=已拒绝，3=已加入，4=已参加，5=缺席；发起医生创建时必须显式写 1',
  `invited_at`               DATETIME        NULL COMMENT '邀请时间',
  `responded_at`             DATETIME        NULL COMMENT '接受/拒绝回复时间',
  `joined_at`                DATETIME        NULL COMMENT '实际加入时间',
  `initiator_consultation_id` BIGINT UNSIGNED
    GENERATED ALWAYS AS (
      CASE
        WHEN `role_type` = 1 THEN `consultation_id`
        ELSE NULL
      END
    ) STORED COMMENT '发起医生唯一性辅助列：role_type=1 时等于 consultation_id，否则为 NULL',
  `created_at`               DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`               DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_mdt_doctor_consultation_doctor`
    (`consultation_id`, `doctor_id`),
  UNIQUE KEY `uk_mdt_doctor_initiator`
    (`initiator_consultation_id`),
  KEY `idx_mdt_doctor_participation`
    (`doctor_id`, `participation_status`),

  CONSTRAINT `chk_mdt_doctor_role_type`
    CHECK (`role_type` IN (1, 2)),
  CONSTRAINT `chk_mdt_doctor_participation`
    CHECK (`participation_status` IN (0, 1, 2, 3, 4, 5)),
  CONSTRAINT `chk_mdt_doctor_role_participation`
    CHECK (
      (`role_type` = 1 AND `participation_status` IN (1, 3, 4, 5))
      OR
      (`role_type` = 2 AND `participation_status` IN (0, 1, 2, 3, 4, 5))
    ),

  CONSTRAINT `fk_mdt_doctor_consultation`
    FOREIGN KEY (`consultation_id`) REFERENCES `mdt_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_mdt_doctor_doctor`
    FOREIGN KEY (`doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='MDT 会诊医生关联表；发起医生和参与医生均在此记录';

-- ------------------------------------------------------------
-- 3. mdt_stage_summary：MDT 阶段性总结
-- 一个会诊可以有多个版本；每个版本有独立确认状态。
-- 与 mdt_consultation.stage 配合表达工作流。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `mdt_stage_summary` (
  `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '阶段总结主键',
  `consultation_id` BIGINT UNSIGNED NOT NULL COMMENT '关联 mdt_consultation.id',
  `version`        INT UNSIGNED    NOT NULL COMMENT '阶段总结版本，从 1 开始',
  `status`         TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=待医生确认，1=已确认',
  `content`        JSON            NOT NULL COMMENT '总结正文 JSON：overview、consensus、disagreements、openQuestions、nextSteps',
  `confirmed_by`   BIGINT UNSIGNED NULL COMMENT '确认医生 ID，关联 doctor.id',
  `confirmed_at`   DATETIME        NULL COMMENT '确认时间',
  `created_at`     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_mdt_stage_summary_consultation_version`
    (`consultation_id`, `version`),
  KEY `idx_mdt_stage_summary_confirmed_by` (`confirmed_by`),

  CONSTRAINT `chk_mdt_stage_summary_version`
    CHECK (`version` >= 1),
  CONSTRAINT `chk_mdt_stage_summary_status`
    CHECK (`status` IN (0, 1)),
  CONSTRAINT `chk_mdt_stage_summary_confirmed`
    CHECK (
      (`status` = 0 AND `confirmed_by` IS NULL AND `confirmed_at` IS NULL)
      OR
      (`status` = 1 AND `confirmed_by` IS NOT NULL AND `confirmed_at` IS NOT NULL)
    ),

  CONSTRAINT `fk_mdt_stage_summary_consultation`
    FOREIGN KEY (`consultation_id`) REFERENCES `mdt_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_mdt_stage_summary_confirmed_by`
    FOREIGN KEY (`confirmed_by`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='MDT 阶段性总结表；按版本保存待确认/已确认总结';

-- ------------------------------------------------------------
-- 4. mdt_final_opinion：MDT 最终综合意见
-- 状态必须严格为：
--   0=待医生审核；
--   1=医生审核版本已保存，待最终确认；
--   2=医生已确认。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `mdt_final_opinion` (
  `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '最终意见主键',
  `consultation_id` BIGINT UNSIGNED NOT NULL COMMENT '关联 mdt_consultation.id',
  `version`         INT UNSIGNED    NOT NULL COMMENT '最终意见版本，从 1 开始',
  `status`          TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=待医生审核，1=医生审核版本已保存，待最终确认，2=医生已确认',
  `content`         JSON            NOT NULL COMMENT 'AI 原始意见 JSON：caseSummary、specialistOpinions、doctorDiscussion、analysis、risks、followUp',
  `review_content`  JSON            NULL COMMENT '医生审核后的意见 JSON，结构与 content 相同',
  `reviewed_by`     BIGINT UNSIGNED NULL COMMENT '保存审核版本的医生 ID，关联 doctor.id',
  `reviewed_at`     DATETIME        NULL COMMENT '审核版本保存时间',
  `confirmed_by`    BIGINT UNSIGNED NULL COMMENT '确认医生 ID，关联 doctor.id',
  `confirmed_at`    DATETIME        NULL COMMENT '确认时间',
  `created_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_mdt_final_opinion_consultation_version`
    (`consultation_id`, `version`),
  KEY `idx_mdt_final_opinion_reviewed_by` (`reviewed_by`),
  KEY `idx_mdt_final_opinion_confirmed_by` (`confirmed_by`),

  CONSTRAINT `chk_mdt_final_opinion_version`
    CHECK (`version` >= 1),
  CONSTRAINT `chk_mdt_final_opinion_status`
    CHECK (`status` IN (0, 1, 2)),
  CONSTRAINT `chk_mdt_final_opinion_fields`
    CHECK (
      (`status` = 0
       AND `review_content` IS NULL
       AND `reviewed_by` IS NULL
       AND `reviewed_at` IS NULL
       AND `confirmed_by` IS NULL
       AND `confirmed_at` IS NULL)
      OR
      (`status` = 1
       AND `review_content` IS NOT NULL
       AND `reviewed_by` IS NOT NULL
       AND `reviewed_at` IS NOT NULL
       AND `confirmed_by` IS NULL
       AND `confirmed_at` IS NULL)
      OR
      (`status` = 2
       AND `review_content` IS NOT NULL
       AND `reviewed_by` IS NOT NULL
       AND `reviewed_at` IS NOT NULL
       AND `confirmed_by` IS NOT NULL
       AND `confirmed_at` IS NOT NULL)
    ),

  CONSTRAINT `fk_mdt_final_opinion_consultation`
    FOREIGN KEY (`consultation_id`) REFERENCES `mdt_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_mdt_final_opinion_reviewed_by`
    FOREIGN KEY (`reviewed_by`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_mdt_final_opinion_confirmed_by`
    FOREIGN KEY (`confirmed_by`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='MDT 最终综合意见表；保存 AI 原始版、医生审核版和确认结果';
