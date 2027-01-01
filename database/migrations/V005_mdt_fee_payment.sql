-- ============================================================
-- MedBuddy 数据库增量迁移脚本
-- 版本：V005
-- 主题：MDT 会诊费订单归属与一次收费
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V005_mdt_fee_payment.sql
--
-- 前置条件：
--   1. database/sql/01–14 初始化脚本已执行；
--   2. V002_business_workflow.sql、V003_ai_consultation_runtime.sql、
--      V004_attachment_upload_session.sql 已执行；
--   3. 当前数据库为 29 张表；
--   4. 已运行 V005_precheck.sql 并确认通过；
--   5. 已确认新增字段、索引、外键和 CHECK 尚不存在。
--
-- 重要说明：
--   1. 本脚本只修改 payment_order，不新建表，不删除或重建已有表；
--   2. 不修改 V001，不修改 V002–V004；
--   3. AI 问诊报告订单继续使用 report_id + price_source=1，原路径不变；
--   4. MDT 会诊费订单使用 mdt_consultation_id + price_source=2，可先于报告生成；
--   5. 同一 MDT 会诊同一时刻最多一笔 pending/paid 订单，由生成列唯一索引保证；
--   6. 旧的 MDT 报告订单回填到 mdt_consultation_id 后解除 report_id 关联；
--   7. DDL 会隐式提交，执行前必须备份数据库；
--   8. 本脚本只能执行一次，不能重复执行；
--   9. 不适用于 MySQL 8.0.16 以下版本，不使用 ADD COLUMN IF NOT EXISTS；
--  10. 本脚本是“全新状态”迁移脚本；若执行中断或发现部分对象已存在，
--      不要直接重跑，先运行 V005_state.sql 识别阶段，再运行
--      V005_recover.sql 向前修复，最后运行 V005_verify.sql；
--  11. V005_state/V005_recover/V005_verify 均以当前 DATABASE() 为目标库；
--  12. 已移除 USE medbuddy；执行前校验 DATABASE() 与 @v005_expected_database。
-- ============================================================

SET NAMES utf8mb4;

SET @v005_expected_database := COALESCE(@v005_expected_database, 'medbuddy');

DELIMITER $$

DROP PROCEDURE IF EXISTS `_medbuddy_v005_guard`$$

CREATE PROCEDURE `_medbuddy_v005_guard`()
BEGIN
  IF DATABASE() IS NULL
     OR BINARY DATABASE() <> BINARY @v005_expected_database THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 migration: current database is not the expected target';
  END IF;
END$$

DELIMITER ;

CALL `_medbuddy_v005_guard`();
DROP PROCEDURE IF EXISTS `_medbuddy_v005_guard`;

-- ------------------------------------------------------------
-- 1. payment_order：增加 MDT 会诊归属，允许报告归属为空
--    先把新增字段写入，再回填旧 MDT 订单，最后加约束。
-- ------------------------------------------------------------
ALTER TABLE `payment_order`
  MODIFY COLUMN `report_id` BIGINT UNSIGNED NULL DEFAULT NULL
    COMMENT '关联 medical_report.id；AI 报告订单必填，MDT 会诊费订单为空',
  ADD COLUMN `mdt_consultation_id` BIGINT UNSIGNED NULL DEFAULT NULL
    COMMENT '关联 mdt_consultation.id；MDT 会诊费订单必填，AI 报告订单为空'
    AFTER `report_id`;

-- 旧结构下 MDT 收费订单挂在报告上，迁移时改为挂在会诊上。
-- AI 报告订单（price_source=1）不在此更新范围内。
UPDATE `payment_order` AS po
INNER JOIN `medical_report` AS mr ON mr.`id` = po.`report_id`
SET
  po.`mdt_consultation_id` = mr.`mdt_consultation_id`,
  po.`report_id` = NULL
WHERE po.`price_source` = 2
  AND mr.`report_type` = 2
  AND mr.`mdt_consultation_id` IS NOT NULL;

ALTER TABLE `payment_order`
  ADD COLUMN `active_mdt_consultation_id` BIGINT UNSIGNED
    GENERATED ALWAYS AS (
      CASE
        WHEN `status` IN (0, 1) AND `mdt_consultation_id` IS NOT NULL
          THEN `mdt_consultation_id`
        ELSE NULL
      END
    ) STORED
    COMMENT '活动会诊费订单唯一性辅助列：pending/paid 时等于 mdt_consultation_id',
  ADD UNIQUE KEY `uk_payment_order_active_mdt`
    (`active_mdt_consultation_id`),
  ADD KEY `idx_payment_order_mdt_status`
    (`mdt_consultation_id`, `status`),
  ADD CONSTRAINT `fk_payment_order_mdt_consultation`
    FOREIGN KEY (`mdt_consultation_id`) REFERENCES `mdt_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  ADD CONSTRAINT `chk_payment_order_source_link`
    CHECK (
      (
        `price_source` = 1
        AND `report_id` IS NOT NULL
        AND `mdt_consultation_id` IS NULL
      )
      OR
      (
        `price_source` = 2
        AND `report_id` IS NULL
        AND `mdt_consultation_id` IS NOT NULL
      )
    );

ALTER TABLE `payment_order`
  COMMENT = '支付订单及历史；AI 报告订单关联 report_id，MDT 会诊费订单关联 mdt_consultation_id；同一来源同时最多一笔 pending/paid 订单';

-- ============================================================
-- 执行结束
-- ============================================================
