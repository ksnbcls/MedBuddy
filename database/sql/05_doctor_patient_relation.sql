-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：医患关系
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/05_doctor_patient_relation.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 已执行 03_doctor_patient.sql。
--
-- 说明：
--   1. 本脚本只创建 doctor_patient_relation 一张表。
--   2. 同一医生与患者只保留一条关系记录；拒绝或取消后再次申请时，
--      更新原记录，不新增重复关系。
--   3. 只有 status = 'accepted' 表示正式建立医患关系。
--   4. 不创建独立申请表、邀请表、触发器或存储过程。
--   5. 本脚本不插入任何演示数据。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `doctor_patient_relation` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '医患关系主键',
  `doctor_id`   BIGINT UNSIGNED NOT NULL COMMENT '关联 doctor.id',
  `patient_id`  BIGINT UNSIGNED NOT NULL COMMENT '关联 patient.id',
  `initiator`   VARCHAR(16)     NOT NULL COMMENT '发起方：doctor=医生发起，patient=患者发起',
  `status`      VARCHAR(16)     NOT NULL DEFAULT 'pending' COMMENT '关系状态：pending=待处理，accepted=已接受，rejected=已拒绝，cancelled=已取消',
  `message`     VARCHAR(500)    NULL COMMENT '申请或邀请留言',
  `created_at`  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `handled_at`  DATETIME        NULL COMMENT '处理时间；待处理时为 NULL',
  `updated_at`  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_relation_doctor_patient` (`doctor_id`, `patient_id`),
  KEY `idx_relation_patient_status` (`patient_id`, `status`),
  KEY `idx_relation_doctor_status` (`doctor_id`, `status`),

  CONSTRAINT `chk_relation_initiator`
    CHECK (`initiator` IN ('doctor', 'patient')),
  CONSTRAINT `chk_relation_status`
    CHECK (`status` IN ('pending', 'accepted', 'rejected', 'cancelled')),

  CONSTRAINT `fk_relation_doctor`
    FOREIGN KEY (`doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_relation_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='医患关系表：同一医生与患者保留一条关系记录';
