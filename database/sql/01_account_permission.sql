-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：账号与权限（RBAC）
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/01_account_permission.sql
--
-- 说明：
-- 1. 本脚本只创建账号与权限模块的 5 张表，不创建业务模块表。
-- 2. 本脚本不插入角色、权限或演示账号数据，初始化数据应放在后续脚本中。
-- 3. 本脚本供人工审核，执行前请确认数据库连接、字符集和权限。
-- 4. 所有表使用 InnoDB、utf8mb4；主键统一使用 BIGINT UNSIGNED AUTO_INCREMENT。
-- 5. 当前不采用物理删除；账号/角色/权限通过 status 控制可用性。
-- 6. account.phone/email 允许 NULL；缺失联系方式必须写入 NULL，不要写入空字符串，
--    否则会与唯一索引冲突（MySQL 唯一索引允许多个 NULL，但只允许一个空字符串）。
-- ============================================================

CREATE DATABASE IF NOT EXISTS `medbuddy`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `medbuddy`;

SET NAMES utf8mb4;

-- ------------------------------------------------------------
-- 1. account：统一账号表
-- 患者、医生、管理员共用一张账号表。
-- 具体身份由 account_role 关联的角色决定，不在本表重复存储 role。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `account` (
  `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '账号主键',
  `account_no`      VARCHAR(32)     NOT NULL COMMENT '账号业务编号，如 A1001',
  `username`        VARCHAR(64)     NOT NULL COMMENT '登录用户名/登录账号',
  `phone`           VARCHAR(20)     NULL COMMENT '手机号，可为空但唯一',
  `email`           VARCHAR(128)    NULL COMMENT '邮箱，可为空但唯一',
  `password_hash`   VARCHAR(255)    NOT NULL COMMENT '密码哈希，禁止存储明文密码',
  `display_name`    VARCHAR(64)     NOT NULL COMMENT '显示姓名/昵称',
  `status`          TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '账号状态：0=禁用，1=启用，2=锁定',
  `last_login_at`   DATETIME        NULL COMMENT '最后登录时间',
  `created_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_account_account_no` (`account_no`),
  UNIQUE KEY `uk_account_username` (`username`),
  UNIQUE KEY `uk_account_phone` (`phone`),
  UNIQUE KEY `uk_account_email` (`email`),
  KEY `idx_account_status` (`status`),
  KEY `idx_account_created_at` (`created_at`)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='统一账号表：患者、医生、管理员共用';

-- ------------------------------------------------------------
-- 2. role：角色表
-- 内置角色建议至少包含 patient / doctor / admin。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `role` (
  `id`            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '角色主键',
  `role_code`     VARCHAR(50)     NOT NULL COMMENT '角色编码，如 patient、doctor、admin',
  `role_name`     VARCHAR(64)     NOT NULL COMMENT '角色名称，如 患者、医生/专家、管理员',
  `description`   VARCHAR(255)    NULL COMMENT '角色说明',
  `is_system`     TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '是否内置系统角色：0=否，1=是',
  `status`        TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '状态：0=禁用，1=启用',
  `sort_order`    INT             NOT NULL DEFAULT 0 COMMENT '展示排序，越小越靠前',
  `created_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_role_code` (`role_code`),
  KEY `idx_role_status` (`status`),
  KEY `idx_role_sort_order` (`sort_order`)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='RBAC 角色表';

-- ------------------------------------------------------------
-- 3. permission：权限表
-- 一条记录表示“某个模块的某个操作”，如 patient_profile.view。
-- 具体权限项由初始化脚本或管理端写入。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `permission` (
  `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '权限主键',
  `permission_code` VARCHAR(100)    NOT NULL COMMENT '权限编码，如 report.review',
  `permission_name` VARCHAR(100)    NOT NULL COMMENT '权限名称，如 审核报告',
  `module_code`     VARCHAR(50)     NOT NULL COMMENT '模块编码，如 patient_profile、report',
  `module_name`     VARCHAR(64)     NOT NULL COMMENT '模块名称，如 患者档案、会诊报告',
  `action_code`     VARCHAR(32)     NOT NULL COMMENT '操作编码，如 view、create、update、delete、approve',
  `description`     VARCHAR(255)    NULL COMMENT '权限说明',
  `status`          TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '状态：0=禁用，1=启用',
  `created_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_permission_code` (`permission_code`),
  KEY `idx_permission_module` (`module_code`),
  KEY `idx_permission_status` (`status`)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='RBAC 权限表：模块 + 操作';

-- ------------------------------------------------------------
-- 4. account_role：账号-角色关联表
-- 一个账号可有多个角色；通过 id 作为代理主键，同时约束账号与角色唯一。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `account_role` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '关联主键',
  `account_id`  BIGINT UNSIGNED NOT NULL COMMENT '账号 ID',
  `role_id`     BIGINT UNSIGNED NOT NULL COMMENT '角色 ID',
  `created_at`  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '分配时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_account_role` (`account_id`, `role_id`),
  KEY `idx_account_role_role_id` (`role_id`),
  CONSTRAINT `fk_account_role_account`
    FOREIGN KEY (`account_id`) REFERENCES `account` (`id`)
    ON DELETE RESTRICT
    ON UPDATE CASCADE,
  CONSTRAINT `fk_account_role_role`
    FOREIGN KEY (`role_id`) REFERENCES `role` (`id`)
    ON DELETE RESTRICT
    ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='账号与角色多对多关联表';

-- ------------------------------------------------------------
-- 5. role_permission：角色-权限关联表
-- 一个角色拥有多个权限；通过唯一键避免重复授权。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `role_permission` (
  `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '关联主键',
  `role_id`        BIGINT UNSIGNED NOT NULL COMMENT '角色 ID',
  `permission_id`  BIGINT UNSIGNED NOT NULL COMMENT '权限 ID',
  `created_at`     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '授权时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_role_permission` (`role_id`, `permission_id`),
  KEY `idx_role_permission_permission_id` (`permission_id`),
  CONSTRAINT `fk_role_permission_role`
    FOREIGN KEY (`role_id`) REFERENCES `role` (`id`)
    ON DELETE RESTRICT
    ON UPDATE CASCADE,
  CONSTRAINT `fk_role_permission_permission`
    FOREIGN KEY (`permission_id`) REFERENCES `permission` (`id`)
    ON DELETE RESTRICT
    ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='角色与权限多对多关联表';

-- ============================================================
-- 初始化数据说明（不在本脚本执行）：
-- 1. 建议内置角色：patient / doctor / admin。
-- 2. 权限项按模块和操作拆分，例如：
--    patient_profile.view、case.view、consultation.create、
--    mdt.view、mdt.manage、report.view、report.review、
--    report.publish、user.manage、permission.manage、audit.view、
--    system_setting.manage。
-- 3. 具体角色-权限矩阵应在确认产品权限后，使用独立的初始化脚本写入，
--    避免把尚未确认的矩阵固化在表结构脚本中。
-- ============================================================
