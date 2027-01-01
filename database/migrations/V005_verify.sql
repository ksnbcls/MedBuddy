-- ============================================================
-- MedBuddy 数据库迁移后验证
-- 版本：V005 验证
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V005_verify.sql
--
-- 说明：
--   1. 本脚本只执行 SELECT，不修改任何对象或数据；
--   2. 应在执行 V005_mdt_fee_payment.sql 后立即运行；
--   3. 预期 29 张表，payment_order 新增 2 列并新增 1 个唯一索引、
--      1 个普通索引、1 个外键、1 个 CHECK；
--   4. 验证列类型、生成列表达式、索引列顺序、外键目标、CHECK 文本及旧 AI 约束；
--   5. 检查旧 MDT 订单回填完整性和 price_source=1 关联 MDT 报告异常；
--   6. 所有 result 列应为 PASS；明细查询中不应出现 MISSING/MISMATCH。
-- ============================================================

SET NAMES utf8mb4;

SET @v005_expected_database := COALESCE(@v005_expected_database, 'medbuddy');

SELECT
  'database_target' AS check_item,
  DATABASE() AS actual_value,
  @v005_expected_database AS expected_value,
  CASE WHEN BINARY DATABASE() = BINARY @v005_expected_database
       THEN 'PASS' ELSE 'FAIL' END AS result;

SELECT
  'table_count_29' AS check_item,
  COUNT(*) AS actual_value,
  29 AS expected_value,
  CASE WHEN COUNT(*) = 29 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = DATABASE()
  AND table_type = 'BASE TABLE';

SELECT
  expected.column_name,
  expected.expected_type,
  expected.expected_nullable,
  actual.column_type AS actual_type,
  actual.is_nullable AS actual_nullable,
  actual.extra,
  CASE
    WHEN actual.column_name IS NULL THEN 'MISSING'
    WHEN actual.column_type <> expected.expected_type THEN 'TYPE_MISMATCH'
    WHEN actual.is_nullable <> expected.expected_nullable THEN 'NULLABILITY_MISMATCH'
    ELSE 'OK'
  END AS column_result
FROM (
  SELECT 'mdt_consultation_id' AS column_name,
         'bigint(20) unsigned' AS expected_type,
         'YES' AS expected_nullable
  UNION ALL
  SELECT 'active_mdt_consultation_id',
         'bigint(20) unsigned',
         'YES'
  UNION ALL
  SELECT 'report_id',
         'bigint(20) unsigned',
         'YES'
) AS expected
LEFT JOIN information_schema.columns AS actual
  ON actual.table_schema = DATABASE()
 AND actual.table_name = 'payment_order'
 AND actual.column_name = expected.column_name
ORDER BY expected.column_name;

-- 预期 mdt_consultation_id、active_mdt_consultation_id、report_id 全部为 OK。

SELECT
  'generated_column_attribute' AS check_item,
  extra AS actual_value,
  'STORED GENERATED' AS expected_value,
  CASE WHEN extra = 'STORED GENERATED' THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND column_name = 'active_mdt_consultation_id';

SELECT
  'generated_column_definition' AS check_item,
  generation_expression AS actual_value,
  'status in (0,1) and mdt_consultation_id not null -> mdt_consultation_id else NULL' AS expected_value,
  CASE
    WHEN generation_expression LIKE '%`status` in (0,1)%'
     AND generation_expression LIKE '%`mdt_consultation_id` is not null%'
     AND generation_expression LIKE '%then `mdt_consultation_id` else NULL%'
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND column_name = 'active_mdt_consultation_id';

SELECT
  'report_id_nullable' AS check_item,
  is_nullable AS actual_value,
  'YES' AS expected_value,
  CASE WHEN is_nullable = 'YES' THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND column_name = 'report_id';

SELECT
  'unique_index_present' AS check_item,
  COUNT(DISTINCT index_name) AS actual_value,
  1 AS expected_value,
  CASE WHEN COUNT(DISTINCT index_name) = 1 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.statistics
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND index_name = 'uk_payment_order_active_mdt'
  AND non_unique = 0;

