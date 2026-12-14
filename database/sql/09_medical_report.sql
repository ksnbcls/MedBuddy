-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：医疗报告
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/09_medical_report.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 已执行 03_doctor_patient.sql；
--   4. 已执行 06_ai_consultation.sql；
--   5. 已执行 07_mdt_consultation.sql。
--
-- 说明：
--   1. 本脚本只创建 medical_report 一张表，不创建报告版本表或审核记录表。
--   2. report_type=1：AI 问诊报告，来源必须是 ai_consultation_id；
--      report_type=2：MDT 会诊报告，来源必须是 mdt_consultation_id。
--   3. 审核通过但尚未发布是允许的：
--      review_status=1 且 published_at=NULL 表示“审核通过、待发布”。
--      患者查询必须同时满足 review_status=1 和 published_at IS NOT NULL。
--   4. 审核状态包含 0=待审核、1=审核通过、2=审核驳回、3=审核中；
--      待审核时允许 reviewer_doctor_id 为空或已认领，但审核结果字段必须为空。
--   5. 驳回后修改原报告重新提交，不新增报告记录；重新提交时重置审核字段，
--      review_status 回到 0。
--   6. 患者与来源患者一致性、来源是否已完成、审核权限、患者读取权限等
--      涉及跨表或业务权限的判断，由后端校验，不在 CHECK 中实现。
--   7. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `medical_report` (
  `id`                   BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '报告主键',
  `report_no`            VARCHAR(40)     NOT NULL COMMENT '报告编号，全局唯一',
  `report_type`          TINYINT UNSIGNED NOT NULL COMMENT '报告类型：1=AI问诊报告，2=MDT会诊报告',
  `patient_id`           BIGINT UNSIGNED NOT NULL COMMENT '关联 patient.id，报告所属患者',
  `reviewer_doctor_id`   BIGINT UNSIGNED NULL COMMENT '审核医生 ID；审核中、审核通过或驳回时必填',
  `ai_consultation_id`   BIGINT UNSIGNED NULL COMMENT 'AI 问诊来源 ID；AI 问诊报告必填',
  `mdt_consultation_id`  BIGINT UNSIGNED NULL COMMENT 'MDT 会诊来源 ID；MDT 报告必填',
  `title`                VARCHAR(200)    NOT NULL COMMENT '报告标题',
  `summary`              TEXT            NULL COMMENT '报告摘要',
  `report_content`       JSON            NOT NULL COMMENT '完整报告正文 JSON，不允许为空',
  `review_status`        TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '审核状态：0=待审核，1=审核通过，2=审核驳回，3=审核中',
  `reviewer_comment`     TEXT            NULL COMMENT '医生审核意见；待审核时必须为空',
  `review_started_at`    DATETIME        NULL COMMENT '审核开始时间；审核中/通过/驳回时必填',
  `reviewed_at`          DATETIME        NULL COMMENT '审核时间',
  `published_at`         DATETIME        NULL COMMENT '发布时间；审核通过但尚未发布时为 NULL',
  `version`              INT UNSIGNED    NOT NULL DEFAULT 1 COMMENT '当前报告正文版本号，从 1 开始',
  `created_at`           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_medical_report_no` (`report_no`),
  UNIQUE KEY `uk_medical_report_ai_source` (`ai_consultation_id`),
  UNIQUE KEY `uk_medical_report_mdt_source` (`mdt_consultation_id`),
  KEY `idx_medical_report_patient_status`
    (`patient_id`, `review_status`, `published_at`),
  KEY `idx_medical_report_reviewer_status`
    (`reviewer_doctor_id`, `review_status`),
  KEY `idx_medical_report_type_status`
    (`report_type`, `review_status`, `updated_at`),

  CONSTRAINT `chk_medical_report_type`
    CHECK (`report_type` IN (1, 2)),
  CONSTRAINT `chk_medical_report_source`
    CHECK (
      (`report_type` = 1
       AND `ai_consultation_id` IS NOT NULL
       AND `mdt_consultation_id` IS NULL)
      OR
      (`report_type` = 2
       AND `mdt_consultation_id` IS NOT NULL
       AND `ai_consultation_id` IS NULL)
    ),
  CONSTRAINT `chk_medical_report_review_status`
    CHECK (`review_status` IN (0, 1, 2, 3)),

  -- 0 待审核：允许公共队列/已认领，但不能有审核结果或发布时间。
  -- 1 审核通过：审核人、开始时间、审核时间必填；发布时间可以为空（待发布）。
  -- 2 审核驳回：审核人、开始时间、审核时间必填；发布时间必须为空。
  -- 3 审核中：审核人、开始时间必填；尚无审核完成/发布时间。
  CONSTRAINT `chk_medical_report_review_fields`
    CHECK (
      (`review_status` = 0
       AND `review_started_at` IS NULL
       AND `reviewed_at` IS NULL
       AND `published_at` IS NULL
       AND `reviewer_comment` IS NULL)
      OR
      (`review_status` = 1
       AND `reviewer_doctor_id` IS NOT NULL
       AND `review_started_at` IS NOT NULL
       AND `reviewed_at` IS NOT NULL)
      OR
      (`review_status` = 2
       AND `reviewer_doctor_id` IS NOT NULL
       AND `review_started_at` IS NOT NULL
       AND `reviewed_at` IS NOT NULL
       AND `published_at` IS NULL)
      OR
      (`review_status` = 3
       AND `reviewer_doctor_id` IS NOT NULL
       AND `review_started_at` IS NOT NULL
       AND `reviewed_at` IS NULL
       AND `published_at` IS NULL)
    ),
  CONSTRAINT `chk_medical_report_review_time`
    CHECK (
      `reviewed_at` IS NULL
      OR (`review_started_at` IS NOT NULL AND `review_started_at` <= `reviewed_at`)
    ),
  CONSTRAINT `chk_medical_report_version`
    CHECK (`version` >= 1),
  CONSTRAINT `chk_medical_report_publish_time`
    CHECK (
      `published_at` IS NULL
      OR (
        `review_status` = 1
        AND `reviewed_at` IS NOT NULL
        AND `published_at` >= `reviewed_at`
      )
    ),

  CONSTRAINT `fk_medical_report_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_medical_report_reviewer`
    FOREIGN KEY (`reviewer_doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_medical_report_ai_consultation`
    FOREIGN KEY (`ai_consultation_id`) REFERENCES `ai_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_medical_report_mdt_consultation`
    FOREIGN KEY (`mdt_consultation_id`) REFERENCES `mdt_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='医疗报告表：AI 问诊报告与 MDT 会诊报告统一管理';
