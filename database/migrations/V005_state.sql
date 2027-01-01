-- ============================================================
-- MedBuddy V005 迁移状态检查（只读）
-- 数据库：当前 DATABASE()
-- 文件：database/migrations/V005_state.sql
--
-- 用途：
--   1. 在全新迁移前、迁移中断后或恢复后识别当前阶段；
--   2. CLEAN_PRE_V005：可以直接执行 V005_mdt_fee_payment.sql；
--   3. PARTIAL_V005：不要重跑主脚本，执行 V005_recover.sql；
--   4. COMPLETE_V005：主迁移和恢复均已完成；
--   5. COMPLETE_WITH_DATA_ERRORS：对象已齐，但旧数据异常，需先处理数据；
--   6. CLEAN_WITH_DATA_ERRORS：对象尚未迁移，但旧订单已存在来源异常；
--   7. DEFINITION_ERROR_V005：存在同名但类型、生成列、索引、外键或 CHECK 定义异常；
--   8. 本脚本只执行 SELECT/SET/PREPARE，不修改表结构或业务数据；
--   9. 不使用 USE medbuddy；默认要求当前 DATABASE() 等于 medbuddy，
--      可通过会话变量 @v005_expected_database 指定测试目标库。
-- ============================================================

SET NAMES utf8mb4;

SET @v005_expected_database := COALESCE(@v005_expected_database, 'medbuddy');

SELECT
  VERSION() AS mysql_version,
  DATABASE() AS current_database,
  @v005_expected_database AS expected_database;

SELECT
  'database_target' AS check_item,
  DATABASE() AS actual_value,
  @v005_expected_database AS expected_value,
  CASE WHEN BINARY DATABASE() = BINARY @v005_expected_database
       THEN 'PASS' ELSE 'FAIL' END AS result;

