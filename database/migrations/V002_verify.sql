-- ============================================================
-- MedBuddy 数据库迁移后验证
-- 版本：V002 验证
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V002_verify.sql
--
-- 说明：
--   1. 本脚本只执行 SELECT，不修改任何对象或数据；
--   2. 应在执行 V002_business_workflow.sql 后立即运行；
--   3. 预期结果：27 张表、2 张新表、17 个新增字段；
--   4. 所有 result 列应为 PASS；明细查询中不应出现 MISSING/MISMATCH；
--   5. 若出现 FAIL 或缺失项，请根据明细定位后再处理。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ============================================================
-- 1. 表数量与新旧表检查
-- ============================================================

SELECT
  'table_count_27' AS check_item,
  COUNT(*) AS actual_value,
  27 AS expected_value,
  CASE WHEN COUNT(*) = 27 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE';

SELECT
  'new_tables_count' AS check_item,
  COUNT(*) AS actual_value,
  2 AS expected_value,
  CASE WHEN COUNT(*) = 2 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE'
  AND table_name IN ('report_review_task', 'payment_order');

SELECT
  table_name,
  engine,
  table_collation,
  table_comment
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE'
  AND table_name IN ('report_review_task', 'payment_order')
ORDER BY table_name;

SELECT
  'new_tables_innodb_utf8mb4' AS check_item,
  COUNT(*) AS actual_value,
  2 AS expected_value,
  CASE
    WHEN COUNT(*) = 2
      AND SUM(engine = 'InnoDB') = 2
      AND SUM(table_collation = 'utf8mb4_unicode_ci') = 2
    THEN 'PASS'
    ELSE 'FAIL'
  END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE'
  AND table_name IN ('report_review_task', 'payment_order');

SELECT
  'existing_25_tables' AS check_item,
  COUNT(*) AS actual_value,
  25 AS expected_value,
  CASE WHEN COUNT(*) = 25 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE'
  AND table_name IN (
    'account',
    'role',
    'permission',
    'account_role',
    'role_permission',
    'organization',
    'department',
    'patient',
    'doctor',
    'doctor_affiliation',
    'patient_health_profile',
    'patient_case',
    'doctor_patient_relation',
    'ai_consultation',
    'ai_consultation_message',
    'mdt_consultation',
    'mdt_consultation_doctor',
    'mdt_stage_summary',
    'mdt_final_opinion',
    'mdt_consultation_message',
    'medical_report',
    'file_resource',
    'message_notification',
    'audit_log',
    'system_setting'
  );

-- ============================================================
-- 2. 17 个新增字段：类型、默认值、可空性
-- ============================================================

SELECT
  expected.table_name,
  expected.column_name,
  expected.expected_type,
  actual.column_type AS actual_type,
  expected.expected_nullable,
  actual.is_nullable AS actual_nullable,
  expected.expected_default,
  actual.column_default AS actual_default,
  actual.extra,
  CASE
    WHEN actual.column_name IS NULL THEN 'MISSING'
    WHEN actual.column_type <> expected.expected_type THEN 'TYPE_MISMATCH'
    WHEN actual.is_nullable <> expected.expected_nullable THEN 'NULLABILITY_MISMATCH'
    ELSE 'OK'
  END AS type_null_result,
  CASE
    WHEN actual.column_name IS NULL THEN 'MISSING'
    WHEN expected.expected_default IS NULL THEN
      CASE WHEN actual.column_default IS NULL THEN 'OK' ELSE 'DEFAULT_MISMATCH' END
    WHEN expected.expected_default = 'CURRENT_TIMESTAMP' THEN
      CASE
        WHEN UPPER(COALESCE(actual.column_default, '')) LIKE 'CURRENT_TIMESTAMP%'
          THEN 'OK'
        ELSE 'DEFAULT_MISMATCH'
      END
    ELSE
      CASE
        WHEN actual.column_default = expected.expected_default THEN 'OK'
        ELSE 'DEFAULT_MISMATCH'
      END
  END AS default_result
