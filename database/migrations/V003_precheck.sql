-- ============================================================
-- MedBuddy 数据库迁移前只读预检查
-- 版本：V003 前置检查
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V003_precheck.sql
--
-- 说明：
--   1. 本脚本只执行 SELECT，不修改任何对象或数据；
--   2. 应在备份后、执行 V003_ai_consultation_runtime.sql 之前运行；
--   3. 预期当前为 27 张表；
--   4. 预期 4 个新增字段和 1 个唯一索引均不存在；
--   5. 任一项不满足时，不要执行 V003。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

SELECT
  VERSION() AS mysql_version,
  DATABASE() AS current_database;

SELECT
  'table_count_27' AS check_item,
  COUNT(*) AS actual_value,
  27 AS expected_value,
  CASE WHEN COUNT(*) = 27 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE';

SELECT
  'target_tables_present' AS check_item,
  COUNT(*) AS actual_value,
  2 AS expected_value,
  CASE WHEN COUNT(*) = 2 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE'
  AND table_name IN ('ai_consultation', 'ai_consultation_message');

SELECT
  expected.table_name AS missing_table
FROM (
  SELECT 'ai_consultation' AS table_name
  UNION ALL
  SELECT 'ai_consultation_message'
) AS expected
LEFT JOIN information_schema.tables AS actual
  ON actual.table_schema = 'medbuddy'
 AND actual.table_type = 'BASE TABLE'
 AND actual.table_name = expected.table_name
WHERE actual.table_name IS NULL
ORDER BY expected.table_name;

-- 预期 0 行。

SELECT
  'new_columns_absent' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.columns
WHERE table_schema = 'medbuddy'
  AND (
    (table_name = 'ai_consultation'
      AND column_name IN ('state_json', 'skill_id', 'risk_advice'))
    OR
    (table_name = 'ai_consultation_message'
      AND column_name = 'client_message_id')
  );

SELECT
  table_name,
  column_name
FROM information_schema.columns
WHERE table_schema = 'medbuddy'
  AND (
    (table_name = 'ai_consultation'
      AND column_name IN ('state_json', 'skill_id', 'risk_advice'))
    OR
    (table_name = 'ai_consultation_message'
      AND column_name = 'client_message_id')
  )
ORDER BY table_name, column_name;

-- 预期 0 行。

SELECT
  'new_unique_index_absent' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.statistics
WHERE table_schema = 'medbuddy'
  AND table_name = 'ai_consultation_message'
  AND index_name = 'uk_ai_message_client';

SELECT
  index_name,
  column_name,
  non_unique
FROM information_schema.statistics
WHERE table_schema = 'medbuddy'
  AND table_name = 'ai_consultation_message'
  AND index_name = 'uk_ai_message_client'
ORDER BY seq_in_index;

-- 预期 0 行。

-- 提示：V003 不对历史 ai_consultation 行回填 state_json、skill_id、
-- risk_advice；历史行保持 NULL，由应用按未恢复上下文处理。
