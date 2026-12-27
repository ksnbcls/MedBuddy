-- ============================================================
-- MedBuddy 数据库增量迁移脚本
-- 版本：V003
-- 主题：AI 问诊运行上下文与消息幂等
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V003_ai_consultation_runtime.sql
--
-- 前置条件：
--   1. database/sql/01–13 初始化脚本已执行；
--   2. V002_business_workflow.sql 已执行；
--   3. 当前数据库为 27 张表；
--   4. 已运行 V003_precheck.sql 并确认通过；
--   5. 已确认 V003 新增字段和唯一索引尚不存在。
--
-- 重要说明：
--   1. 本脚本只增加字段和唯一索引，不新建表，不删除或修改已有字段；
--   2. 不修改 V001/V002；
--   3. 不插入、不回填任何历史业务数据；
--   4. DDL 会隐式提交，执行前必须备份数据库；
--   5. 本脚本只能执行一次，不能重复执行；
--   6. 不适用于 MySQL 8.0.16 以下版本，不使用 ADD COLUMN IF NOT EXISTS。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ------------------------------------------------------------
-- 1. ai_consultation：保存恢复运行上下文所需的运行状态
-- ------------------------------------------------------------
ALTER TABLE `ai_consultation`
  ADD COLUMN `state_json` JSON NULL
    COMMENT '结构化问诊状态 ConsultationState 快照'
    AFTER `chief_complaint`,
  ADD COLUMN `skill_id` VARCHAR(80) NULL
    COMMENT '首次选定的问诊 Skill，后续轮次强制复用'
    AFTER `state_json`,
  ADD COLUMN `risk_advice` TEXT NULL
    COMMENT '任务三保存的高风险/紧急风险建议'
    AFTER `skill_id`;

-- ------------------------------------------------------------
-- 2. ai_consultation_message：患者消息幂等键
-- ------------------------------------------------------------
ALTER TABLE `ai_consultation_message`
  ADD COLUMN `client_message_id` VARCHAR(36) NULL
    COMMENT '患者消息幂等键，UUID'
    AFTER `sequence_no`,
  ADD UNIQUE KEY `uk_ai_message_client`
    (`consultation_id`, `client_message_id`);

-- ============================================================
-- 执行结束
-- ============================================================
