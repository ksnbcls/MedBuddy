-- ============================================================
-- MedBuddy V005 向前修复/恢复脚本
-- 数据库：当前连接数据库（由 @v005_expected_database 校验）
-- 文件：database/migrations/V005_recover.sql
-- 目标版本：MySQL 8.0.16
--
-- 适用场景：
--   1. V005_mdt_fee_payment.sql 执行中断；
--   2. V005_state.sql 显示 PARTIAL_V005；
--   3. 全新库中需要以可重复执行方式完成 V005。
--
-- 设计说明：
--   1. MySQL DDL 隐式提交，不能依赖事务回滚多段 ALTER；
--   2. 先检查同名对象真实定义，定义错误立即 SIGNAL，不删除、不覆盖；
--   3. 只对缺失对象做安全补建，已存在的正确对象不重复创建；
--   4. 旧数据异常在 DDL 前尽可能检查，无法回填时中止；
--   5. 执行完成后必须运行 V005_verify.sql 校验真实定义；
--   6. 不删除、不重建任何已有表，不修改 V001；
--   7. 不使用 USE medbuddy；默认要求当前 DATABASE() 等于 medbuddy，
--      可通过会话变量 @v005_expected_database 指定测试目标库；
--   8. 同名对象定义错误时立即 SIGNAL，由人工处理，不自动删除或覆盖。
-- ============================================================

SET NAMES utf8mb4;

SET @v005_expected_database := COALESCE(@v005_expected_database, 'medbuddy');

DELIMITER $$

DROP PROCEDURE IF EXISTS `_medbuddy_v005_recover`$$