FROM (
  SELECT 'mdt_consultation' AS table_name, 'fee_type' AS column_name,
         'tinyint unsigned' AS expected_type, 'NO' AS expected_nullable,
         '0' AS expected_default
  UNION ALL
  SELECT 'mdt_consultation', 'fee_amount',
         'decimal(10,2)', 'NO', '0.00'
  UNION ALL
  SELECT 'mdt_consultation', 'fee_confirmed_amount',
         'decimal(10,2)', 'YES', NULL
  UNION ALL
  SELECT 'mdt_consultation', 'fee_confirmed_at',
         'datetime', 'YES', NULL
  UNION ALL
  SELECT 'mdt_consultation', 'fee_revision',
         'int unsigned', 'NO', '0'
  UNION ALL
  SELECT 'mdt_consultation', 'invite_message',
         'varchar(500)', 'YES', NULL
  UNION ALL
  SELECT 'mdt_consultation', 'chief_complaint',
         'text', 'YES', NULL
  UNION ALL
  SELECT 'mdt_consultation', 'patient_decline_reason',
         'varchar(500)', 'YES', NULL
  UNION ALL
  SELECT 'mdt_consultation', 'collaboration_status',
         'tinyint unsigned', 'NO', '0'
  UNION ALL
  SELECT 'mdt_consultation', 'ai_step',
         'tinyint unsigned', 'NO', '0'
  UNION ALL
  SELECT 'mdt_consultation', 'ai_round',
         'int unsigned', 'NO', '0'
  UNION ALL
  SELECT 'mdt_consultation_doctor', 'decline_reason',
         'varchar(500)', 'YES', NULL
  UNION ALL
  SELECT 'mdt_consultation_message', 'content_origin',
         'tinyint unsigned', 'NO', '1'
  UNION ALL
  SELECT 'mdt_consultation_message', 'raw_content',
         'text', 'YES', NULL
  UNION ALL
  SELECT 'mdt_consultation_message', 'occurred_at',
         'datetime', 'NO', 'CURRENT_TIMESTAMP'
  UNION ALL
  SELECT 'medical_report', 'preferred_reviewer_doctor_id',
         'bigint unsigned', 'YES', NULL
  UNION ALL
  SELECT 'medical_report', 'recommended_department_id',
         'bigint unsigned', 'YES', NULL
) AS expected
LEFT JOIN information_schema.columns AS actual
  ON actual.table_schema = 'medbuddy'
 AND actual.table_name = expected.table_name
 AND actual.column_name = expected.column_name
ORDER BY expected.table_name, expected.column_name;

SELECT
  'new_columns_count' AS check_item,
  COUNT(*) AS actual_value,
  17 AS expected_value,
  CASE WHEN COUNT(*) = 17 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.columns
WHERE table_schema = 'medbuddy'
  AND (
    (table_name = 'mdt_consultation' AND column_name IN (
      'fee_type', 'fee_amount', 'fee_confirmed_amount', 'fee_confirmed_at',
      'fee_revision', 'invite_message', 'chief_complaint',
      'patient_decline_reason', 'collaboration_status', 'ai_step', 'ai_round'
    ))
    OR
    (table_name = 'mdt_consultation_doctor' AND column_name IN ('decline_reason'))
    OR
    (table_name = 'mdt_consultation_message' AND column_name IN (
      'content_origin', 'raw_content', 'occurred_at'
    ))
    OR
    (table_name = 'medical_report' AND column_name IN (
      'preferred_reviewer_doctor_id', 'recommended_department_id'
    ))
  );

-- ============================================================
-- 3. 新表字段与字段数量
-- ============================================================

SELECT
  table_name,
  COUNT(*) AS actual_column_count,
  CASE
    WHEN table_name = 'report_review_task' THEN 11
    WHEN table_name = 'payment_order' THEN 15
    ELSE NULL
  END AS expected_column_count,
  CASE
    WHEN (table_name = 'report_review_task' AND COUNT(*) = 11)
      OR (table_name = 'payment_order' AND COUNT(*) = 15)
      THEN 'PASS'
    ELSE 'FAIL'
  END AS result
FROM information_schema.columns
WHERE table_schema = 'medbuddy'
  AND table_name IN ('report_review_task', 'payment_order')
