-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：管理员审计日志
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/12_audit_log.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 已执行 03_doctor_patient.sql。
--
-- 说明：
--   1. 本脚本只创建 audit_log 一张表。
--   2. 审计日志为追加式记录，不增加 updated_at，不设计日志分类表。
--   3. operator_account_id 关联 account.id，不重复保存操作人姓名和角色。
--   4. target_type/target_id 为多态业务对象标识，不建立外键。
--   5. detail 只保存必要的非敏感变更信息；密码、令牌、密钥等不得写入。
--   6. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `audit_log` (
  `id`                    BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '审计日志主键',
  `operator_account_id`   BIGINT UNSIGNED NOT NULL COMMENT '操作人账号 ID，关联 account.id',
  `operation_module`      VARCHAR(50)     NOT NULL COMMENT '操作模块：USER_MANAGEMENT、DOCTOR_REVIEW、ROLE_PERMISSION、SYSTEM_SETTING 等',
  `operation_type`        VARCHAR(50)     NOT NULL COMMENT '操作类型：CREATE、UPDATE、DELETE、ENABLE、DISABLE、APPROVE、REJECT、ASSIGN 等',
  `target_type`           VARCHAR(50)     NULL COMMENT '被操作对象类型；系统设置等可无数字对象 ID',
  `target_id`             BIGINT UNSIGNED NULL COMMENT '被操作对象 ID；系统设置等可为空',
  `operation_description` VARCHAR(1000)   NOT NULL COMMENT '操作描述，不得包含密码、令牌、密钥等敏感信息',
  `operation_result`      TINYINT UNSIGNED NOT NULL COMMENT '操作结果：1=成功，2=失败',
  `detail`                JSON            NULL COMMENT '操作详情 JSON，保存必要的非敏感变更信息',
  `ip_address`            VARCHAR(45)     NULL COMMENT '操作人 IP 地址，兼容 IPv4/IPv6',
  `user_agent`            VARCHAR(500)    NULL COMMENT '浏览器和设备信息',
  `created_at`            DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',

  PRIMARY KEY (`id`),
  KEY `idx_audit_log_operator_time`
    (`operator_account_id`, `created_at`),
  KEY `idx_audit_log_module_time`
    (`operation_module`, `created_at`),
  KEY `idx_audit_log_target_time`
    (`target_type`, `target_id`, `created_at`),
  KEY `idx_audit_log_result_time`
    (`operation_result`, `created_at`),

  CONSTRAINT `chk_audit_log_module`
    CHECK (TRIM(`operation_module`) <> ''),
  CONSTRAINT `chk_audit_log_type`
    CHECK (TRIM(`operation_type`) <> ''),
  CONSTRAINT `chk_audit_log_description`
    CHECK (TRIM(`operation_description`) <> ''),
  CONSTRAINT `chk_audit_log_target_type`
    CHECK (`target_type` IS NULL OR TRIM(`target_type`) <> ''),
  CONSTRAINT `chk_audit_log_target_pair`
    CHECK (`target_id` IS NULL OR `target_type` IS NOT NULL),
  CONSTRAINT `chk_audit_log_result`
    CHECK (`operation_result` IN (1, 2)),

  CONSTRAINT `fk_audit_log_account`
    FOREIGN KEY (`operator_account_id`) REFERENCES `account` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='管理员审计日志表；追加式记录，不保存敏感信息';
