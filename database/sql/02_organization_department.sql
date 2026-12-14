-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：机构与科室
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/02_organization_department.sql
--
-- 说明：
-- 1. 本脚本只创建 organization、department 两张表及其层级/停用保护触发器。
-- 2. 不插入任何医院、科室演示数据。
-- 3. 机构、科室通过 status 逻辑停用，不进行物理删除。
-- 4. 科室最多两级：
--      一级：parent_id IS NULL
--      二级：parent_id 指向一级科室
--    通过触发器校验，不能形成三级、自引用或跨机构父子关系。
-- 5. 触发器只作为数据库兜底；应用层仍必须在事务中校验并处理错误。
-- 6. MySQL 8.0.16 不允许在触发器中针对触发表执行 SELECT ... FOR UPDATE
--    （会报 ERROR 1442），因此本脚本改为锁定 organization 行来序列化
--    同一机构下的科室层级变更。
-- 7. 应用层执行机构/科室层级写入时，必须使用 READ COMMITTED 隔离级别，
--    并在事务开始后先锁定对应的 organization 行；详见文件末尾的事务说明。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ------------------------------------------------------------
-- 1. organization：医疗机构表
-- 支持多机构扩展；当前业务可以先只创建一家机构。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `organization` (
  `id`                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '机构主键',
  `organization_code`  VARCHAR(50)     NOT NULL COMMENT '机构编码，全局唯一',
  `organization_name`  VARCHAR(128)    NOT NULL COMMENT '机构名称',
  `organization_type`  VARCHAR(32)     NOT NULL DEFAULT 'hospital' COMMENT '机构类型，如 hospital、clinic、other',
  `contact_phone`      VARCHAR(32)     NULL COMMENT '联系电话',
  `address`            VARCHAR(255)    NULL COMMENT '机构地址',
  `description`        VARCHAR(500)    NULL COMMENT '机构简介',
  `status`             TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '状态：0=停用，1=启用',
  `created_at`         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_organization_code` (`organization_code`),
  KEY `idx_organization_status` (`status`),
  KEY `idx_organization_name` (`organization_name`),
  CONSTRAINT `chk_organization_status`
    CHECK (`status` IN (0, 1))
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='医疗机构表，支持多机构扩展';

-- ------------------------------------------------------------
-- 2. department：科室表
-- 两级结构：
--   一级科室：parent_id = NULL；
--   二级科室：parent_id 指向同一 organization 下的一级科室。
-- 同一机构内科室编码、科室名称均唯一。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `department` (
  `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '科室主键',
  `organization_id`  BIGINT UNSIGNED NOT NULL COMMENT '所属机构 ID',
  `dept_code`        VARCHAR(50)     NOT NULL COMMENT '科室编码，同一机构内唯一',
  `dept_name`        VARCHAR(100)    NOT NULL COMMENT '科室名称，同一机构内唯一',
  `parent_id`        BIGINT UNSIGNED NULL COMMENT '上级科室 ID；NULL 表示一级科室',
  `description`      VARCHAR(500)    NULL COMMENT '科室简介',
  `sort_order`       INT             NOT NULL DEFAULT 0 COMMENT '展示排序，越小越靠前',
  `status`           TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '状态：0=停用，1=启用',
  `created_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_department_org_id` (`organization_id`, `id`),
  UNIQUE KEY `uk_department_org_code` (`organization_id`, `dept_code`),
  UNIQUE KEY `uk_department_org_name` (`organization_id`, `dept_name`),
  KEY `idx_department_parent` (`organization_id`, `parent_id`),
  KEY `idx_department_status` (`status`),
  KEY `idx_department_sort` (`organization_id`, `sort_order`),

  CONSTRAINT `chk_department_status`
    CHECK (`status` IN (0, 1)),
  CONSTRAINT `chk_department_sort_order`
    CHECK (`sort_order` >= 0),

  CONSTRAINT `fk_department_organization`
    FOREIGN KEY (`organization_id`) REFERENCES `organization` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,

  CONSTRAINT `fk_department_parent`
    FOREIGN KEY (`organization_id`, `parent_id`)
    REFERENCES `department` (`organization_id`, `id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='科室表，最多支持两级科室';

-- ------------------------------------------------------------
-- 3. 两级科室约束：插入
-- 规则：
--   1) 机构必须存在且为启用状态；
--   2) 有上级时，上级必须存在；
--   3) 上级必须属于同一机构；
--   4) 上级必须是一级科室（parent_id 为 NULL）；
--   5) 上级必须为启用状态。
--
-- 注：不在 BEFORE INSERT 中比较 NEW.parent_id = NEW.id；
--     AUTO_INCREMENT 主键在 BEFORE INSERT 阶段通常尚未分配最终值。
--
-- 并发说明：
--   - MySQL 8.0.16 不允许在触发器中 SELECT ... FOR UPDATE 触发表；
--   - 因此先锁定 organization 行，序列化同一机构下的科室层级变更；
--   - 父科室和子科室校验使用普通 SELECT；应用层必须使用 READ COMMITTED，
--     使机构行锁之后的读取能看到最新已提交数据。
-- ------------------------------------------------------------
DROP TRIGGER IF EXISTS `trg_department_bi_two_level`;

DELIMITER $$

CREATE TRIGGER `trg_department_bi_two_level`
BEFORE INSERT ON `department`
FOR EACH ROW
BEGIN
  DECLARE v_org_status TINYINT UNSIGNED DEFAULT NULL;
  DECLARE v_parent_org_id BIGINT UNSIGNED DEFAULT NULL;
  DECLARE v_parent_parent_id BIGINT UNSIGNED DEFAULT NULL;
  DECLARE v_parent_status TINYINT UNSIGNED DEFAULT NULL;

  SELECT o.status
    INTO v_org_status
    FROM `organization` AS o
   WHERE o.id = NEW.organization_id
   FOR UPDATE;

  IF v_org_status IS NULL THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Organization does not exist';
  END IF;

  IF v_org_status <> 1 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Cannot create a department under an inactive organization';
  END IF;

  IF NEW.parent_id IS NOT NULL THEN
    SELECT d.organization_id, d.parent_id, d.status
      INTO v_parent_org_id, v_parent_parent_id, v_parent_status
      FROM `department` AS d
     WHERE d.id = NEW.parent_id;

    IF v_parent_org_id IS NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Parent department does not exist';
    END IF;

    IF v_parent_org_id <> NEW.organization_id THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Parent department must belong to the same organization';
    END IF;

    IF v_parent_parent_id IS NOT NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Departments support at most two levels';
    END IF;

    IF v_parent_status <> 1 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Cannot create a department under an inactive parent department';
    END IF;
  END IF;
END$$

DELIMITER ;

-- ------------------------------------------------------------
-- 4. 两级科室约束：更新
-- 规则：
--   1) 目标机构必须存在；目标机构停用时，禁止激活或迁入；
--   2) 新的上级必须存在、同机构、为一级科室且启用；
--   3) 有子科室的科室不能再被设置为子科室，避免出现第三级；
--   4) 变更机构时，若已有子科室则拒绝，避免子科室仍挂旧机构；
--   5) 停用一级科室前，必须先停用其子科室；
--   6) 不允许把自身设为上级。
--
-- 并发说明：
--   - 不在触发表上使用 SELECT ... FOR UPDATE（MySQL 8.0.16 会报 1442）；
--   - 先按机构 ID 升序锁定涉及的 organization 行，再读取父/子科室；
--   - 同一机构下的层级变更被串行化，跨机构移动锁两个机构行；
--   - 应用层使用 READ COMMITTED，确保锁后普通 SELECT 不读旧快照；
--   - 可能发生死锁时由 MySQL 回滚其中一个事务，应用需重试。
-- ------------------------------------------------------------
DROP TRIGGER IF EXISTS `trg_department_bu_two_level`;

DELIMITER $$

CREATE TRIGGER `trg_department_bu_two_level`
BEFORE UPDATE ON `department`
FOR EACH ROW
BEGIN
  DECLARE v_old_org_status TINYINT UNSIGNED DEFAULT NULL;
  DECLARE v_new_org_status TINYINT UNSIGNED DEFAULT NULL;
  DECLARE v_parent_org_id BIGINT UNSIGNED DEFAULT NULL;
  DECLARE v_parent_parent_id BIGINT UNSIGNED DEFAULT NULL;
  DECLARE v_parent_status TINYINT UNSIGNED DEFAULT NULL;
  DECLARE v_child_id BIGINT UNSIGNED DEFAULT NULL;
  DECLARE v_active_child_id BIGINT UNSIGNED DEFAULT NULL;

  -- 按机构 ID 升序加锁，降低跨机构调整时的死锁概率。
  IF NEW.organization_id = OLD.organization_id THEN
    SELECT o.status
      INTO v_new_org_status
      FROM `organization` AS o
     WHERE o.id = NEW.organization_id
     FOR UPDATE;
    SET v_old_org_status = v_new_org_status;
  ELSE
    IF OLD.organization_id < NEW.organization_id THEN
      SELECT o.status
        INTO v_old_org_status
        FROM `organization` AS o
       WHERE o.id = OLD.organization_id
       FOR UPDATE;

      SELECT o.status
        INTO v_new_org_status
        FROM `organization` AS o
       WHERE o.id = NEW.organization_id
       FOR UPDATE;
    ELSE
      SELECT o.status
        INTO v_new_org_status
        FROM `organization` AS o
       WHERE o.id = NEW.organization_id
       FOR UPDATE;

      SELECT o.status
        INTO v_old_org_status
        FROM `organization` AS o
       WHERE o.id = OLD.organization_id
       FOR UPDATE;
    END IF;
  END IF;

  IF v_old_org_status IS NULL OR v_new_org_status IS NULL THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Organization does not exist';
  END IF;

  IF NEW.organization_id <> OLD.organization_id AND v_new_org_status <> 1 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Cannot move a department to an inactive organization';
  END IF;

  IF NEW.status = 1 AND v_new_org_status <> 1 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Cannot activate a department under an inactive organization';
  END IF;

  IF NEW.parent_id IS NOT NULL THEN
    IF NEW.parent_id = OLD.id THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A department cannot be its own parent';
    END IF;

    SELECT d.organization_id, d.parent_id, d.status
      INTO v_parent_org_id, v_parent_parent_id, v_parent_status
      FROM `department` AS d
     WHERE d.id = NEW.parent_id;

    IF v_parent_org_id IS NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Parent department does not exist';
    END IF;

    IF v_parent_org_id <> NEW.organization_id THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Parent department must belong to the same organization';
    END IF;

    IF v_parent_parent_id IS NOT NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Departments support at most two levels';
    END IF;

    IF (NEW.status = 1 OR NEW.parent_id <> OLD.parent_id)
       AND v_parent_status <> 1 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Cannot use an inactive parent department';
    END IF;
  END IF;

  -- 有子科室时不允许改变所属机构，避免子科室仍挂在旧机构。
  IF NEW.organization_id <> OLD.organization_id THEN
    SET v_child_id = NULL;
    SELECT d.id
      INTO v_child_id
      FROM `department` AS d
     WHERE d.parent_id = OLD.id
     LIMIT 1;

    IF v_child_id IS NOT NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Cannot change organization while the department has children';
    END IF;
  END IF;

  -- 有子科室的一级科室不能直接变成二级科室。
  IF NEW.parent_id IS NOT NULL
     AND (OLD.parent_id IS NULL OR NEW.parent_id <> OLD.parent_id) THEN
    SET v_child_id = NULL;
    SELECT d.id
      INTO v_child_id
      FROM `department` AS d
     WHERE d.parent_id = OLD.id
     LIMIT 1;

    IF v_child_id IS NOT NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A department with children cannot become a child department';
    END IF;
  END IF;

  -- 逻辑停用父科室前，必须先停用所有启用中的子科室。
  IF OLD.status = 1 AND NEW.status = 0 THEN
    SET v_active_child_id = NULL;
    SELECT d.id
      INTO v_active_child_id
      FROM `department` AS d
     WHERE d.parent_id = OLD.id
       AND d.status = 1
     LIMIT 1;

    IF v_active_child_id IS NOT NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Disable active child departments before disabling the parent';
    END IF;
  END IF;
END$$

DELIMITER ;

-- ------------------------------------------------------------
-- 5. 机构停用保护
-- 机构停用前，必须先停用该机构下所有启用中的科室。
-- 这样不会出现“机构已停用，但仍有启用科室”的不一致状态。
-- ------------------------------------------------------------
DROP TRIGGER IF EXISTS `trg_organization_bu_disable`;

DELIMITER $$

CREATE TRIGGER `trg_organization_bu_disable`
BEFORE UPDATE ON `organization`
FOR EACH ROW
BEGIN
  DECLARE v_active_department_id BIGINT UNSIGNED DEFAULT NULL;

  IF OLD.status = 1 AND NEW.status = 0 THEN
    SELECT d.id
      INTO v_active_department_id
      FROM `department` AS d
     WHERE d.organization_id = OLD.id
       AND d.status = 1
     LIMIT 1;

    IF v_active_department_id IS NOT NULL THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Disable active departments before disabling the organization';
    END IF;
  END IF;
END$$

DELIMITER ;

-- ============================================================
-- 说明：
-- 1. 本脚本不插入机构/科室数据。
-- 2. 逻辑停用请使用：
--      UPDATE department SET status = 0 WHERE id = ?;
--      UPDATE organization SET status = 0 WHERE id = ?;
--    不要物理删除。
-- 3. 外键使用 ON DELETE RESTRICT、ON UPDATE RESTRICT；
--    存在科室引用时不能删除/改号机构；存在子科室时不能删除/改号父科室。
-- 4. 触发器是数据库兜底，业务层仍需在事务中校验并捕获错误。
-- 5. 科室层级并发控制使用 organization 行锁，不使用触发表上的
--    SELECT ... FOR UPDATE（MySQL 8.0.16 会报 ERROR 1442）。
-- 6. 应用层事务要求（重要）：
--    REPEATABLE READ 下，如果事务在取得机构锁之前已经做过一致性读，
--    后续触发器中的普通 SELECT 可能继续使用旧快照，从而误判父子层级。
--    因此机构/科室层级写入必须使用 READ COMMITTED，并在事务开始后先锁定
--    organization 行，再执行科室插入/更新：
--
--      SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
--      START TRANSACTION;
--      SELECT id FROM organization WHERE id = ? FOR UPDATE;
--      -- 再执行 department INSERT/UPDATE
--      COMMIT;
--
--    跨机构移动按 organization.id 升序锁定，例如：
--
--      SELECT id FROM organization
--      WHERE id IN (?, ?)
--      ORDER BY id
--      FOR UPDATE;
--
--    如果应用坚持使用 REPEATABLE READ，则必须在事务中执行任何普通
--    SELECT 之前先取得 organization 行锁；否则不能保证并发层级判断正确。
-- ============================================================
