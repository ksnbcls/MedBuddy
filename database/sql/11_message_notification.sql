-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：消息通知
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/11_message_notification.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 05_doctor_patient_relation.sql；
--   3. 已执行 07_mdt_consultation.sql；
--   4. 已执行 09_medical_report.sql。
--
-- 说明：
--   1. 本脚本只创建 message_notification 一张表。
--   2. related_id 为多态关联字段，指向不同业务表，因此不建立外键；
--      其存在性和当前用户访问权限由后端校验。
--   3. 通知采用逻辑删除，不进行物理删除。
--   4. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `message_notification` (
  `id`                    BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '通知主键',
  `recipient_account_id`  BIGINT UNSIGNED NOT NULL COMMENT '接收通知的账号 ID，关联 account.id',
  `notification_type`     TINYINT UNSIGNED NOT NULL COMMENT '通知类型：1=医生邀请患者，2=患者申请关联医生，3=医生邀请参加MDT，4=患者收到MDT邀请，5=会诊时间提醒，6=AI问诊报告审核结果，7=MDT会诊报告审核结果',
  `title`                 VARCHAR(200)    NOT NULL COMMENT '通知标题',
  `content`               VARCHAR(1000)   NOT NULL COMMENT '通知内容',
  `related_type`          TINYINT UNSIGNED NOT NULL COMMENT '关联业务类型：1=医患关系，2=MDT会诊，3=医疗报告',
  `related_id`            BIGINT UNSIGNED NOT NULL COMMENT '关联业务记录 ID；按 related_type 指向不同表，不建立外键',
  `is_read`               TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否已读：0=未读，1=已读',
  `read_at`               DATETIME        NULL COMMENT '阅读时间；已读时必填',
  `is_deleted`            TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否逻辑删除：0=未删除，1=已删除',
  `deleted_at`            DATETIME        NULL COMMENT '逻辑删除时间；已删除时必填',
  `created_at`            DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',

  PRIMARY KEY (`id`),
  KEY `idx_notification_recipient_list`
    (`recipient_account_id`, `is_deleted`, `created_at`),
  KEY `idx_notification_recipient_unread`
    (`recipient_account_id`, `is_deleted`, `is_read`, `created_at`),
  KEY `idx_notification_related`
    (`related_type`, `related_id`),

  CONSTRAINT `chk_notification_type`
    CHECK (`notification_type` IN (1, 2, 3, 4, 5, 6, 7)),
  CONSTRAINT `chk_notification_related_type`
    CHECK (`related_type` IN (1, 2, 3)),
  CONSTRAINT `chk_notification_related_mapping`
    CHECK (
      (`notification_type` IN (1, 2) AND `related_type` = 1)
      OR (`notification_type` IN (3, 4, 5) AND `related_type` = 2)
      OR (`notification_type` IN (6, 7) AND `related_type` = 3)
    ),
  CONSTRAINT `chk_notification_read`
    CHECK (`is_read` IN (0, 1)),
  CONSTRAINT `chk_notification_read_at`
    CHECK (
      (`is_read` = 0 AND `read_at` IS NULL)
      OR (`is_read` = 1 AND `read_at` IS NOT NULL)
    ),
  CONSTRAINT `chk_notification_deleted`
    CHECK (`is_deleted` IN (0, 1)),
  CONSTRAINT `chk_notification_deleted_at`
    CHECK (
      (`is_deleted` = 0 AND `deleted_at` IS NULL)
      OR (`is_deleted` = 1 AND `deleted_at` IS NOT NULL)
    ),
  CONSTRAINT `chk_notification_title`
    CHECK (TRIM(`title`) <> ''),
  CONSTRAINT `chk_notification_content`
    CHECK (TRIM(`content`) <> ''),

  CONSTRAINT `fk_notification_account`
    FOREIGN KEY (`recipient_account_id`) REFERENCES `account` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='站内消息通知表；支持通知列表、未读统计和逻辑删除';
