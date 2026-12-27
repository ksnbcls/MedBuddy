-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：AI 问诊
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/06_ai_consultation.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 已执行 03_doctor_patient.sql；
--   4. 已执行 04_patient_profile_case.sql；
--   5. 已执行 05_doctor_patient_relation.sql。
--
-- 说明：
--   1. 本脚本只创建 ai_consultation、ai_consultation_message 两张表。
--   2. 不创建报告表、文件表、智能体运行表；这些由后续模块负责。
--   3. 图片/文件消息只记录消息类型和文本/说明，不保存二进制内容；
--      后续统一文件模块通过消息 ID 建立关联。
--   4. 系统提示由 sender_type=4（系统）+ content_type=1（文本）表示，
--      不再单独占用 content_type。
--   5. 问诊报告后续通过报告模块关联 ai_consultation.id。
--   6. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ------------------------------------------------------------
-- 1. ai_consultation：AI 问诊主表
-- 一次问诊一条主记录；患者可拥有多次问诊。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `ai_consultation` (
  `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '问诊主键',
  `consultation_no`  VARCHAR(32)     NOT NULL COMMENT '问诊编号，全局唯一，如 AIC-20261214-001',
  `patient_id`       BIGINT UNSIGNED NOT NULL COMMENT '关联 patient.id',
  `title`            VARCHAR(200)    NOT NULL COMMENT '问诊标题',
  `chief_complaint`  TEXT            NULL COMMENT '患者主诉',
  `state_json`       JSON            NULL COMMENT '结构化问诊状态 ConsultationState 快照',
  `skill_id`         VARCHAR(80)     NULL COMMENT '首次选定的问诊 Skill，后续轮次强制复用',
  `risk_advice`      TEXT            NULL COMMENT '任务三保存的高风险/紧急风险建议',
  `status`           TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '问诊状态：0=进行中，1=已完成，2=已取消',
  `started_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '开始时间',
  `ended_at`         DATETIME        NULL COMMENT '结束时间；进行中时为 NULL',
  `created_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ai_consultation_no` (`consultation_no`),
  KEY `idx_ai_consultation_patient_started` (`patient_id`, `started_at`),
  KEY `idx_ai_consultation_status` (`status`),

  CONSTRAINT `chk_ai_consultation_status`
    CHECK (`status` IN (0, 1, 2)),
  CONSTRAINT `chk_ai_consultation_time`
    CHECK (`ended_at` IS NULL OR `ended_at` >= `started_at`),

  CONSTRAINT `fk_ai_consultation_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='AI 问诊主表；一次问诊一条记录';

-- ------------------------------------------------------------
-- 2. ai_consultation_message：AI 问诊消息表
-- 一条问诊包含多条消息；消息在同一问诊内按 sequence_no 排序。
-- 图片/文件消息的二进制或真实存储不在本表处理。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `ai_consultation_message` (
  `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '消息主键',
  `consultation_id`  BIGINT UNSIGNED NOT NULL COMMENT '关联 ai_consultation.id',
  `sender_type`      TINYINT UNSIGNED NOT NULL COMMENT '发送者类型：1=患者，2=AI 主智能体，3=AI 专业智能体，4=系统',
  `agent_name`       VARCHAR(100)    NULL COMMENT 'AI 智能体名称；患者和系统消息可为空',
  `content_type`     TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '消息类型：1=文本，2=图片，3=文件',
  `content`          TEXT            NULL COMMENT '消息文本或说明；图片/文件不在此存二进制',
  `sequence_no`      INT UNSIGNED    NOT NULL COMMENT '消息顺序号，从 1 开始，同一问诊内唯一',
  `client_message_id` VARCHAR(36)    NULL COMMENT '患者消息幂等键，UUID',
  `created_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发送时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ai_message_consultation_sequence` (`consultation_id`, `sequence_no`),
  UNIQUE KEY `uk_ai_message_client` (`consultation_id`, `client_message_id`),
  KEY `idx_ai_message_consultation_created` (`consultation_id`, `created_at`),

  CONSTRAINT `chk_ai_message_sender_type`
    CHECK (`sender_type` IN (1, 2, 3, 4)),
  CONSTRAINT `chk_ai_message_content_type`
    CHECK (`content_type` IN (1, 2, 3)),
  CONSTRAINT `chk_ai_message_sequence_no`
    CHECK (`sequence_no` >= 1),

  CONSTRAINT `fk_ai_message_consultation`
    FOREIGN KEY (`consultation_id`) REFERENCES `ai_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='AI 问诊消息表；按 sequence_no 保证消息顺序';