SELECT
  'normal_index_present' AS check_item,
  COUNT(DISTINCT index_name) AS actual_value,
  1 AS expected_value,
  CASE WHEN COUNT(DISTINCT index_name) = 1 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.statistics
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND index_name = 'idx_payment_order_mdt_status'
  AND non_unique = 1;

SELECT
  'foreign_key_present' AS check_item,
  COUNT(*) AS actual_value,
  1 AS expected_value,
  CASE WHEN COUNT(*) = 1 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.table_constraints
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND constraint_name = 'fk_payment_order_mdt_consultation'
  AND constraint_type = 'FOREIGN KEY';

SELECT
  'source_link_check_present' AS check_item,
  COUNT(*) AS actual_value,
  1 AS expected_value,
  CASE WHEN COUNT(*) = 1 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.table_constraints
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND constraint_name = 'chk_payment_order_source_link'
  AND constraint_type = 'CHECK';

SELECT
  'unique_index_definition' AS check_item,
  COALESCE((
    SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
    FROM information_schema.statistics
    WHERE table_schema = DATABASE()
      AND table_name = 'payment_order'
      AND index_name = 'uk_payment_order_active_mdt'
  ), 'MISSING') AS actual_value,
  'active_mdt_consultation_id' AS expected_value,
  CASE
    WHEN (
      SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
      FROM information_schema.statistics
      WHERE table_schema = DATABASE()
        AND table_name = 'payment_order'
        AND index_name = 'uk_payment_order_active_mdt'
    ) = 'active_mdt_consultation_id'
    AND (
      SELECT COUNT(*)
      FROM information_schema.statistics
      WHERE table_schema = DATABASE()
        AND table_name = 'payment_order'
        AND index_name = 'uk_payment_order_active_mdt'
        AND non_unique = 0
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'normal_index_definition' AS check_item,
  COALESCE((
    SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
    FROM information_schema.statistics
    WHERE table_schema = DATABASE()
      AND table_name = 'payment_order'
      AND index_name = 'idx_payment_order_mdt_status'
  ), 'MISSING') AS actual_value,
  'mdt_consultation_id,status' AS expected_value,
  CASE
    WHEN (
      SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
      FROM information_schema.statistics
      WHERE table_schema = DATABASE()
        AND table_name = 'payment_order'
        AND index_name = 'idx_payment_order_mdt_status'
    ) = 'mdt_consultation_id,status'
    AND (
      SELECT COUNT(*)
      FROM information_schema.statistics
      WHERE table_schema = DATABASE()
        AND table_name = 'payment_order'
        AND index_name = 'idx_payment_order_mdt_status'
        AND non_unique = 1
    ) = 2
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'foreign_key_definition' AS check_item,
  COALESCE((
    SELECT GROUP_CONCAT(
      CONCAT(k.column_name, '->', k.referenced_table_name, '(',
             k.referenced_column_name, ') update=', r.update_rule,
             ' delete=', r.delete_rule)
    )
    FROM information_schema.key_column_usage AS k
    INNER JOIN information_schema.referential_constraints AS r
      ON r.constraint_schema = k.constraint_schema
     AND r.constraint_name = k.constraint_name
     AND r.table_name = k.table_name
    WHERE k.table_schema = DATABASE()
      AND k.table_name = 'payment_order'
      AND k.constraint_name = 'fk_payment_order_mdt_consultation'
      AND k.referenced_table_name IS NOT NULL
  ), 'MISSING') AS actual_value,
  'mdt_consultation_id->mdt_consultation(id) update=RESTRICT delete=RESTRICT' AS expected_value,
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.key_column_usage AS k
      INNER JOIN information_schema.referential_constraints AS r
        ON r.constraint_schema = k.constraint_schema
       AND r.constraint_name = k.constraint_name
       AND r.table_name = k.table_name
      WHERE k.table_schema = DATABASE()
        AND k.table_name = 'payment_order'
        AND k.constraint_name = 'fk_payment_order_mdt_consultation'
        AND k.column_name = 'mdt_consultation_id'
        AND k.referenced_table_name = 'mdt_consultation'
        AND k.referenced_column_name = 'id'
        AND r.update_rule = 'RESTRICT'
        AND r.delete_rule = 'RESTRICT'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'source_link_check_definition' AS check_item,
  COALESCE((
    SELECT cc.check_clause
    FROM information_schema.check_constraints AS cc
    INNER JOIN information_schema.table_constraints AS tc
      ON tc.constraint_schema = cc.constraint_schema
     AND tc.constraint_name = cc.constraint_name
    WHERE tc.table_schema = DATABASE()
      AND tc.table_name = 'payment_order'
      AND tc.constraint_name = 'chk_payment_order_source_link'
      AND tc.constraint_type = 'CHECK'
  ), 'MISSING') AS actual_value,
  'price_source=1 requires report_id and no mdt_consultation_id AND price_source=2 requires mdt_consultation_id and no report_id' AS expected_value,
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.check_constraints AS cc
      INNER JOIN information_schema.table_constraints AS tc
        ON tc.constraint_schema = cc.constraint_schema
       AND tc.constraint_name = cc.constraint_name
      WHERE tc.table_schema = DATABASE()
        AND tc.table_name = 'payment_order'
        AND tc.constraint_name = 'chk_payment_order_source_link'
        AND cc.check_clause LIKE '%`price_source` = 1%'
        AND cc.check_clause LIKE '%`report_id` is not null%'
        AND cc.check_clause LIKE '%isnull(`mdt_consultation_id`)%'
        AND cc.check_clause LIKE '%`price_source` = 2%'
        AND cc.check_clause LIKE '%isnull(`report_id`)%'
        AND cc.check_clause LIKE '%`mdt_consultation_id` is not null%'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'old_ai_active_report_index' AS check_item,
  COALESCE((
    SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
    FROM information_schema.statistics
    WHERE table_schema = DATABASE()
      AND table_name = 'payment_order'
      AND index_name = 'uk_payment_order_active_report'
      AND non_unique = 0
  ), 'MISSING') AS actual_value,
  'active_report_id' AS expected_value,
  CASE
    WHEN (
      SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
      FROM information_schema.statistics
      WHERE table_schema = DATABASE()
        AND table_name = 'payment_order'
        AND index_name = 'uk_payment_order_active_report'
        AND non_unique = 0
    ) = 'active_report_id'
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'old_ai_report_foreign_key' AS check_item,
  COALESCE((
    SELECT GROUP_CONCAT(
      CONCAT(k.column_name, '->', k.referenced_table_name, '(',
             k.referenced_column_name, ') update=', r.update_rule,
             ' delete=', r.delete_rule)
    )
    FROM information_schema.key_column_usage AS k
    INNER JOIN information_schema.referential_constraints AS r
      ON r.constraint_schema = k.constraint_schema
     AND r.constraint_name = k.constraint_name
     AND r.table_name = k.table_name
    WHERE k.table_schema = DATABASE()
      AND k.table_name = 'payment_order'
      AND k.constraint_name = 'fk_payment_order_report'
      AND k.referenced_table_name IS NOT NULL
  ), 'MISSING') AS actual_value,
  'report_id->medical_report(id) update=RESTRICT delete=RESTRICT' AS expected_value,
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.key_column_usage AS k
      INNER JOIN information_schema.referential_constraints AS r
        ON r.constraint_schema = k.constraint_schema
       AND r.constraint_name = k.constraint_name
       AND r.table_name = k.table_name
      WHERE k.table_schema = DATABASE()
        AND k.table_name = 'payment_order'
        AND k.constraint_name = 'fk_payment_order_report'
        AND k.column_name = 'report_id'
        AND k.referenced_table_name = 'medical_report'
        AND k.referenced_column_name = 'id'
        AND r.update_rule = 'RESTRICT'
        AND r.delete_rule = 'RESTRICT'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'old_ai_generated_column_definition' AS check_item,
  generation_expression AS actual_value,
  'status in (0,1) -> report_id else NULL' AS expected_value,
  CASE
    WHEN generation_expression LIKE '%`status` in (0,1)%'
     AND generation_expression LIKE '%then `report_id` else NULL%'
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND column_name = 'active_report_id';

SELECT
  'old_check_payment_order_status' AS check_item,
  COALESCE((
    SELECT cc.check_clause
    FROM information_schema.check_constraints AS cc
    INNER JOIN information_schema.table_constraints AS tc
      ON tc.constraint_schema = cc.constraint_schema
     AND tc.constraint_name = cc.constraint_name
    WHERE tc.table_schema = DATABASE()
      AND tc.table_name = 'payment_order'
      AND tc.constraint_name = 'chk_payment_order_status'
      AND tc.constraint_type = 'CHECK'
  ), 'MISSING') AS actual_value,
  'status in (0,1,2,3)' AS expected_value,
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.check_constraints AS cc
      INNER JOIN information_schema.table_constraints AS tc
        ON tc.constraint_schema = cc.constraint_schema
       AND tc.constraint_name = cc.constraint_name
      WHERE tc.table_schema = DATABASE()
        AND tc.table_name = 'payment_order'
        AND tc.constraint_name = 'chk_payment_order_status'
        AND tc.constraint_type = 'CHECK'
        AND cc.check_clause LIKE '%`status` in (0,1,2,3)%'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result
UNION ALL
SELECT
  'old_check_payment_order_amount',
  COALESCE((
    SELECT cc.check_clause
    FROM information_schema.check_constraints AS cc
    INNER JOIN information_schema.table_constraints AS tc
      ON tc.constraint_schema = cc.constraint_schema
     AND tc.constraint_name = cc.constraint_name
    WHERE tc.table_schema = DATABASE()
      AND tc.table_name = 'payment_order'
      AND tc.constraint_name = 'chk_payment_order_amount'
      AND tc.constraint_type = 'CHECK'
  ), 'MISSING'),
  'amount > 0',
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.check_constraints AS cc
      INNER JOIN information_schema.table_constraints AS tc
        ON tc.constraint_schema = cc.constraint_schema
       AND tc.constraint_name = cc.constraint_name
      WHERE tc.table_schema = DATABASE()
        AND tc.table_name = 'payment_order'
        AND tc.constraint_name = 'chk_payment_order_amount'
        AND tc.constraint_type = 'CHECK'
        AND cc.check_clause LIKE '%`amount` > 0%'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END
UNION ALL
SELECT
  'old_check_payment_order_price_source',
  COALESCE((
    SELECT cc.check_clause
    FROM information_schema.check_constraints AS cc
    INNER JOIN information_schema.table_constraints AS tc
      ON tc.constraint_schema = cc.constraint_schema
     AND tc.constraint_name = cc.constraint_name
    WHERE tc.table_schema = DATABASE()
      AND tc.table_name = 'payment_order'
      AND tc.constraint_name = 'chk_payment_order_price_source'
      AND tc.constraint_type = 'CHECK'
  ), 'MISSING'),
  'price_source in (1,2)',
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.check_constraints AS cc
      INNER JOIN information_schema.table_constraints AS tc
        ON tc.constraint_schema = cc.constraint_schema
       AND tc.constraint_name = cc.constraint_name
      WHERE tc.table_schema = DATABASE()
        AND tc.table_name = 'payment_order'
        AND tc.constraint_name = 'chk_payment_order_price_source'
        AND tc.constraint_type = 'CHECK'
        AND cc.check_clause LIKE '%`price_source` in (1,2)%'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END
UNION ALL
SELECT
  'old_check_payment_order_times',
  COALESCE((
    SELECT cc.check_clause
    FROM information_schema.check_constraints AS cc
    INNER JOIN information_schema.table_constraints AS tc
      ON tc.constraint_schema = cc.constraint_schema
     AND tc.constraint_name = cc.constraint_name
    WHERE tc.table_schema = DATABASE()
      AND tc.table_name = 'payment_order'
      AND tc.constraint_name = 'chk_payment_order_times'
      AND tc.constraint_type = 'CHECK'
  ), 'MISSING'),
  'status 0-3 timestamp combinations',
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.check_constraints AS cc
      INNER JOIN information_schema.table_constraints AS tc
        ON tc.constraint_schema = cc.constraint_schema
       AND tc.constraint_name = cc.constraint_name
      WHERE tc.table_schema = DATABASE()
        AND tc.table_name = 'payment_order'
        AND tc.constraint_name = 'chk_payment_order_times'
        AND tc.constraint_type = 'CHECK'
        AND cc.check_clause LIKE '%`status` = 0%'
        AND cc.check_clause LIKE '%`status` = 1%'
        AND cc.check_clause LIKE '%`status` = 2%'
        AND cc.check_clause LIKE '%`status` = 3%'
        AND cc.check_clause LIKE '%`paid_at` is not null%'
        AND cc.check_clause LIKE '%isnull(`paid_at`)%'
        AND cc.check_clause LIKE '%`closed_at` is not null%'
        AND cc.check_clause LIKE '%isnull(`closed_at`)%'
        AND cc.check_clause LIKE '%`refunded_at` is not null%'
        AND cc.check_clause LIKE '%isnull(`refunded_at`)%'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END
UNION ALL
SELECT
  'old_check_payment_order_time_order',
  COALESCE((
    SELECT cc.check_clause
    FROM information_schema.check_constraints AS cc
    INNER JOIN information_schema.table_constraints AS tc
      ON tc.constraint_schema = cc.constraint_schema
     AND tc.constraint_name = cc.constraint_name
    WHERE tc.table_schema = DATABASE()
      AND tc.table_name = 'payment_order'
      AND tc.constraint_name = 'chk_payment_order_time_order'
      AND tc.constraint_type = 'CHECK'
  ), 'MISSING'),
  'paid_at <= refunded_at when both present',
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.check_constraints AS cc
      INNER JOIN information_schema.table_constraints AS tc
        ON tc.constraint_schema = cc.constraint_schema
       AND tc.constraint_name = cc.constraint_name
      WHERE tc.table_schema = DATABASE()
        AND tc.table_name = 'payment_order'
        AND tc.constraint_name = 'chk_payment_order_time_order'
        AND tc.constraint_type = 'CHECK'
        AND cc.check_clause LIKE '%isnull(`paid_at`)%'
        AND cc.check_clause LIKE '%isnull(`refunded_at`)%'
        AND cc.check_clause LIKE '%`paid_at` <= `refunded_at`%'
    ) = 1
      THEN 'PASS'
    ELSE 'FAIL'
  END;