SET @v005_report_present := (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'report_id'
);
SET @v005_report_nullable := (
  SELECT is_nullable
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'report_id'
);
SET @v005_report_type_ok := (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'report_id'
    AND column_type = 'bigint(20) unsigned'
);
SET @v005_report_ok := (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'report_id'
    AND column_type = 'bigint(20) unsigned'
    AND is_nullable = 'YES'
);
SET @v005_has_mdt := (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'mdt_consultation_id'
);
SET @v005_has_active := (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'active_mdt_consultation_id'
);
SET @v005_has_unique := (
  SELECT COUNT(*)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND index_name = 'uk_payment_order_active_mdt'
);
SET @v005_has_index := (
  SELECT COUNT(*)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND index_name = 'idx_payment_order_mdt_status'
);
SET @v005_has_fk := (
  SELECT COUNT(*)
  FROM information_schema.table_constraints
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND constraint_name = 'fk_payment_order_mdt_consultation'
    AND constraint_type = 'FOREIGN KEY'
);
SET @v005_has_check := (
  SELECT COUNT(*)
  FROM information_schema.table_constraints
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND constraint_name = 'chk_payment_order_source_link'
    AND constraint_type = 'CHECK'
);
SET @v005_mdt_ok := (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'mdt_consultation_id'
    AND column_type = 'bigint(20) unsigned'
    AND is_nullable = 'YES'
);
SET @v005_active_ok := (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'payment_order'
    AND column_name = 'active_mdt_consultation_id'
    AND column_type = 'bigint(20) unsigned'
    AND extra = 'STORED GENERATED'
    AND generation_expression LIKE '%`status` in (0,1)%'
    AND generation_expression LIKE '%`mdt_consultation_id` is not null%'
    AND generation_expression LIKE '%then `mdt_consultation_id` else NULL%'
);
SET @v005_unique_ok := (
  SELECT COUNT(*)
  FROM (
    SELECT
      MAX(non_unique) AS non_unique,
      GROUP_CONCAT(column_name ORDER BY seq_in_index) AS columns
    FROM information_schema.statistics
    WHERE table_schema = DATABASE()
      AND table_name = 'payment_order'
      AND index_name = 'uk_payment_order_active_mdt'
    GROUP BY index_name
  ) AS indexes
  WHERE non_unique = 0
    AND columns = 'active_mdt_consultation_id'
);
SET @v005_index_ok := (
  SELECT COUNT(*)
  FROM (
    SELECT
      MAX(non_unique) AS non_unique,
      GROUP_CONCAT(column_name ORDER BY seq_in_index) AS columns
    FROM information_schema.statistics
    WHERE table_schema = DATABASE()
      AND table_name = 'payment_order'
      AND index_name = 'idx_payment_order_mdt_status'
    GROUP BY index_name
  ) AS indexes
  WHERE non_unique = 1
    AND columns = 'mdt_consultation_id,status'
);
SET @v005_fk_ok := (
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
  FROM information_schema.key_column_usage AS k
  INNER JOIN information_schema.referential_constraints AS r
    ON r.constraint_schema = k.constraint_schema
   AND r.constraint_name = k.constraint_name
   AND r.table_name = k.table_name
  WHERE k.table_schema = DATABASE()
    AND k.table_name = 'payment_order'
    AND k.constraint_name = 'fk_payment_order_mdt_consultation'
);
SET @v005_check_ok := (
  SELECT COUNT(*)
  FROM information_schema.check_constraints AS cc
  INNER JOIN information_schema.table_constraints AS tc
    ON tc.constraint_schema = cc.constraint_schema
   AND tc.constraint_name = cc.constraint_name
  WHERE tc.table_schema = DATABASE()
    AND tc.table_name = 'payment_order'
    AND tc.constraint_name = 'chk_payment_order_source_link'
    AND tc.constraint_type = 'CHECK'
    AND cc.check_clause LIKE '%`price_source` = 1%'
    AND cc.check_clause LIKE '%`report_id` is not null%'
    AND cc.check_clause LIKE '%isnull(`mdt_consultation_id`)%'
    AND cc.check_clause LIKE '%`price_source` = 2%'
    AND cc.check_clause LIKE '%isnull(`report_id`)%'
    AND cc.check_clause LIKE '%`mdt_consultation_id` is not null%'
);
SET @v005_definition_error := (
  (@v005_report_present = 1 AND @v005_report_type_ok = 0)
  OR (@v005_has_mdt = 1 AND @v005_mdt_ok = 0)
  OR (@v005_has_active = 1 AND @v005_active_ok = 0)
  OR (@v005_has_unique > 0 AND @v005_unique_ok = 0)
  OR (@v005_has_index > 0 AND @v005_index_ok = 0)
  OR (@v005_has_fk > 0 AND @v005_fk_ok = 0)
  OR (@v005_has_check > 0 AND @v005_check_ok = 0)
);

SET @v005_pending_backfill := NULL;
SET @v005_backfilled := NULL;
SET @v005_invalid_data := NULL;
SET @v005_ai_source_mdt := NULL;
SET @v005_active_duplicates := NULL;

-- 迁移前也能识别旧数据异常；不依赖 mdt_consultation_id 列。
SET @v005_pre_anomaly := (
  SELECT COUNT(*)
  FROM payment_order AS po
  LEFT JOIN medical_report AS mr ON mr.id = po.report_id
  WHERE po.price_source NOT IN (1, 2)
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
    )
);
SET @v005_pre_ai_source_mdt := (
  SELECT COUNT(*)
  FROM payment_order AS po
  INNER JOIN medical_report AS mr ON mr.id = po.report_id
  WHERE po.price_source = 1
    AND mr.report_type = 2
);
SET @v005_pre_duplicates := (
  SELECT COUNT(*)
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
  ) AS duplicated
);