GROUP BY table_name
ORDER BY table_name;

SELECT
  table_name,
  column_name,
  column_type,
  is_nullable,
  column_default,
  extra,
  generation_expression
FROM information_schema.columns
WHERE table_schema = 'medbuddy'
  AND table_name IN ('report_review_task', 'payment_order')
ORDER BY table_name, ordinal_position;

-- ============================================================
-- 4. 外键检查
-- ============================================================

SELECT
  expected.constraint_name,
  expected.table_name,
  expected.column_name,
  expected.referenced_table_name,
  expected.referenced_column_name,
  actual.referenced_table_name AS actual_referenced_table,
  actual.referenced_column_name AS actual_referenced_column,
  rule_info.delete_rule,
  rule_info.update_rule,
  CASE
    WHEN actual.constraint_name IS NULL THEN 'MISSING'
    WHEN actual.referenced_table_name <> expected.referenced_table_name THEN 'TABLE_MISMATCH'
    WHEN actual.referenced_column_name <> expected.referenced_column_name THEN 'COLUMN_MISMATCH'
    WHEN COALESCE(rule_info.delete_rule, '') <> 'RESTRICT' THEN 'DELETE_RULE_MISMATCH'
    WHEN COALESCE(rule_info.update_rule, '') <> 'RESTRICT' THEN 'UPDATE_RULE_MISMATCH'
    ELSE 'OK'
  END AS result
FROM (
  SELECT 'fk_report_review_task_report' AS constraint_name,
         'report_review_task' AS table_name,
         'report_id' AS column_name,
         'medical_report' AS referenced_table_name,
         'id' AS referenced_column_name
  UNION ALL
  SELECT 'fk_report_review_task_doctor',
         'report_review_task',
         'doctor_id',
         'doctor',
         'id'
  UNION ALL
  SELECT 'fk_payment_order_report',
         'payment_order',
         'report_id',
         'medical_report',
         'id'
  UNION ALL
  SELECT 'fk_medical_report_preferred_reviewer',
         'medical_report',
         'preferred_reviewer_doctor_id',
         'doctor',
         'id'
  UNION ALL
  SELECT 'fk_medical_report_recommended_department',
         'medical_report',
         'recommended_department_id',
         'department',
         'id'
) AS expected
LEFT JOIN information_schema.key_column_usage AS actual
  ON actual.constraint_schema = 'medbuddy'
 AND actual.constraint_name = expected.constraint_name
 AND actual.table_name = expected.table_name
 AND actual.column_name = expected.column_name
LEFT JOIN information_schema.referential_constraints AS rule_info
  ON rule_info.constraint_schema = actual.constraint_schema
 AND rule_info.constraint_name = actual.constraint_name
ORDER BY expected.constraint_name;

SELECT
  'foreign_keys_count' AS check_item,
  COUNT(DISTINCT constraint_name) AS actual_value,
  5 AS expected_value,
  CASE WHEN COUNT(DISTINCT constraint_name) = 5 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.referential_constraints
WHERE constraint_schema = 'medbuddy'
  AND constraint_name IN (
    'fk_report_review_task_report',
    'fk_report_review_task_doctor',
    'fk_payment_order_report',
    'fk_medical_report_preferred_reviewer',
    'fk_medical_report_recommended_department'
  );

-- ============================================================
-- 5. CHECK 约束检查
-- ============================================================

SELECT
  expected.table_name,
  expected.constraint_name,
  CASE WHEN actual.constraint_name IS NULL THEN 'MISSING' ELSE 'OK' END AS result