SELECT
  'old_ai_payment_order_uniques' AS check_item,
  COALESCE((
    SELECT GROUP_CONCAT(index_name ORDER BY index_name)
    FROM (
      SELECT DISTINCT index_name
      FROM information_schema.statistics
      WHERE table_schema = DATABASE()
        AND table_name = 'payment_order'
        AND index_name IN (
          'uk_payment_order_no',
          'uk_payment_order_trade_no'
        )
        AND non_unique = 0
    ) AS unique_indexes
  ), 'MISSING') AS actual_value,
  'uk_payment_order_no,uk_payment_order_trade_no' AS expected_value,
  CASE
    WHEN (
      SELECT COUNT(DISTINCT index_name)
      FROM information_schema.statistics
      WHERE table_schema = DATABASE()
        AND table_name = 'payment_order'
        AND index_name IN (
          'uk_payment_order_no',
          'uk_payment_order_trade_no'
        )
        AND non_unique = 0
    ) = 2
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'invalid_source_link_rows' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM payment_order
WHERE
  (
    price_source = 1
    AND (report_id IS NULL OR mdt_consultation_id IS NOT NULL)
  )
  OR
  (
    price_source = 2
    AND (report_id IS NOT NULL OR mdt_consultation_id IS NULL)
  );

SELECT
  'ai_price_source_on_mdt_report' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM payment_order AS po
INNER JOIN medical_report AS mr ON mr.id = po.report_id
WHERE po.price_source = 1
  AND mr.report_type = 2;

SELECT
  'mdt_report_orders_remaining' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM payment_order
WHERE price_source = 2
  AND report_id IS NOT NULL;

SELECT
  'active_order_duplicates' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM (
  SELECT mdt_consultation_id
  FROM payment_order
  WHERE mdt_consultation_id IS NOT NULL
    AND status IN (0, 1)
  GROUP BY mdt_consultation_id
  HAVING COUNT(*) > 1
) AS duplicated;

SELECT
  index_name,
  seq_in_index,
  column_name,
  non_unique
FROM information_schema.statistics
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND index_name IN (
    'uk_payment_order_active_mdt',
    'idx_payment_order_mdt_status'
  )
ORDER BY index_name, seq_in_index;