SET @v005_data_sql := IF(
  @v005_has_mdt = 1,
  'SELECT
     COALESCE(SUM(po.price_source = 2 AND po.report_id IS NOT NULL
         AND po.mdt_consultation_id IS NULL
         AND mr.id IS NOT NULL AND mr.report_type = 2
         AND mr.mdt_consultation_id IS NOT NULL), 0),
     COALESCE(SUM(po.price_source = 2 AND po.report_id IS NULL
         AND po.mdt_consultation_id IS NOT NULL AND mc.id IS NOT NULL), 0),
     COALESCE(SUM(
       po.price_source NOT IN (1, 2)
       OR (
         po.price_source = 1 AND NOT (
           po.report_id IS NOT NULL AND po.mdt_consultation_id IS NULL
           AND mr.id IS NOT NULL AND mr.report_type = 1
         )
       )
       OR (
         po.price_source = 2 AND NOT (
           (
             po.report_id IS NOT NULL AND po.mdt_consultation_id IS NULL
             AND mr.id IS NOT NULL AND mr.report_type = 2
             AND mr.mdt_consultation_id IS NOT NULL
           )
           OR (
             po.report_id IS NULL AND po.mdt_consultation_id IS NOT NULL
             AND mc.id IS NOT NULL
           )
           OR (
             po.report_id IS NOT NULL AND po.mdt_consultation_id IS NOT NULL
             AND mr.id IS NOT NULL AND mr.report_type = 2
             AND mr.mdt_consultation_id = po.mdt_consultation_id
           )
         )
       )
     ), 0),
     COALESCE(SUM(po.price_source = 1 AND mr.report_type = 2), 0),
     (
       SELECT COUNT(*)
       FROM (
         SELECT po2.mdt_consultation_id
         FROM payment_order AS po2
         WHERE po2.mdt_consultation_id IS NOT NULL
           AND po2.status IN (0, 1)
         GROUP BY po2.mdt_consultation_id
         HAVING COUNT(*) > 1
       ) AS duplicated
     )
   INTO @v005_pending_backfill, @v005_backfilled, @v005_invalid_data,
        @v005_ai_source_mdt, @v005_active_duplicates
   FROM payment_order AS po
   LEFT JOIN medical_report AS mr ON mr.id = po.report_id
   LEFT JOIN mdt_consultation AS mc ON mc.id = po.mdt_consultation_id',
  'SELECT NULL, NULL, NULL, NULL, NULL
   INTO @v005_pending_backfill, @v005_backfilled, @v005_invalid_data,
        @v005_ai_source_mdt, @v005_active_duplicates'
);

PREPARE v005_state_data FROM @v005_data_sql;
EXECUTE v005_state_data;
DEALLOCATE PREPARE v005_state_data;

SET @v005_invalid_data := IF(
  @v005_has_mdt = 0,
  @v005_pre_anomaly,
  @v005_invalid_data
);
SET @v005_ai_source_mdt := IF(
  @v005_has_mdt = 0,
  @v005_pre_ai_source_mdt,
  @v005_ai_source_mdt
);
SET @v005_active_duplicates := IF(
  @v005_has_mdt = 0,
  @v005_pre_duplicates,
  @v005_active_duplicates
);

SELECT
  'phase_1_columns' AS phase,
  CASE
    WHEN @v005_report_present = 0
      OR (@v005_report_present = 1 AND @v005_report_type_ok = 0)
      OR (@v005_has_mdt = 1 AND @v005_mdt_ok = 0)
      THEN 'FAIL'
    WHEN @v005_report_ok = 1 AND @v005_mdt_ok = 1 THEN 'PASS'
    ELSE 'PENDING'
  END AS status
UNION ALL
SELECT
  'phase_2_backfill',
  CASE
    WHEN @v005_invalid_data > 0 THEN 'FAIL'
    WHEN @v005_has_mdt = 0 THEN 'PENDING'
    WHEN @v005_pending_backfill > 0 THEN 'PENDING'
    ELSE 'PASS'
  END