FROM (
  SELECT 'mdt_consultation' AS table_name, 'chk_mdt_consultation_fee_type_amount' AS constraint_name
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_fee_confirmed'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_fee_revision'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_patient_decline'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_collaboration_status'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_ai_step'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_ai_round'
  UNION ALL
  SELECT 'mdt_consultation_doctor', 'chk_mdt_doctor_decline_reason'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_content_origin'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_content_origin_raw'
  UNION ALL
  SELECT 'report_review_task', 'chk_report_review_task_status'
  UNION ALL
  SELECT 'report_review_task', 'chk_report_review_task_outcome'
  UNION ALL
  SELECT 'report_review_task', 'chk_report_review_task_times'
  UNION ALL
  SELECT 'report_review_task', 'chk_report_review_task_time_order'
  UNION ALL
  SELECT 'payment_order', 'chk_payment_order_status'
  UNION ALL
  SELECT 'payment_order', 'chk_payment_order_amount'
  UNION ALL
  SELECT 'payment_order', 'chk_payment_order_price_source'
  UNION ALL
  SELECT 'payment_order', 'chk_payment_order_times'
  UNION ALL
  SELECT 'payment_order', 'chk_payment_order_time_order'
) AS expected
LEFT JOIN information_schema.table_constraints AS actual
  ON actual.constraint_schema = 'medbuddy'
 AND actual.table_name = expected.table_name
 AND actual.constraint_name = expected.constraint_name
 AND actual.constraint_type = 'CHECK'
ORDER BY expected.table_name, expected.constraint_name;

SELECT
  expected.table_name,
  expected.constraint_name,
  CASE WHEN actual.constraint_name IS NULL THEN 'MISSING' ELSE 'OK' END AS result
FROM (
  SELECT 'mdt_consultation' AS table_name, 'chk_mdt_consultation_status' AS constraint_name
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_patient_participation'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_stage'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_time'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_archive_fields'
  UNION ALL
  SELECT 'mdt_consultation', 'chk_mdt_consultation_archive_state'
  UNION ALL
  SELECT 'mdt_consultation_doctor', 'chk_mdt_doctor_role_type'
  UNION ALL
  SELECT 'mdt_consultation_doctor', 'chk_mdt_doctor_participation'
  UNION ALL
  SELECT 'mdt_consultation_doctor', 'chk_mdt_doctor_role_participation'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_sender_type'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_category'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_visibility'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_review_status'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_content_type'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_sequence_no'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_sender_identity'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_agent_name'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_patient_supplement'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_patient_visibility'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_system_content'
  UNION ALL
  SELECT 'mdt_consultation_message', 'chk_mdt_message_review_combination'
  UNION ALL
  SELECT 'medical_report', 'chk_medical_report_type'
  UNION ALL
  SELECT 'medical_report', 'chk_medical_report_source'
  UNION ALL
  SELECT 'medical_report', 'chk_medical_report_review_status'
  UNION ALL
  SELECT 'medical_report', 'chk_medical_report_version'
  UNION ALL
  SELECT 'medical_report', 'chk_medical_report_review_fields'
  UNION ALL
  SELECT 'medical_report', 'chk_medical_report_review_time'
  UNION ALL
  SELECT 'medical_report', 'chk_medical_report_publish_time'
) AS expected
LEFT JOIN information_schema.table_constraints AS actual
  ON actual.constraint_schema = 'medbuddy'
 AND actual.table_name = expected.table_name
 AND actual.constraint_name = expected.constraint_name
 AND actual.constraint_type = 'CHECK'
WHERE actual.constraint_name IS NULL
ORDER BY expected.table_name, expected.constraint_name;

-- 原有 CHECK 应保留；预期以上查询返回 0 行。

SELECT
  expected.table_name,
  expected.expected_count,
  COUNT(actual.constraint_name) AS actual_count,
  CASE
    WHEN COUNT(actual.constraint_name) = expected.expected_count THEN 'PASS'
    ELSE 'FAIL'
  END AS result
FROM (
  SELECT 'mdt_consultation' AS table_name, 13 AS expected_count
  UNION ALL
  SELECT 'mdt_consultation_doctor', 4
  UNION ALL
  SELECT 'mdt_consultation_message', 14
  UNION ALL
  SELECT 'medical_report', 7
  UNION ALL
  SELECT 'report_review_task', 4
  UNION ALL
  SELECT 'payment_order', 5
) AS expected
LEFT JOIN information_schema.table_constraints AS actual
  ON actual.table_schema = 'medbuddy'
 AND actual.table_name = expected.table_name
 AND actual.constraint_type = 'CHECK'
