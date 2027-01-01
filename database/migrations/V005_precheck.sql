-- ============================================================
-- MedBuddy 数据库迁移前只读预检查
-- 版本：V005 前置检查
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V005_precheck.sql
--
-- 说明：
--   1. 本脚本只执行 SELECT，不修改任何对象或数据；
--   2. 应在备份后、执行 V005_mdt_fee_payment.sql 之前运行；
--   3. 预期当前为 29 张表；
--   4. 预期 payment_order.report_id 仍为 NOT NULL，MDT 归属字段与相关对象均不存在；
--   5. 任一项不满足时，不要执行 V005；
--   6. 若 V005_state.sql 显示 PARTIAL_V005，请改用 V005_recover.sql；
--   7. 脚本中的 table_schema 使用 DATABASE()，不会固定检查 medbuddy。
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

SELECT
  'table_count_29' AS check_item,
  COUNT(*) AS actual_value,
  29 AS expected_value,
  CASE WHEN COUNT(*) = 29 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = DATABASE()
  AND table_type = 'BASE TABLE';

SELECT
  'report_id_not_null' AS check_item,
  is_nullable AS actual_value,
  'NO' AS expected_value,
  CASE WHEN is_nullable = 'NO' THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND column_name = 'report_id';

SELECT
  'new_columns_absent' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND column_name IN ('mdt_consultation_id', 'active_mdt_consultation_id');

SELECT
  table_name,
  column_name
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND column_name IN ('mdt_consultation_id', 'active_mdt_consultation_id')
ORDER BY column_name;

-- 预期 0 行。

SELECT
  'new_indexes_absent' AS check_item,
  COUNT(DISTINCT index_name) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(DISTINCT index_name) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.statistics
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND index_name IN (
    'uk_payment_order_active_mdt',
    'idx_payment_order_mdt_status'
  );

SELECT
  'new_constraints_absent' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.table_constraints
WHERE table_schema = DATABASE()
  AND table_name = 'payment_order'
  AND constraint_name IN (
    'fk_payment_order_mdt_consultation',
    'chk_payment_order_source_link'
  );

-- 旧数据异常：price_source=1 表示 AI 报告价，不应关联 MDT 报告。
-- 该异常不能自动回填，必须先人工确认订单来源。
-- 预期 0 行。
SELECT
  po.id,
  po.order_no,
  po.price_source,
  po.report_id,
  mr.report_type,
  mr.mdt_consultation_id
FROM payment_order AS po
INNER JOIN medical_report AS mr ON mr.id = po.report_id
WHERE po.price_source = 1
  AND mr.report_type = 2
ORDER BY po.id;

-- MDT 报告旧的支付订单必须先具备可回填的会诊来源。
-- 预期 0 行。
SELECT
  po.id,
  po.order_no,
  po.price_source,
  po.report_id,
  mr.report_type,
  mr.mdt_consultation_id
FROM payment_order AS po
LEFT JOIN medical_report AS mr ON mr.id = po.report_id
WHERE po.price_source = 2
  AND (
    po.report_id IS NULL
    OR mr.id IS NULL
    OR mr.report_type <> 2
    OR mr.mdt_consultation_id IS NULL
  )
ORDER BY po.id;

-- 回填后同一 MDT 会诊最多只能有一个 pending/paid 订单。
-- 预期 0 行。
SELECT
  mr.mdt_consultation_id,
  COUNT(*) AS active_order_count
FROM payment_order AS po
INNER JOIN medical_report AS mr ON mr.id = po.report_id
WHERE po.price_source = 2
  AND po.status IN (0, 1)
  AND mr.report_type = 2
GROUP BY mr.mdt_consultation_id
HAVING COUNT(*) > 1;

-- 供人工核对：预计 V005 会转换的 MDT 旧订单数量。
SELECT
  'legacy_mdt_order_count' AS check_item,
  COUNT(*) AS actual_value
FROM payment_order AS po
INNER JOIN medical_report AS mr ON mr.id = po.report_id
WHERE po.price_source = 2
  AND mr.report_type = 2
  AND mr.mdt_consultation_id IS NOT NULL;
