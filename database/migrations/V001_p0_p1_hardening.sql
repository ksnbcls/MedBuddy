-- ============================================================
-- MedBuddy 数据库迁移脚本
-- 版本：V001
-- 主题：P0/P1 hardening
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V001_p0_p1_hardening.sql
--
-- 前置条件：
--   1. 01—12 初始化脚本已经执行；
--   2. 当前数据库已有 22 张业务表；
--   3. 所有表当前为空；
--   4. 已通过只读核验确认本次要修改的表、字段、CHECK、
--      外键和索引与预期一致。
--
-- 重要：
--   1. 本脚本是旧数据库迁移脚本，不是初始化脚本；
--   2. 不重新执行 01—12；
--   3. 不删除、不重建任何已有业务表；
--   4. 不使用 ADD COLUMN IF NOT EXISTS；
--   5. DDL 会隐式提交，不能假设出现错误后可以整体回滚；
--   6. 执行前必须备份数据库；
--   7. 本脚本只能执行一次，重复执行会因对象已存在而失败。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ============================================================
-- 1. doctor：增加擅长领域
-- 只增加 specialties，不修改其他字段、CHECK、外键和索引。
-- ============================================================

ALTER TABLE `doctor`
  ADD COLUMN `specialties` JSON NULL
    COMMENT '擅长领域 JSON 数组，例如 ["冠心病","高血压"]'
    AFTER `bio`;

-- ------------------------------------------------------------
-- 2. mdt_consultation：增加工作流阶段和归档字段
-- 保留原有 status、patient_participation、时间和患者外键。
-- ------------------------------------------------------------

ALTER TABLE `mdt_consultation`
  ADD COLUMN `stage` TINYINT UNSIGNED NOT NULL DEFAULT 1
    COMMENT '当前工作流阶段：1=病例整理与任务分配，2=专科独立分析，3=多方讨论与互动，4=阶段性总结，5=综合意见与医生确认'
    AFTER `status`,
  ADD COLUMN `archived_at` DATETIME NULL
    COMMENT '归档时间'
    AFTER `ended_at`,
  ADD COLUMN `archived_by` BIGINT UNSIGNED NULL
    COMMENT '归档医生 ID，关联 doctor.id'
    AFTER `archived_at`,
  ADD COLUMN `archived_version` INT UNSIGNED NULL
    COMMENT '归档采用的 mdt_final_opinion.version，逻辑关联，不建单列外键'
    AFTER `archived_by`;

-- 为 archived_by 外键建立必要索引
ALTER TABLE `mdt_consultation`
  ADD KEY `idx_mdt_consultation_archived_by` (`archived_by`);

-- 阶段约束、归档字段完整性、归档业务状态
ALTER TABLE `mdt_consultation`
  ADD CONSTRAINT `chk_mdt_consultation_stage`
    CHECK (`stage` BETWEEN 1 AND 5),
  ADD CONSTRAINT `chk_mdt_consultation_archive_fields`
    CHECK (
      (`archived_at` IS NULL AND `archived_by` IS NULL AND `archived_version` IS NULL)
      OR
      (`archived_at` IS NOT NULL AND `archived_by` IS NOT NULL AND `archived_version` IS NOT NULL)
    ),
  ADD CONSTRAINT `chk_mdt_consultation_archive_state`
    CHECK (
      `archived_at` IS NULL
      OR (`status` = 2 AND `stage` = 5 AND `archived_version` >= 1)
    );

