-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：医生与患者
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/03_doctor_patient.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 本脚本不重复创建 account、organization、department 等表。
--
-- 说明：
--   1. patient.account_id、doctor.account_id 各自唯一，保证账号与患者/医生资料一对一。
--   2. doctor 不直接保存 organization_id/department_id；多机构、多科室执业通过
--      doctor_affiliation 表达。
--   3. id_card 本批次不纳入。若后续需要保存身份证信息，必须使用独立加密方案
--      （如应用层加密 + 密钥管理），不得直接存明文。
--   4. 性别采用 male/female/unknown 作为数据库标准值，由后端与前端“男/女/未填写”映射。
--   5. 本脚本不插入任何演示数据。
--   6. 不使用 MySQL 8.0.16 不支持的部分唯一索引；主要执业关系通过
--      生成列 + 唯一索引实现。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ------------------------------------------------------------
-- 1. patient：患者基本资料表
-- 一个账号最多对应一个患者；年龄由 birth_date 计算，不单独保存。
-- 不直接绑定 organization_id；账号状态由 account.status 管理。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `patient` (
  `id`            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '患者主键',
  `account_id`    BIGINT UNSIGNED NOT NULL COMMENT '关联 account.id，一个账号最多一个患者资料',
  `patient_no`    VARCHAR(32)     NOT NULL COMMENT '患者业务编号，如 P20260001',
  `real_name`     VARCHAR(64)     NOT NULL COMMENT '真实姓名',
  `gender`        VARCHAR(16)     NOT NULL DEFAULT 'unknown' COMMENT '性别：male/female/unknown',
  `birth_date`    DATE            NULL COMMENT '出生日期，年龄由该字段计算',
  `phone`         VARCHAR(20)     NULL COMMENT '联系电话',
  `address`       VARCHAR(255)    NULL COMMENT '联系地址',
  `blood_type`    VARCHAR(8)      NULL COMMENT '血型：A/B/AB/O/unknown',
  `height_cm`     DECIMAL(5,2)    NULL COMMENT '身高（厘米）',
  `weight_kg`     DECIMAL(5,2)    NULL COMMENT '体重（千克）',
  `created_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_patient_account_id` (`account_id`),
  UNIQUE KEY `uk_patient_patient_no` (`patient_no`),
  KEY `idx_patient_real_name` (`real_name`),
  KEY `idx_patient_phone` (`phone`),

  CONSTRAINT `chk_patient_gender`
    CHECK (`gender` IN ('male', 'female', 'unknown')),
  CONSTRAINT `chk_patient_blood_type`
    CHECK (`blood_type` IS NULL OR `blood_type` IN ('A', 'B', 'AB', 'O', 'unknown')),
  CONSTRAINT `chk_patient_height_cm`
    CHECK (`height_cm` IS NULL OR (`height_cm` >= 30 AND `height_cm` <= 300)),
  CONSTRAINT `chk_patient_weight_kg`
    CHECK (`weight_kg` IS NULL OR (`weight_kg` >= 1 AND `weight_kg` <= 500)),

  CONSTRAINT `fk_patient_account`
    FOREIGN KEY (`account_id`) REFERENCES `account` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='患者基本资料表；身份证信息暂不纳入，后续需加密存储';

-- ------------------------------------------------------------
-- 2. doctor：医生基本资料表
-- 一个账号最多对应一个医生；机构与科室关系由 doctor_affiliation 管理。
-- 专家资质、执业证书、审核状态不在本批次处理。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `doctor` (
  `id`                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '医生主键',
  `account_id`        BIGINT UNSIGNED NOT NULL COMMENT '关联 account.id，一个账号最多一个医生资料',
  `doctor_no`         VARCHAR(32)     NOT NULL COMMENT '医生业务编号，如 D01',
  `real_name`         VARCHAR(64)     NOT NULL COMMENT '真实姓名',
  `gender`            VARCHAR(16)     NOT NULL DEFAULT 'unknown' COMMENT '性别：male/female/unknown',
  `title`             VARCHAR(50)     NULL COMMENT '职称，如主任医师、主治医师',
  `phone`             VARCHAR(20)     NULL COMMENT '联系电话',
  `email`             VARCHAR(128)    NULL COMMENT '电子邮箱',
  `bio`               VARCHAR(1000)   NULL COMMENT '个人简介',
  `specialties`       JSON            NULL COMMENT '擅长领域 JSON 数组，例如 ["冠心病","高血压"]',
  `years_experience`  TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '从业年限',
  `status`            TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '医生资料状态：0=停用，1=启用',
  `joined_at`         DATETIME        NULL COMMENT '入驻/入职时间',
  `created_at`        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_doctor_account_id` (`account_id`),
  UNIQUE KEY `uk_doctor_doctor_no` (`doctor_no`),
  KEY `idx_doctor_real_name` (`real_name`),
  KEY `idx_doctor_phone` (`phone`),
  KEY `idx_doctor_status` (`status`),

  CONSTRAINT `chk_doctor_gender`
    CHECK (`gender` IN ('male', 'female', 'unknown')),
  CONSTRAINT `chk_doctor_years_experience`
    CHECK (`years_experience` <= 80),
  CONSTRAINT `chk_doctor_status`
    CHECK (`status` IN (0, 1)),

  CONSTRAINT `fk_doctor_account`
    FOREIGN KEY (`account_id`) REFERENCES `account` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='医生基本资料表；机构与科室通过 doctor_affiliation 关联';

-- ------------------------------------------------------------
-- 3. doctor_affiliation：医生机构科室执业关系表
-- 支持一个医生在多个机构、多个科室执业。
-- department 的复合唯一键 (organization_id, id) 保证科室属于同一机构。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `doctor_affiliation` (
  `id`                  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '执业关系主键',
  `doctor_id`           BIGINT UNSIGNED NOT NULL COMMENT '医生 ID',
  `organization_id`     BIGINT UNSIGNED NOT NULL COMMENT '机构 ID',
  `department_id`       BIGINT UNSIGNED NOT NULL COMMENT '科室 ID',
  `employee_no`         VARCHAR(50)     NULL COMMENT '医生在该机构的工号；无工号时写 NULL',
  `title`               VARCHAR(50)     NULL COMMENT '医生在该机构内的职称',
  `is_primary`          TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否主要执业机构：0=否，1=是',
  `status`              TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '执业关系状态：0=停用，1=启用',
  `start_date`          DATE            NULL COMMENT '执业开始日期',
  `end_date`            DATE            NULL COMMENT '执业结束日期；NULL 表示尚未结束',
  `active_primary_doctor_id` BIGINT UNSIGNED
    GENERATED ALWAYS AS (
      CASE
        WHEN `is_primary` = 1 AND `status` = 1 THEN `doctor_id`
        ELSE NULL
      END
    ) STORED COMMENT '主要执业关系约束辅助列：启用且为主要执业时等于 doctor_id，否则为 NULL',
  `created_at`          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_affiliation_doctor_org_dept`
    (`doctor_id`, `organization_id`, `department_id`),
  UNIQUE KEY `uk_affiliation_org_employee`
    (`organization_id`, `employee_no`),
  UNIQUE KEY `uk_affiliation_active_primary`
    (`active_primary_doctor_id`),
  KEY `idx_affiliation_org_dept`
    (`organization_id`, `department_id`),
  KEY `idx_affiliation_status`
    (`status`),

  CONSTRAINT `chk_affiliation_is_primary`
    CHECK (`is_primary` IN (0, 1)),
  CONSTRAINT `chk_affiliation_status`
    CHECK (`status` IN (0, 1)),
  CONSTRAINT `chk_affiliation_date_range`
    CHECK (`start_date` IS NULL OR `end_date` IS NULL OR `end_date` >= `start_date`),

  CONSTRAINT `fk_affiliation_doctor`
    FOREIGN KEY (`doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,

  CONSTRAINT `fk_affiliation_organization`
    FOREIGN KEY (`organization_id`) REFERENCES `organization` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,

  CONSTRAINT `fk_affiliation_department`
    FOREIGN KEY (`organization_id`, `department_id`)
    REFERENCES `department` (`organization_id`, `id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='医生机构科室执业关系表；支持多机构多科室执业';
