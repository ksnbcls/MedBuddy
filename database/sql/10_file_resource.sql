-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：文件资源
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/10_file_resource.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 06_ai_consultation.sql；
--   3. 已执行 08_mdt_consultation_message.sql。
--
-- 说明：
--   1. 本脚本只创建 file_resource 一张表。
--   2. 只管理 AI 问诊消息和 MDT 会诊消息中的图片/文件附件。
--   3. 文件二进制不存入 MySQL，只保存元数据和 storage_key。
--   4. 一个消息可以关联多个文件；一个文件只能关联一条消息。
--   5. 消息的跨表可见性和访问权限由后端校验，不在 CHECK 中实现。
--   6. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `file_resource` (
  `id`                         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '文件资源主键',
  `original_filename`          VARCHAR(255)    NOT NULL COMMENT '原始文件名',
  `storage_key`                VARCHAR(500)
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_bin
    NOT NULL COMMENT '文件存储标识/对象存储 key，全局唯一（区分大小写）',
  `mime_type`                  VARCHAR(100)    NOT NULL COMMENT '文件 MIME 类型',
  `file_size_bytes`            BIGINT UNSIGNED NOT NULL COMMENT '文件大小，单位字节，必须大于 0',
  `ai_consultation_message_id` BIGINT UNSIGNED NULL COMMENT '关联 ai_consultation_message.id；AI 问诊附件填写',
  `mdt_consultation_message_id` BIGINT UNSIGNED NULL COMMENT '关联 mdt_consultation_message.id；MDT 会诊附件填写',
  `created_at`                 DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_file_resource_storage_key` (`storage_key`),
  KEY `idx_file_resource_ai_message` (`ai_consultation_message_id`),
  KEY `idx_file_resource_mdt_message` (`mdt_consultation_message_id`),

  CONSTRAINT `chk_file_resource_source`
    CHECK (
      (`ai_consultation_message_id` IS NOT NULL AND `mdt_consultation_message_id` IS NULL)
      OR
      (`ai_consultation_message_id` IS NULL AND `mdt_consultation_message_id` IS NOT NULL)
    ),
  CONSTRAINT `chk_file_resource_size`
    CHECK (`file_size_bytes` > 0),
  CONSTRAINT `chk_file_resource_filename`
    CHECK (TRIM(`original_filename`) <> ''),
  CONSTRAINT `chk_file_resource_storage_key`
    CHECK (TRIM(`storage_key`) <> ''),
  CONSTRAINT `chk_file_resource_mime_type`
    CHECK (TRIM(`mime_type`) <> ''),

  CONSTRAINT `fk_file_resource_ai_message`
    FOREIGN KEY (`ai_consultation_message_id`)
    REFERENCES `ai_consultation_message` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_file_resource_mdt_message`
    FOREIGN KEY (`mdt_consultation_message_id`)
    REFERENCES `mdt_consultation_message` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='文件资源表：只保存 AI 问诊/MDT 会诊附件的元数据';