CREATE PROCEDURE `_medbuddy_v005_recover`()
BEGIN
  DECLARE v_db VARCHAR(64);
  DECLARE v_table_count INT;
  DECLARE v_required_tables INT;
  DECLARE v_report_present INT;
  DECLARE v_report_type_ok INT;
  DECLARE v_report_nullable VARCHAR(3);
  DECLARE v_has_mdt INT;
  DECLARE v_mdt_ok INT;
  DECLARE v_has_active INT;
  DECLARE v_active_ok INT;
  DECLARE v_has_unique INT;
  DECLARE v_unique_ok INT;
  DECLARE v_has_index INT;
  DECLARE v_index_ok INT;
  DECLARE v_has_fk INT;
  DECLARE v_fk_ok INT;
  DECLARE v_has_check INT;
  DECLARE v_check_ok INT;
  DECLARE v_anomaly INT;
  DECLARE v_pre_anomaly INT;
  DECLARE v_duplicates INT;

  SET v_db = DATABASE();

  IF v_db IS NULL OR BINARY v_db <> BINARY @v005_expected_database THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: current database is not the expected target';
  END IF;

  SELECT COUNT(*)
    INTO v_table_count
  FROM information_schema.tables
  WHERE table_schema = v_db
    AND table_type = 'BASE TABLE';

  IF v_table_count <> 29 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: expected 29 base tables';
  END IF;

  SELECT COUNT(*)
    INTO v_required_tables
  FROM information_schema.tables
  WHERE table_schema = v_db
    AND table_type = 'BASE TABLE'
    AND table_name IN (
      'payment_order',
      'medical_report',
      'mdt_consultation',
      'doctor_patient_relation'
    );

  IF v_required_tables <> 4 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: required tables are missing';
  END IF;

  -- ------------------------------------------------------------
  -- 阶段 0：先检查所有已存在同名对象的真实定义
  -- ------------------------------------------------------------
  SELECT COUNT(*)
    INTO v_report_present
  FROM information_schema.columns
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND column_name = 'report_id';

  IF v_report_present = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: payment_order.report_id is missing';
  END IF;

  SELECT COUNT(*)
    INTO v_report_type_ok
  FROM information_schema.columns
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND column_name = 'report_id'
    AND column_type = 'bigint(20) unsigned';

  IF v_report_type_ok = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: payment_order.report_id definition mismatch';
  END IF;

  SELECT is_nullable
    INTO v_report_nullable
  FROM information_schema.columns
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND column_name = 'report_id';

  SELECT COUNT(*)
    INTO v_has_mdt
  FROM information_schema.columns
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND column_name = 'mdt_consultation_id';

  SELECT COUNT(*)
    INTO v_mdt_ok
  FROM information_schema.columns
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND column_name = 'mdt_consultation_id'
    AND column_type = 'bigint(20) unsigned'
    AND is_nullable = 'YES';

  IF v_has_mdt = 1 AND v_mdt_ok = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: mdt_consultation_id definition mismatch';
  END IF;

  SELECT COUNT(*)
    INTO v_has_active
  FROM information_schema.columns
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND column_name = 'active_mdt_consultation_id';

  SELECT COUNT(*)
    INTO v_active_ok
  FROM information_schema.columns
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND column_name = 'active_mdt_consultation_id'
    AND column_type = 'bigint(20) unsigned'
    AND extra = 'STORED GENERATED'
    AND generation_expression LIKE '%`status` in (0,1)%'
    AND generation_expression LIKE '%`mdt_consultation_id` is not null%'
    AND generation_expression LIKE '%then `mdt_consultation_id` else NULL%';

  IF v_has_active = 1 AND v_active_ok = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: active_mdt_consultation_id definition mismatch';
  END IF;

  SELECT COUNT(*)
    INTO v_has_unique
  FROM information_schema.statistics
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND index_name = 'uk_payment_order_active_mdt';

  SELECT COUNT(*)
    INTO v_unique_ok
  FROM (
    SELECT
      MAX(non_unique) AS non_unique,
      GROUP_CONCAT(column_name ORDER BY seq_in_index) AS columns
    FROM information_schema.statistics
    WHERE table_schema = v_db
      AND table_name = 'payment_order'
      AND index_name = 'uk_payment_order_active_mdt'
    GROUP BY index_name
  ) AS indexes
  WHERE non_unique = 0
    AND columns = 'active_mdt_consultation_id';

  IF v_has_unique > 0 AND v_unique_ok = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: uk_payment_order_active_mdt definition mismatch';
  END IF;

  SELECT COUNT(*)
    INTO v_has_index
  FROM information_schema.statistics
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND index_name = 'idx_payment_order_mdt_status';

  SELECT COUNT(*)
    INTO v_index_ok
  FROM (
    SELECT
      MAX(non_unique) AS non_unique,
      GROUP_CONCAT(column_name ORDER BY seq_in_index) AS columns
    FROM information_schema.statistics
    WHERE table_schema = v_db
      AND table_name = 'payment_order'
      AND index_name = 'idx_payment_order_mdt_status'
    GROUP BY index_name
  ) AS indexes
  WHERE non_unique = 1
    AND columns = 'mdt_consultation_id,status';

  IF v_has_index > 0 AND v_index_ok = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: idx_payment_order_mdt_status definition mismatch';
  END IF;

  SELECT COUNT(*)
    INTO v_has_fk
  FROM information_schema.table_constraints
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND constraint_name = 'fk_payment_order_mdt_consultation'
    AND constraint_type = 'FOREIGN KEY';

  SELECT CASE
    WHEN COUNT(*) = 1
     AND COALESCE(SUM(
       k.column_name = 'mdt_consultation_id'
       AND k.referenced_table_name = 'mdt_consultation'
       AND k.referenced_column_name = 'id'
       AND r.update_rule = 'RESTRICT'
       AND r.delete_rule = 'RESTRICT'
     ), 0) = 1
      THEN 1
    ELSE 0
  END
    INTO v_fk_ok
  FROM information_schema.key_column_usage AS k
  INNER JOIN information_schema.referential_constraints AS r
    ON r.constraint_schema = k.constraint_schema
   AND r.constraint_name = k.constraint_name
   AND r.table_name = k.table_name
  WHERE k.table_schema = v_db
    AND k.table_name = 'payment_order'
    AND k.constraint_name = 'fk_payment_order_mdt_consultation';

  IF v_has_fk = 1 AND v_fk_ok = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: fk_payment_order_mdt_consultation definition mismatch';
  END IF;

  SELECT COUNT(*)
    INTO v_has_check
  FROM information_schema.table_constraints
  WHERE table_schema = v_db
    AND table_name = 'payment_order'
    AND constraint_name = 'chk_payment_order_source_link'
    AND constraint_type = 'CHECK';

  SELECT COUNT(*)
    INTO v_check_ok
  FROM information_schema.check_constraints AS cc
  INNER JOIN information_schema.table_constraints AS tc
    ON tc.constraint_schema = cc.constraint_schema
   AND tc.constraint_name = cc.constraint_name
  WHERE tc.table_schema = v_db
    AND tc.table_name = 'payment_order'
    AND tc.constraint_name = 'chk_payment_order_source_link'
    AND tc.constraint_type = 'CHECK'
    AND cc.check_clause LIKE '%`price_source` = 1%'
    AND cc.check_clause LIKE '%`report_id` is not null%'
    AND cc.check_clause LIKE '%isnull(`mdt_consultation_id`)%'
    AND cc.check_clause LIKE '%`price_source` = 2%'
    AND cc.check_clause LIKE '%isnull(`report_id`)%'
    AND cc.check_clause LIKE '%`mdt_consultation_id` is not null%';

  IF v_has_check = 1 AND v_check_ok = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: chk_payment_order_source_link definition mismatch';
  END IF;

  -- ------------------------------------------------------------
  -- 阶段 1：在执行 DDL 前检查可识别的旧数据异常
  -- ------------------------------------------------------------
  IF v_has_mdt = 0 THEN
    SELECT COUNT(*)
      INTO v_pre_anomaly
    FROM payment_order AS po
    LEFT JOIN medical_report AS mr ON mr.id = po.report_id
    WHERE
      po.price_source NOT IN (1, 2)
      OR (
        po.price_source = 1
        AND (
          po.report_id IS NULL
          OR mr.id IS NULL
          OR mr.report_type <> 1
        )
      )
      OR (
        po.price_source = 2
        AND (
          po.report_id IS NULL
          OR mr.id IS NULL
          OR mr.report_type <> 2
          OR mr.mdt_consultation_id IS NULL
        )
      );

    IF v_pre_anomaly > 0 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'V005 recovery: pre-migration payment_order anomalies found';
    END IF;

    SELECT COUNT(*)
      INTO v_duplicates
    FROM (
      SELECT mr.mdt_consultation_id
      FROM payment_order AS po
      INNER JOIN medical_report AS mr ON mr.id = po.report_id
      WHERE po.price_source = 2
        AND po.status IN (0, 1)
        AND mr.report_type = 2
        AND mr.mdt_consultation_id IS NOT NULL
      GROUP BY mr.mdt_consultation_id
      HAVING COUNT(*) > 1
    ) AS duplicated;

    IF v_duplicates > 0 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'V005 recovery: pre-migration duplicate active MDT orders';
    END IF;
  ELSE
    SELECT COUNT(*)
      INTO v_anomaly
    FROM payment_order AS po
    LEFT JOIN medical_report AS mr ON mr.id = po.report_id
    LEFT JOIN mdt_consultation AS mc ON mc.id = po.mdt_consultation_id
    WHERE
      po.price_source NOT IN (1, 2)
      OR (
        po.price_source = 1
        AND NOT (
          po.report_id IS NOT NULL
          AND po.mdt_consultation_id IS NULL
          AND mr.id IS NOT NULL
          AND mr.report_type = 1
        )
      )
      OR (
        po.price_source = 2
        AND NOT (
          (
            po.report_id IS NOT NULL
            AND po.mdt_consultation_id IS NULL
            AND mr.id IS NOT NULL
            AND mr.report_type = 2
            AND mr.mdt_consultation_id IS NOT NULL
          )
          OR (
            po.report_id IS NULL
            AND po.mdt_consultation_id IS NOT NULL
            AND mc.id IS NOT NULL
          )
          OR (
            po.report_id IS NOT NULL
            AND po.mdt_consultation_id IS NOT NULL
            AND mr.id IS NOT NULL
            AND mr.report_type = 2
            AND mr.mdt_consultation_id = po.mdt_consultation_id
          )
        )
      );

    IF v_anomaly > 0 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'V005 recovery: unresolved payment_order source anomalies';
    END IF;

    SELECT COUNT(*)
      INTO v_duplicates
    FROM (
      SELECT po.mdt_consultation_id
      FROM payment_order AS po
      WHERE po.mdt_consultation_id IS NOT NULL
        AND po.status IN (0, 1)
      GROUP BY po.mdt_consultation_id
      HAVING COUNT(*) > 1
    ) AS duplicated;

    IF v_duplicates > 0 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'V005 recovery: duplicate active MDT payment orders';
    END IF;
  END IF;

  -- ------------------------------------------------------------
  -- 阶段 2：执行字段变更与旧 MDT 订单回填
  -- ------------------------------------------------------------
  IF v_report_nullable = 'NO' THEN
    SET @v005_sql = 'ALTER TABLE `payment_order` MODIFY COLUMN `report_id` BIGINT UNSIGNED NULL DEFAULT NULL COMMENT ''AI report order required, MDT fee order empty''';
    PREPARE v005_stmt FROM @v005_sql;
    EXECUTE v005_stmt;
    DEALLOCATE PREPARE v005_stmt;
  END IF;

  IF v_has_mdt = 0 THEN
    SET @v005_sql = 'ALTER TABLE `payment_order` ADD COLUMN `mdt_consultation_id` BIGINT UNSIGNED NULL DEFAULT NULL COMMENT ''MDT fee order required, AI report order empty'' AFTER `report_id`';
    PREPARE v005_stmt FROM @v005_sql;
    EXECUTE v005_stmt;
    DEALLOCATE PREPARE v005_stmt;
  END IF;

  UPDATE `payment_order` AS po
  INNER JOIN `medical_report` AS mr ON mr.`id` = po.`report_id`
  SET
    po.`mdt_consultation_id` = mr.`mdt_consultation_id`,
    po.`report_id` = NULL
  WHERE po.`price_source` = 2
    AND po.`report_id` IS NOT NULL
    AND mr.`report_type` = 2
    AND mr.`mdt_consultation_id` IS NOT NULL;

  SELECT COUNT(*)
    INTO v_duplicates
  FROM (
    SELECT po.`mdt_consultation_id`
    FROM `payment_order` AS po
    WHERE po.`mdt_consultation_id` IS NOT NULL
      AND po.`status` IN (0, 1)
    GROUP BY po.`mdt_consultation_id`
    HAVING COUNT(*) > 1
  ) AS duplicated;

  IF v_duplicates > 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'V005 recovery: duplicate active MDT payment orders';
  END IF;

  -- ------------------------------------------------------------
  -- 阶段 3-6：只补建缺失对象
  -- ------------------------------------------------------------
  IF v_has_active = 0 THEN
    SET @v005_sql = 'ALTER TABLE `payment_order` ADD COLUMN `active_mdt_consultation_id` BIGINT UNSIGNED GENERATED ALWAYS AS (CASE WHEN `status` IN (0, 1) AND `mdt_consultation_id` IS NOT NULL THEN `mdt_consultation_id` ELSE NULL END) STORED COMMENT ''Active MDT fee order uniqueness helper''';
    PREPARE v005_stmt FROM @v005_sql;
    EXECUTE v005_stmt;
    DEALLOCATE PREPARE v005_stmt;
  END IF;

  IF v_has_unique = 0 THEN
    SET @v005_sql = 'ALTER TABLE `payment_order` ADD UNIQUE KEY `uk_payment_order_active_mdt` (`active_mdt_consultation_id`)';
    PREPARE v005_stmt FROM @v005_sql;
    EXECUTE v005_stmt;
    DEALLOCATE PREPARE v005_stmt;
  END IF;

  IF v_has_index = 0 THEN
    SET @v005_sql = 'ALTER TABLE `payment_order` ADD KEY `idx_payment_order_mdt_status` (`mdt_consultation_id`, `status`)';
    PREPARE v005_stmt FROM @v005_sql;
    EXECUTE v005_stmt;
    DEALLOCATE PREPARE v005_stmt;
  END IF;

  IF v_has_fk = 0 THEN
    SET @v005_sql = 'ALTER TABLE `payment_order` ADD CONSTRAINT `fk_payment_order_mdt_consultation` FOREIGN KEY (`mdt_consultation_id`) REFERENCES `mdt_consultation` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT';
    PREPARE v005_stmt FROM @v005_sql;
    EXECUTE v005_stmt;
    DEALLOCATE PREPARE v005_stmt;
  END IF;

  IF v_has_check = 0 THEN
    SET @v005_sql = 'ALTER TABLE `payment_order` ADD CONSTRAINT `chk_payment_order_source_link` CHECK ((`price_source` = 1 AND `report_id` IS NOT NULL AND `mdt_consultation_id` IS NULL) OR (`price_source` = 2 AND `report_id` IS NULL AND `mdt_consultation_id` IS NOT NULL))';
    PREPARE v005_stmt FROM @v005_sql;
    EXECUTE v005_stmt;
    DEALLOCATE PREPARE v005_stmt;
  END IF;

  SET @v005_sql = 'ALTER TABLE `payment_order` COMMENT = ''Payment orders: AI report orders use report_id; MDT fee orders use mdt_consultation_id; at most one active pending/paid order per source''';
  PREPARE v005_stmt FROM @v005_sql;
  EXECUTE v005_stmt;
  DEALLOCATE PREPARE v005_stmt;

  SELECT 'V005 recover completed; run V005_verify.sql' AS status;
END$$

DELIMITER ;

CALL `_medbuddy_v005_recover`();
DROP PROCEDURE IF EXISTS `_medbuddy_v005_recover`;
