-- ============================================================
-- MedBuddy 数据库增量迁移脚本
-- 版本：V002
-- 主题：业务工作流补充（报告审核任务、支付订单、MDT 收费与 ASR）
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V002_business_workflow.sql
--
-- 前置条件：
--   1. database/sql/01–13 初始化脚本已执行；
--   2. V001_p0_p1_hardening.sql 已执行；
--   3. 当前数据库为 25 张表；
--   4. 当前数据库没有业务数据；
--   5. 尚未执行 V002；
--   6. V002_precheck.sql 已检查通过。
--
-- 重要说明：
--   1. 本脚本是增量迁移，不修改 V001；
--   2. 不删除、不重建任何现有表；
--   3. 不插入演示数据，不回填历史业务数据；
--   4. DDL 会隐式提交，执行前必须备份数据库；
--   5. 本脚本只执行一次，不能重复执行；
--   6. 执行前请确认新表、新字段和约束名称不存在。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ============================================================
-- 1. mdt_consultation：MDT 收费、邀请、患者拒绝原因、AI 协作状态
-- ============================================================

ALTER TABLE `mdt_consultation`
  ADD COLUMN `fee_type` TINYINT UNSIGNED NOT NULL DEFAULT 0
    COMMENT '收费方式：0=免费，1=收费',
  ADD COLUMN `fee_amount` DECIMAL(10,2) NOT NULL DEFAULT 0.00
    COMMENT '当前收费金额',
  ADD COLUMN `fee_confirmed_amount` DECIMAL(10,2) NULL DEFAULT NULL
    COMMENT '患者确认的收费金额快照',
  ADD COLUMN `fee_confirmed_at` DATETIME NULL DEFAULT NULL
    COMMENT '患者确认收费方案的时间',
  ADD COLUMN `fee_revision` INT UNSIGNED NOT NULL DEFAULT 0
    COMMENT '医生调整收费方案的次数',
  ADD COLUMN `invite_message` VARCHAR(500) NULL DEFAULT NULL
    COMMENT '医生给患者的会诊邀请留言',
  ADD COLUMN `chief_complaint` TEXT NULL
    COMMENT '患者主诉/病情摘要',
  ADD COLUMN `patient_decline_reason` VARCHAR(500) NULL DEFAULT NULL
    COMMENT '患者拒绝会诊的原因；patient_participation=3 时填写',
  ADD COLUMN `collaboration_status` TINYINT UNSIGNED NOT NULL DEFAULT 0
    COMMENT 'AI 协作状态：0=idle，1=pending，2=analyzing，3=awaiting_review，4=revising，5=confirmed',
  ADD COLUMN `ai_step` TINYINT UNSIGNED NOT NULL DEFAULT 0
    COMMENT 'AI 协作展示步骤，0-6',
  ADD COLUMN `ai_round` INT UNSIGNED NOT NULL DEFAULT 0
    COMMENT 'AI 重新讨论轮次';

ALTER TABLE `mdt_consultation`
  ADD CONSTRAINT `chk_mdt_consultation_fee_type_amount`
    CHECK (
      (`fee_type` = 0 AND `fee_amount` = 0)
      OR
      (`fee_type` = 1 AND `fee_amount` > 0)
    ),
  ADD CONSTRAINT `chk_mdt_consultation_fee_confirmed`
    CHECK (
      (`fee_confirmed_at` IS NULL AND `fee_confirmed_amount` IS NULL)
      OR
      (
        `fee_confirmed_at` IS NOT NULL
        AND `fee_confirmed_amount` IS NOT NULL
        AND `fee_confirmed_amount` = `fee_amount`
        AND (
          (`fee_type` = 0 AND `fee_amount` = 0 AND `fee_confirmed_amount` = 0)
          OR
          (`fee_type` = 1 AND `fee_amount` > 0 AND `fee_confirmed_amount` > 0)
        )
      )
    ),
  ADD CONSTRAINT `chk_mdt_consultation_fee_revision`
    CHECK (`fee_revision` >= 0),
  ADD CONSTRAINT `chk_mdt_consultation_patient_decline`
    CHECK (
      (`patient_participation` = 3 AND `patient_decline_reason` IS NOT NULL)
      OR
      (`patient_participation` <> 3 AND `patient_decline_reason` IS NULL)
    ),
  ADD CONSTRAINT `chk_mdt_consultation_collaboration_status`
    CHECK (`collaboration_status` IN (0, 1, 2, 3, 4, 5)),
  ADD CONSTRAINT `chk_mdt_consultation_ai_step`
    CHECK (`ai_step` BETWEEN 0 AND 6),
  ADD CONSTRAINT `chk_mdt_consultation_ai_round`
    CHECK (`ai_round` >= 0);

