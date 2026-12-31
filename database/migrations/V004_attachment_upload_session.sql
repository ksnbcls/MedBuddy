-- ============================================================
-- MedBuddy 数据库增量迁移脚本
-- 版本：V004
-- 主题：终端扫码附件上传会话
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V004_attachment_upload_session.sql
--
-- 说明：
--   1. 本脚本只新增两张表，不修改现有表；
--   2. 上传会话用于终端与手机之间的短时上传关联；
--   3. 文件仍使用 ai_attachment_service 的 pending 暂存和 file_resource；
--   4. 会话 token 只保存 SHA-256 哈希，不保存明文；
--   5. 上传会话过期或被撤销后不能继续上传。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `attachment_upload_session` (
  `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '上传会话主键',
  `session_no`      VARCHAR(32)     NOT NULL COMMENT '上传会话业务编号',
  `patient_id`      BIGINT UNSIGNED NOT NULL COMMENT '患者 ID',
  `consultation_id` BIGINT UNSIGNED NULL COMMENT '关联问诊 ID，可在发送首条消息前为空',
  `token_hash`      CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL
    COMMENT '二维码上传 token 的 SHA-256 哈希',
  `status`          TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0=有效，1=已撤销',
  `expires_at`      DATETIME        NOT NULL COMMENT '上传会话过期时间',
  `revoked_at`      DATETIME        NULL COMMENT '撤销时间',
  `created_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_attachment_upload_session_no` (`session_no`),
  UNIQUE KEY `uk_attachment_upload_session_token` (`token_hash`),
  KEY `idx_attachment_upload_session_patient` (`patient_id`, `status`, `expires_at`),
  KEY `idx_attachment_upload_session_consultation` (`consultation_id`),

  CONSTRAINT `chk_attachment_upload_session_status`
    CHECK (`status` IN (0, 1)),
  CONSTRAINT `chk_attachment_upload_session_expiry`
    CHECK (`expires_at` > `created_at`),
  CONSTRAINT `chk_attachment_upload_session_revoked`
    CHECK (
      (`status` = 0 AND `revoked_at` IS NULL)
      OR
      (`status` = 1 AND `revoked_at` IS NOT NULL)
    ),

  CONSTRAINT `fk_attachment_upload_session_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_attachment_upload_session_consultation`
    FOREIGN KEY (`consultation_id`) REFERENCES `ai_consultation` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='扫码上传会话：绑定患者、问诊和短时上传 token';

CREATE TABLE IF NOT EXISTS `attachment_upload_item` (
  `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '上传项主键',
  `session_id`      BIGINT UNSIGNED NOT NULL COMMENT '所属上传会话',
  `upload_id`       CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL
    COMMENT '暂存上传 ID，UUID',
  `file_name`       VARCHAR(255)    NOT NULL COMMENT '原始文件名',
  `mime_type`       VARCHAR(100)    NOT NULL COMMENT '文件 MIME 类型',
  `file_size_bytes` BIGINT UNSIGNED NOT NULL COMMENT '文件大小，单位字节',
  `created_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '上传时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_attachment_upload_item_upload` (`upload_id`),
  KEY `idx_attachment_upload_item_session` (`session_id`),

  CONSTRAINT `chk_attachment_upload_item_size`
    CHECK (`file_size_bytes` > 0),
  CONSTRAINT `chk_attachment_upload_item_filename`
    CHECK (TRIM(`file_name`) <> ''),
  CONSTRAINT `chk_attachment_upload_item_mime`
    CHECK (TRIM(`mime_type`) <> ''),

  CONSTRAINT `fk_attachment_upload_item_session`
    FOREIGN KEY (`session_id`) REFERENCES `attachment_upload_session` (`id`)
    ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='扫码上传会话中的文件项';

-- ============================================================
-- 执行结束
-- ============================================================