-- 归档医生外键
ALTER TABLE `mdt_consultation`
  ADD CONSTRAINT `fk_mdt_consultation_archived_by`
    FOREIGN KEY (`archived_by`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT;

-- ============================================================
-- 3. mdt_stage_summary：阶段性总结
-- 一个会诊可以有多个版本；每个版本有独立确认状态。
-- ============================================================

CREATE TABLE `mdt_stage_summary` (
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

-- ============================================================
-- 4. mdt_final_opinion：最终综合意见
-- 状态必须严格为：
--   0=待医生审核；
--   1=医生审核版本已保存，待最终确认；
--   2=医生已确认。
-- ============================================================

CREATE TABLE `mdt_final_opinion` (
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

-- ============================================================
-- 5. medical_report：增加审核中状态、审核开始时间和版本号
-- 保留原有类型/来源互斥、来源唯一索引、三个普通索引和四个外键。
-- ============================================================

-- 5.1 增加字段
ALTER TABLE `medical_report`
  ADD COLUMN `review_started_at` DATETIME NULL
    COMMENT '审核开始时间；审核中/通过/驳回时必填'
    AFTER `reviewer_comment`,
  ADD COLUMN `version` INT UNSIGNED NOT NULL DEFAULT 1
    COMMENT '当前报告正文版本号，从 1 开始'
    AFTER `published_at`;

-- 5.2 删除需要重建的旧 CHECK
-- 必须使用实际存在的约束名，不能删除其他 CHECK。
ALTER TABLE `medical_report`
  DROP CHECK `chk_medical_report_review_status`;

ALTER TABLE `medical_report`
  DROP CHECK `chk_medical_report_review_fields`;

ALTER TABLE `medical_report`
  DROP CHECK `chk_medical_report_publish_time`;

-- 5.3 建立新的状态、字段组合、审核时间和版本 CHECK
ALTER TABLE `medical_report`
  ADD CONSTRAINT `chk_medical_report_review_status`
    CHECK (`review_status` IN (0, 1, 2, 3)),
  ADD CONSTRAINT `chk_medical_report_version`
    CHECK (`version` >= 1),
  ADD CONSTRAINT `chk_medical_report_review_fields`
    CHECK (
      -- 0 待审核：允许公共队列/已认领，但不能有审核结果或发布时间
      (`review_status` = 0
       AND `review_started_at` IS NULL
       AND `reviewed_at` IS NULL
       AND `published_at` IS NULL
       AND `reviewer_comment` IS NULL)
      OR
      -- 1 审核通过：审核人、开始时间、审核时间必填；发布时间可选
      (`review_status` = 1
       AND `reviewer_doctor_id` IS NOT NULL
       AND `review_started_at` IS NOT NULL
       AND `reviewed_at` IS NOT NULL)
      OR
      -- 2 审核驳回：审核人、开始时间、审核时间必填；不得发布
      (`review_status` = 2
       AND `reviewer_doctor_id` IS NOT NULL
       AND `review_started_at` IS NOT NULL
       AND `reviewed_at` IS NOT NULL
       AND `published_at` IS NULL)
      OR
      -- 3 审核中：审核人、开始时间必填；尚无审核完成/发布时间
      (`review_status` = 3
       AND `reviewer_doctor_id` IS NOT NULL
       AND `review_started_at` IS NOT NULL
       AND `reviewed_at` IS NULL
       AND `published_at` IS NULL)
    ),
  ADD CONSTRAINT `chk_medical_report_review_time`
    CHECK (
      `reviewed_at` IS NULL
      OR (`review_started_at` IS NOT NULL AND `review_started_at` <= `reviewed_at`)
    ),
  ADD CONSTRAINT `chk_medical_report_publish_time`
    CHECK (
      `published_at` IS NULL
      OR (
        `review_status` = 1
        AND `reviewed_at` IS NOT NULL
        AND `published_at` >= `reviewed_at`
      )
    );

-- ============================================================
-- 6. system_setting：管理员可在线修改的全局运行参数
-- 不保存通知偏好、主题、密钥或连接信息。
-- ============================================================

CREATE TABLE `system_setting` (
  `setting_key`           VARCHAR(100) NOT NULL COMMENT '配置键，例如 platform.name',
  `setting_value`         JSON         NOT NULL COMMENT '配置值 JSON',
  `description`           VARCHAR(255) NULL COMMENT '配置说明',
  `updated_by_account_id` BIGINT UNSIGNED NULL COMMENT '最后修改人账号 ID，关联 account.id',
  `updated_at`            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`setting_key`),
  KEY `idx_system_setting_updated_by` (`updated_by_account_id`),

  CONSTRAINT `chk_system_setting_key`
    CHECK (TRIM(`setting_key`) <> ''),

  CONSTRAINT `fk_system_setting_account`
    FOREIGN KEY (`updated_by_account_id`) REFERENCES `account` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='系统全局运行参数；不保存通知偏好、主题或密钥';

-- ============================================================
-- 迁移结束
--
-- 预期结果：
--   - 原 22 张表全部保留；
--   - 新增 3 张表：
--       mdt_stage_summary
--       mdt_final_opinion
--       system_setting
--   - 最终 25 张表；
--   - doctor 增加 specialties；
--   - mdt_consultation 增加 stage/archived_at/archived_by/archived_version；
--   - medical_report 增加 review_started_at/version；
--   - 未删除或重建任何已有业务表。
--
-- 注意：
--   DDL 隐式提交，若中途失败，请根据错误定位已完成的段落，
--   修复后从失败段继续或恢复备份，不要直接重复执行整个脚本。
-- ============================================================