GROUP BY expected.table_name, expected.expected_count
ORDER BY expected.table_name;

-- 说明：mdt_consultation 13 = 原有 6 + V002 新增 7；
--       mdt_consultation_doctor 4 = 原有 3 + V002 新增 1；
--       mdt_consultation_message 14 = 原有 12 + V002 新增 2；
--       medical_report 7 = 原有 7 + V002 新增 0；
--       report_review_task 4 = V002 新增 4；
--       payment_order 5 = V002 新增 5。

-- ============================================================
-- 6. 生成列检查
-- ============================================================

SELECT
  table_name,
  column_name,
  column_type,
  extra,
  generation_expression,
  CASE
    WHEN generation_expression IS NOT NULL AND generation_expression <> '' THEN 'PASS'
    ELSE 'FAIL'
  END AS result
FROM information_schema.columns
WHERE table_schema = 'medbuddy'
  AND table_name IN ('report_review_task', 'payment_order')
  AND column_name = 'active_report_id'
ORDER BY table_name;

SELECT
  'generated_columns_count' AS check_item,
  COUNT(*) AS actual_value,
  2 AS expected_value,
  CASE WHEN COUNT(*) = 2 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.columns
WHERE table_schema = 'medbuddy'
  AND table_name IN ('report_review_task', 'payment_order')
  AND column_name = 'active_report_id'
  AND generation_expression IS NOT NULL
  AND generation_expression <> '';

-- ============================================================
-- 7. 唯一索引检查
-- ============================================================

SELECT
  expected.table_name,
  expected.index_name,
  expected.expected_columns,
  actual_columns.index_columns AS actual_index_columns,
  CASE
    WHEN actual_columns.index_columns IS NULL THEN 'MISSING'
    WHEN actual_columns.index_columns <> expected.expected_columns THEN 'COLUMN_MISMATCH'
    ELSE 'OK'
  END AS result
FROM (
  SELECT 'report_review_task' AS table_name,
         'uk_report_review_task_active_report' AS index_name,
         'active_report_id' AS expected_columns
  UNION ALL
  SELECT 'payment_order', 'uk_payment_order_no', 'order_no'
  UNION ALL
  SELECT 'payment_order', 'uk_payment_order_active_report', 'active_report_id'
  UNION ALL
  SELECT 'payment_order', 'uk_payment_order_trade_no', 'payment_trade_no'
) AS expected
LEFT JOIN (
  SELECT table_name, index_name,
         GROUP_CONCAT(column_name ORDER BY seq_in_index SEPARATOR ',') AS index_columns
  FROM information_schema.statistics
  WHERE table_schema = 'medbuddy'
    AND non_unique = 0
  GROUP BY table_name, index_name
) AS actual_columns
  ON actual_columns.table_name = expected.table_name
 AND actual_columns.index_name = expected.index_name
ORDER BY expected.table_name, expected.index_name;

SELECT
  'new_unique_indexes_count' AS check_item,
  COUNT(DISTINCT table_name, index_name) AS actual_value,
  4 AS expected_value,
  CASE WHEN COUNT(DISTINCT table_name, index_name) = 4 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.statistics
WHERE table_schema = 'medbuddy'
  AND non_unique = 0
  AND (
    (table_name = 'report_review_task' AND index_name = 'uk_report_review_task_active_report')
    OR (table_name = 'payment_order' AND index_name = 'uk_payment_order_no')
    OR (table_name = 'payment_order' AND index_name = 'uk_payment_order_active_report')
    OR (table_name = 'payment_order' AND index_name = 'uk_payment_order_trade_no')
  );

-- ============================================================
-- 8. 新表全部索引明细
-- ============================================================

SELECT
  table_name,
  index_name,
  non_unique,
  GROUP_CONCAT(column_name ORDER BY seq_in_index SEPARATOR ',') AS index_columns
FROM information_schema.statistics
WHERE table_schema = 'medbuddy'
  AND table_name IN ('report_review_task', 'payment_order')
GROUP BY table_name, index_name, non_unique
ORDER BY table_name, index_name;

-- ============================================================
-- V002 验证结束
-- ============================================================