-- ============================================================
-- 2. mdt_consultation_doctor：医生拒绝参与原因
--    拒绝原因属于具体医生参与记录，不放在 MDT 主表。
-- ============================================================

ALTER TABLE `mdt_consultation_doctor`
  ADD COLUMN `decline_reason` VARCHAR(500) NULL DEFAULT NULL
    COMMENT '医生拒绝参与的原因；participation_status=2 时填写';

ALTER TABLE `mdt_consultation_doctor`
  ADD CONSTRAINT `chk_mdt_doctor_decline_reason`
    CHECK (
      (`participation_status` = 2 AND `decline_reason` IS NOT NULL)
      OR
      (`participation_status` <> 2 AND `decline_reason` IS NULL)
    );

-- ============================================================
-- 3. mdt_consultation_message：ASR 原始文本、人工修正、实际发言时间
--    当前 content_type 定义：1=文本，2=图片，3=文件，4=系统消息。
-- ============================================================

ALTER TABLE `mdt_consultation_message`
  ADD COLUMN `content_origin` TINYINT UNSIGNED NOT NULL DEFAULT 1
    COMMENT '内容来源：1=人工输入，2=ASR 原始转写，3=人工修正',
  ADD COLUMN `raw_content` TEXT NULL
    COMMENT 'ASR 原始转写文本或人工修正前原文',
  ADD COLUMN `occurred_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    COMMENT '实际发言时间';

ALTER TABLE `mdt_consultation_message`
  ADD CONSTRAINT `chk_mdt_message_content_origin`
    CHECK (`content_origin` IN (1, 2, 3)),
  ADD CONSTRAINT `chk_mdt_message_content_origin_raw`
    CHECK (
      (
        `content_origin` IN (2, 3)
        AND `content_type` = 1
        AND `raw_content` IS NOT NULL
        AND CHAR_LENGTH(TRIM(`raw_content`)) > 0
      )
      OR
      (
        `content_origin` = 1
        AND `raw_content` IS NULL
      )
    );

-- ============================================================
-- 4. medical_report：意向审核医生、推荐科室
--    保留 reviewer_doctor_id 表示当前正式审核医生。
-- ============================================================

ALTER TABLE `medical_report`
  ADD COLUMN `preferred_reviewer_doctor_id` BIGINT UNSIGNED NULL DEFAULT NULL
    COMMENT '患者意向审核医生 ID，关联 doctor.id',
  ADD COLUMN `recommended_department_id` BIGINT UNSIGNED NULL DEFAULT NULL
    COMMENT 'AI 报告推荐科室 ID，关联 department.id';

ALTER TABLE `medical_report`
  ADD KEY `idx_medical_report_preferred_reviewer`
    (`preferred_reviewer_doctor_id`),
  ADD KEY `idx_medical_report_recommended_department`
    (`recommended_department_id`);

ALTER TABLE `medical_report`
  ADD CONSTRAINT `fk_medical_report_preferred_reviewer`
    FOREIGN KEY (`preferred_reviewer_doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  ADD CONSTRAINT `fk_medical_report_recommended_department`
    FOREIGN KEY (`recommended_department_id`) REFERENCES `department` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT;

-- ============================================================
-- 5. report_review_task：AI 报告审核任务及历史
--    completed_at 表示审核实际完成时间；
--    closed_at 表示任务关闭时间；
--    completed 状态两个时间均非空，rejected/cancelled 仅要求 closed_at 非空。
-- ============================================================

