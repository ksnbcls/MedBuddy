-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：系统设置
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/13_system_setting.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 本脚本不重复创建 account 等已有表。
--
-- 说明：
--   1. 本脚本只创建 system_setting 一张表。
--   2. 只保存管理员可在线修改的全局运行参数。
--   3. 不保存管理员通知偏好、主题、侧边栏、数据库密码、JWT 密钥、
--      AI Key、对象存储密钥等。
--   4. 不增加 id，不增加配置分类表。
--   5. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `system_setting` (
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
