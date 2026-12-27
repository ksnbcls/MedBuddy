-- ============================================================
-- MedBuddy 数据库迁移后验证
-- 版本：V003 验证
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V003_verify.sql
--
-- 说明：
--   1. 本脚本只执行 SELECT，不修改任何对象或数据；
--   2. 应在执行 V003_ai_consultation_runtime.sql 后立即运行；
--   3. 预期 4 个新增字段、1 个唯一索引；
--   4. 所有 result 列应为 PASS；明细查询中不应出现 MISSING/MISMATCH。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

SELECT
  'table_count_27' AS check_item,
  COUNT(*) AS actual_value,
  27 AS expected_value,
  CASE WHEN COUNT(*) = 27 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE';

SELECT
  expected.table_name,
  expected.column_name,
  expected.expected_type,
  actual.column_type AS actual_type,
  expected.expected_nullable,
  actual.is_nullable AS actual_nullable,
  actual.column_default,
  CASE
    WHEN actual.column_name IS NULL THEN 'MISSING'
    WHEN actual.column_type <> expected.expected_type THEN 'TYPE_MISMATCH'
    WHEN actual.is_nullable <> expected.expected_nullable THEN 'NULLABILITY_MISMATCH'
    ELSE 'OK'
  END AS column_result
FROM (
  SELECT 'ai_consultation' AS table_name, 'state_json' AS column_name,
         'json' AS expected_type, 'YES' AS expected_nullable
  UNION ALL
  SELECT 'ai_consultation', 'skill_id', 'varchar(80)', 'YES'
  UNION ALL
  SELECT 'ai_consultation', 'risk_advice', 'text', 'YES'
  UNION ALL
  SELECT 'ai_consultation_message', 'client_message_id', 'varchar(36)', 'YES'
) AS expected
LEFT JOIN information_schema.columns AS actual
  ON actual.table_schema = 'medbuddy'
 AND actual.table_name = expected.table_name
 AND actual.column_name = expected.column_name
ORDER BY expected.table_name, expected.column_name;

-- 预期全部 OK，无 MISSING/MISMATCH。

SELECT
  'new_columns_count' AS check_item,
  COUNT(*) AS actual_value,
  4 AS expected_value,
  CASE WHEN COUNT(*) = 4 THEN 'PASS' ELSE 'FAIL' END AS result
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
  'unique_index_present' AS check_item,
  COUNT(DISTINCT index_name) AS actual_value,
  1 AS expected_value,
  CASE WHEN COUNT(DISTINCT index_name) = 1 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.statistics
WHERE table_schema = 'medbuddy'
  AND table_name = 'ai_consultation_message'
  AND index_name = 'uk_ai_message_client'
  AND non_unique = 0;

SELECT
  index_name,
  seq_in_index,
  column_name,
  non_unique
FROM information_schema.statistics
WHERE table_schema = 'medbuddy'
  AND table_name = 'ai_consultation_message'
  AND index_name = 'uk_ai_message_client'
ORDER BY seq_in_index;

-- 预期两行：(consultation_id, 1, 0)、(client_message_id, 2, 0)。

-- 可选业务完整性检查：唯一索引不允许出现重复患者幂等键。
SELECT
  consultation_id,
  client_message_id,
  COUNT(*) AS duplicate_count
FROM `ai_consultation_message`
WHERE client_message_id IS NOT NULL
GROUP BY consultation_id, client_message_id
HAVING COUNT(*) > 1;

-- 预期 0 行。