CREATE TABLE `report_review_task` (
  `id`                    BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '审核任务主键',
  `report_id`             BIGINT UNSIGNED NOT NULL COMMENT '关联 medical_report.id',
  `doctor_id`             BIGINT UNSIGNED NOT NULL COMMENT '审核医生 ID，关联 doctor.id',
  `status`                TINYINT UNSIGNED NOT NULL DEFAULT 0
    COMMENT '任务状态：0=pending_accept，1=accepted，2=rejected，3=completed，4=cancelled',
  `outcome`               TINYINT UNSIGNED NULL DEFAULT NULL
    COMMENT '审核结果：1=approved，2=returned；仅 completed 时填写',
  `reason`                VARCHAR(500) NULL DEFAULT NULL
    COMMENT '医生拒绝任务或任务取消原因',
  `created_at`            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    COMMENT '任务创建时间',
  `accepted_at`           DATETIME NULL DEFAULT NULL
    COMMENT '医生接受任务时间',
  `completed_at`          DATETIME NULL DEFAULT NULL
    COMMENT '审核任务实际完成时间；仅 completed 时填写',
  `closed_at`             DATETIME NULL DEFAULT NULL
    COMMENT '任务关闭时间；completed、rejected、cancelled 时填写',
  `active_report_id`      BIGINT UNSIGNED
    GENERATED ALWAYS AS (
      CASE
        WHEN `status` IN (0, 1) THEN `report_id`
        ELSE NULL
      END
    ) STORED COMMENT '活动任务唯一性辅助列：pending_accept/accepted 时等于 report_id',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_report_review_task_active_report` (`active_report_id`),
  KEY `idx_report_review_task_report_status` (`report_id`, `status`),
  KEY `idx_report_review_task_doctor_status` (`doctor_id`, `status`),
  KEY `idx_report_review_task_status_created` (`status`, `created_at`),

  CONSTRAINT `chk_report_review_task_status`
    CHECK (`status` IN (0, 1, 2, 3, 4)),
  CONSTRAINT `chk_report_review_task_outcome`
    CHECK (
      (`status` = 3 AND `outcome` IS NOT NULL AND `outcome` IN (1, 2))
      OR
      (`status` <> 3 AND `outcome` IS NULL)
    ),
  CONSTRAINT `chk_report_review_task_times`
    CHECK (
      (`status` = 0
       AND `accepted_at` IS NULL
       AND `completed_at` IS NULL
       AND `closed_at` IS NULL)
      OR
      (`status` = 1
       AND `accepted_at` IS NOT NULL
       AND `completed_at` IS NULL
       AND `closed_at` IS NULL)
      OR
      (`status` = 2
       AND `accepted_at` IS NULL
       AND `completed_at` IS NULL
       AND `closed_at` IS NOT NULL)
      OR
      (`status` = 3
       AND `accepted_at` IS NOT NULL
       AND `completed_at` IS NOT NULL
       AND `closed_at` IS NOT NULL)
      OR
      (`status` = 4
       AND `completed_at` IS NULL
       AND `closed_at` IS NOT NULL)
    ),
  CONSTRAINT `chk_report_review_task_time_order`
    CHECK (
      (
        `completed_at` IS NULL
        OR `closed_at` IS NULL
        OR `completed_at` <= `closed_at`
      )
      AND
      (
        `accepted_at` IS NULL
        OR `completed_at` IS NULL
        OR `accepted_at` <= `completed_at`
      )
      AND
      (
        `status` <> 4
        OR `accepted_at` IS NULL
        OR `accepted_at` <= `closed_at`
      )
    ),

  CONSTRAINT `fk_report_review_task_report`
    FOREIGN KEY (`report_id`) REFERENCES `medical_report` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_report_review_task_doctor`
    FOREIGN KEY (`doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='AI 报告审核任务及历史；活动任务由 active_report_id 唯一约束限制';

-- ============================================================
-- 6. payment_order：支付订单及历史
--    金额为下单快照；同一报告同时最多一笔 pending/paid 订单。
--    支付成功不改变报告审核状态。
-- ============================================================

CREATE TABLE `payment_order` (
  `id`                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '订单主键',
  `order_no`           VARCHAR(40) NOT NULL COMMENT '订单编号，全局唯一',
  `report_id`          BIGINT UNSIGNED NOT NULL COMMENT '关联 medical_report.id',
  `amount`             DECIMAL(10,2) NOT NULL COMMENT '下单金额快照',
  `currency`           CHAR(3) NOT NULL DEFAULT 'CNY' COMMENT '币种',
  `status`             TINYINT UNSIGNED NOT NULL DEFAULT 0
    COMMENT '订单状态：0=pending，1=paid，2=closed，3=refunded',
  `price_source`       TINYINT UNSIGNED NOT NULL
    COMMENT '金额来源：1=AI 平台价格，2=MDT 患者确认金额',
  `payment_channel`    VARCHAR(50) NULL DEFAULT NULL COMMENT '支付渠道',
  `payment_trade_no`   VARCHAR(100) NULL DEFAULT NULL COMMENT '支付交易号',
  `created_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `paid_at`            DATETIME NULL DEFAULT NULL COMMENT '支付时间',
  `closed_at`          DATETIME NULL DEFAULT NULL COMMENT '关闭时间',
  `refunded_at`        DATETIME NULL DEFAULT NULL COMMENT '退款时间',
  `updated_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `active_report_id`   BIGINT UNSIGNED
    GENERATED ALWAYS AS (
      CASE
        WHEN `status` IN (0, 1) THEN `report_id`
        ELSE NULL
      END
    ) STORED COMMENT '活动订单唯一性辅助列：pending/paid 时等于 report_id',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_payment_order_no` (`order_no`),
  UNIQUE KEY `uk_payment_order_active_report` (`active_report_id`),
  UNIQUE KEY `uk_payment_order_trade_no` (`payment_trade_no`),
  KEY `idx_payment_order_report_status` (`report_id`, `status`),
  KEY `idx_payment_order_status_created` (`status`, `created_at`),
  KEY `idx_payment_order_paid_at` (`paid_at`),

  CONSTRAINT `chk_payment_order_status`
    CHECK (`status` IN (0, 1, 2, 3)),
  CONSTRAINT `chk_payment_order_amount`
    CHECK (`amount` > 0),
  CONSTRAINT `chk_payment_order_price_source`
    CHECK (`price_source` IN (1, 2)),
  CONSTRAINT `chk_payment_order_times`
    CHECK (
      (`status` = 0
       AND `paid_at` IS NULL
       AND `closed_at` IS NULL
       AND `refunded_at` IS NULL)
      OR
      (`status` = 1
       AND `paid_at` IS NOT NULL
       AND `closed_at` IS NULL
       AND `refunded_at` IS NULL)
      OR
      (`status` = 2
       AND `paid_at` IS NULL
       AND `closed_at` IS NOT NULL
       AND `refunded_at` IS NULL)
      OR
      (`status` = 3
       AND `paid_at` IS NOT NULL
       AND `closed_at` IS NULL
       AND `refunded_at` IS NOT NULL)
    ),
  CONSTRAINT `chk_payment_order_time_order`
    CHECK (
      `paid_at` IS NULL
      OR `refunded_at` IS NULL
      OR `paid_at` <= `refunded_at`
    ),

  CONSTRAINT `fk_payment_order_report`
    FOREIGN KEY (`report_id`) REFERENCES `medical_report` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='支付订单及历史；同一报告同时最多一笔 pending/paid 订单';

-- ============================================================
-- V002 迁移结束
--
-- 预期结果：
--   - 原有 25 张表全部保留；
--   - 新增 report_review_task、payment_order；
--   - 最终 27 张业务表；
--   - 新增 17 个字段；
--   - 不插入业务数据。
--
-- 执行后请运行 V002_verify.sql。
-- ============================================================