UNION ALL
SELECT
  'phase_3_generated_column',
  CASE
    WHEN @v005_has_active = 0 THEN 'PENDING'
    WHEN @v005_active_ok = 1 THEN 'PASS'
    ELSE 'FAIL'
  END
UNION ALL
SELECT
  'phase_4_indexes',
  CASE
    WHEN @v005_has_unique = 0 AND @v005_has_index = 0 THEN 'PENDING'
    WHEN (@v005_has_unique > 0 AND @v005_unique_ok = 0)
      OR (@v005_has_index > 0 AND @v005_index_ok = 0) THEN 'FAIL'
    WHEN @v005_unique_ok = 1 AND @v005_index_ok = 1 THEN 'PASS'
    ELSE 'PENDING'
  END
UNION ALL
SELECT
  'phase_5_foreign_key',
  CASE
    WHEN @v005_has_fk = 0 THEN 'PENDING'
    WHEN @v005_fk_ok = 1 THEN 'PASS'
    ELSE 'FAIL'
  END
UNION ALL
SELECT
  'phase_6_check',
  CASE
    WHEN @v005_has_check = 0 THEN 'PENDING'
    WHEN @v005_check_ok = 1 THEN 'PASS'
    ELSE 'FAIL'
  END
UNION ALL
SELECT
  'phase_7_data_integrity',
  CASE
    WHEN @v005_invalid_data > 0 THEN 'FAIL'
    WHEN @v005_active_duplicates > 0 THEN 'FAIL'
    WHEN @v005_has_mdt = 0 THEN 'PENDING'
    WHEN @v005_invalid_data = 0
     AND @v005_ai_source_mdt = 0
     AND @v005_active_duplicates = 0 THEN 'PASS'
    ELSE 'FAIL'
  END;

SELECT
  CASE
    WHEN @v005_definition_error = 1 THEN 'DEFINITION_ERROR_V005'
    WHEN @v005_report_nullable = 'NO'
     AND @v005_has_mdt = 0
     AND @v005_has_active = 0
     AND @v005_has_unique = 0
     AND @v005_has_index = 0
     AND @v005_has_fk = 0
     AND @v005_has_check = 0
     AND @v005_invalid_data = 0
     AND @v005_active_duplicates = 0
      THEN 'CLEAN_PRE_V005'
    WHEN @v005_report_nullable = 'NO'
     AND @v005_has_mdt = 0
     AND @v005_has_active = 0
     AND @v005_has_unique = 0
     AND @v005_has_index = 0
     AND @v005_has_fk = 0
     AND @v005_has_check = 0
      THEN 'CLEAN_WITH_DATA_ERRORS'
    WHEN @v005_report_ok = 1
     AND @v005_mdt_ok = 1
     AND @v005_active_ok = 1
     AND @v005_unique_ok = 1
     AND @v005_index_ok = 1
     AND @v005_fk_ok = 1
     AND @v005_check_ok = 1
     AND @v005_invalid_data = 0
     AND @v005_pending_backfill = 0
     AND @v005_ai_source_mdt = 0
     AND @v005_active_duplicates = 0
      THEN 'COMPLETE_V005'
    WHEN @v005_report_ok = 1
     AND @v005_mdt_ok = 1
     AND @v005_active_ok = 1
     AND @v005_unique_ok = 1
     AND @v005_index_ok = 1
     AND @v005_fk_ok = 1
     AND @v005_check_ok = 1
      THEN 'COMPLETE_WITH_DATA_ERRORS'
    ELSE 'PARTIAL_V005'
  END AS migration_state,
  @v005_definition_error AS definition_error,
  @v005_pending_backfill AS pending_backfill_rows,
  @v005_backfilled AS backfilled_rows,
  @v005_invalid_data AS invalid_data_rows,
  @v005_ai_source_mdt AS ai_price_on_mdt_report_rows,
  @v005_active_duplicates AS active_order_duplicate_groups;
