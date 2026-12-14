-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：患者健康档案与患者病例
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/04_patient_profile_case.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 已执行 03_doctor_patient.sql；
--   4. 本脚本不重复创建 patient、doctor、department 等已有表。
--
-- 说明：
--   1. patient_health_profile 与 patient 一对一。
--   2. patient_case 与 patient 一对多。
--   3. JSON 字段允许为 NULL，不使用 JSON 默认值表达式；
--      应用层在创建记录时应初始化为空数组，例如 []。
--   4. 医疗数据不采用级联删除，所有外键删除策略使用 RESTRICT。
--   5. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ------------------------------------------------------------
-- 1. patient_health_profile：患者健康档案表
-- 与 patient 一对一；只保存长期健康信息和患者设置，
-- 不重复 patient 表中的姓名、血型、身高、体重等字段。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `patient_health_profile` (
  `id`                        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '健康档案主键',
  `patient_id`                BIGINT UNSIGNED NOT NULL COMMENT '关联 patient.id，一个患者一份健康档案',
  `allergies`                 JSON            NULL COMMENT '过敏史，JSON 数组，例如 ["青霉素过敏"]',
  `chronic_diseases`          JSON            NULL COMMENT '慢性病，JSON 数组',
  `medical_history`           JSON            NULL COMMENT '既往病史，JSON 数组',
  `surgeries`                 JSON            NULL COMMENT '手术史，JSON 数组',
  `emergency_contact_name`    VARCHAR(64)     NULL COMMENT '紧急联系人姓名',
  `emergency_contact_relation` VARCHAR(32)    NULL COMMENT '紧急联系人关系，如配偶、父母、子女',
  `emergency_contact_phone`   VARCHAR(20)     NULL COMMENT '紧急联系人电话',
  `message_notification`      TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否接收消息提醒：0=否，1=是',
  `report_notification`       TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '是否接收报告提醒：0=否，1=是',
  `follow_up_notification`    TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否接收随访提醒：0=否，1=是',
  `share_medical_records`     TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否允许共享医疗记录：0=否，1=是',
  `research_consent`          TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否同意科研使用：0=否，1=是',
  `created_at`                DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`                DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_health_profile_patient_id` (`patient_id`),

  CONSTRAINT `chk_health_message_notification`
    CHECK (`message_notification` IN (0, 1)),
  CONSTRAINT `chk_health_report_notification`
    CHECK (`report_notification` IN (0, 1)),
  CONSTRAINT `chk_health_follow_up_notification`
    CHECK (`follow_up_notification` IN (0, 1)),
  CONSTRAINT `chk_health_share_medical_records`
    CHECK (`share_medical_records` IN (0, 1)),
  CONSTRAINT `chk_health_research_consent`
    CHECK (`research_consent` IN (0, 1)),

  CONSTRAINT `fk_health_profile_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='患者健康档案表；与 patient 一对一';

-- ------------------------------------------------------------
-- 2. patient_case：患者病例表
-- 一个患者可以有多条病例；科室、医生允许为空，便于从 AI 问诊等
-- 来源创建尚未分配科室/医生的病例。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `patient_case` (
  `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '病例主键',
  `patient_id`       BIGINT UNSIGNED NOT NULL COMMENT '关联 patient.id',
  `case_no`          VARCHAR(32)     NOT NULL COMMENT '病例编号，全局唯一，如 C-20261205-01',
  `visit_date`       DATETIME        NOT NULL COMMENT '就诊时间',
  `department_id`    BIGINT UNSIGNED NULL COMMENT '关联 department.id，允许为空',
  `doctor_id`        BIGINT UNSIGNED NULL COMMENT '关联 doctor.id，允许为空',
  `visit_type`       VARCHAR(16)     NOT NULL DEFAULT 'other' COMMENT '就诊类型：initial=初诊，follow_up=复诊，other=其他',
  `chief_complaint`  TEXT            NULL COMMENT '主诉',
  `symptoms`         JSON            NULL COMMENT '症状，JSON 数组',
  `diagnosis`        VARCHAR(500)    NULL COMMENT '诊断结果',
  `treatment`        TEXT            NULL COMMENT '治疗建议',
  `medications`      JSON            NULL COMMENT '用药信息，JSON 数组，元素可包含 name/dosage/frequency',
  `follow_ups`       JSON            NULL COMMENT '随访信息，JSON 数组，元素可包含 date/department/note',
  `status`           VARCHAR(32)     NOT NULL DEFAULT 'follow_up' COMMENT '病例状态：follow_up=随访中，pending_revisit=待复诊，closed=已结案',
  `notes`            TEXT            NULL COMMENT '备注',
  `created_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_patient_case_case_no` (`case_no`),
  KEY `idx_patient_case_patient_visit` (`patient_id`, `visit_date`),
  KEY `idx_patient_case_department_id` (`department_id`),
  KEY `idx_patient_case_doctor_id` (`doctor_id`),
  KEY `idx_patient_case_status` (`status`),

  CONSTRAINT `chk_patient_case_visit_type`
    CHECK (`visit_type` IN ('initial', 'follow_up', 'other')),
  CONSTRAINT `chk_patient_case_status`
    CHECK (`status` IN ('follow_up', 'pending_revisit', 'closed')),

  CONSTRAINT `fk_patient_case_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,

  CONSTRAINT `fk_patient_case_department`
    FOREIGN KEY (`department_id`) REFERENCES `department` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,

  CONSTRAINT `fk_patient_case_doctor`
    FOREIGN KEY (`doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='患者病例表；一个患者可有多条病例';
