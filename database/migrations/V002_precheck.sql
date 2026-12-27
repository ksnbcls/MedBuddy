-- ============================================================
-- MedBuddy 数据库迁移前只读预检查
-- 版本：V002 前置检查
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/migrations/V002_precheck.sql
--
-- 说明：
--   1. 本脚本只执行 SELECT，不修改任何对象或数据；
--   2. 应在备份后、执行 V002_business_workflow.sql 之前运行；
--   3. 预期当前为 25 张业务表，V001 已执行；
--   4. 预期新表、新字段均不存在；
--   5. 预期被修改的 4 张表当前没有业务数据；
--   6. 任一项不满足时，不要执行 V002。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

-- ============================================================
-- 1. 数据库版本
-- ============================================================

SELECT
  VERSION() AS mysql_version,
  DATABASE() AS current_database;

-- ============================================================
-- 2. 当前表数量与目标表名称
-- ============================================================

SELECT
  'current_table_count' AS check_item,
  COUNT(*) AS actual_value,
  25 AS expected_value,
  CASE WHEN COUNT(*) = 25 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_type = 'BASE TABLE';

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

SELECT
  expected.table_name AS missing_existing_table
FROM (
  SELECT 'account' AS table_name UNION ALL
  SELECT 'role' UNION ALL
  SELECT 'permission' UNION ALL
  SELECT 'account_role' UNION ALL
  SELECT 'role_permission' UNION ALL
  SELECT 'organization' UNION ALL
  SELECT 'department' UNION ALL
  SELECT 'patient' UNION ALL
  SELECT 'doctor' UNION ALL
  SELECT 'doctor_affiliation' UNION ALL
  SELECT 'patient_health_profile' UNION ALL
  SELECT 'patient_case' UNION ALL
  SELECT 'doctor_patient_relation' UNION ALL
  SELECT 'ai_consultation' UNION ALL
  SELECT 'ai_consultation_message' UNION ALL
  SELECT 'mdt_consultation' UNION ALL
  SELECT 'mdt_consultation_doctor' UNION ALL
  SELECT 'mdt_stage_summary' UNION ALL
  SELECT 'mdt_final_opinion' UNION ALL
  SELECT 'mdt_consultation_message' UNION ALL
  SELECT 'medical_report' UNION ALL
  SELECT 'file_resource' UNION ALL
  SELECT 'message_notification' UNION ALL
  SELECT 'audit_log' UNION ALL
  SELECT 'system_setting'
) AS expected
LEFT JOIN information_schema.tables AS actual
  ON actual.table_schema = 'medbuddy'
 AND actual.table_type = 'BASE TABLE'
 AND actual.table_name = expected.table_name
WHERE actual.table_name IS NULL
ORDER BY expected.table_name;

-- 预期 0 行。

-- ============================================================
-- 3. 新表必须尚不存在
-- ============================================================

SELECT
  'new_tables_absent' AS check_item,
  COUNT(*) AS actual_value,
  0 AS expected_value,
  CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_name IN ('report_review_task', 'payment_order');

SELECT
  table_name AS unexpected_existing_new_table
FROM information_schema.tables
WHERE table_schema = 'medbuddy'
  AND table_name IN ('report_review_task', 'payment_order')
ORDER BY table_name;

-- 预期 0 行。

-- ============================================================
-- 4. 17 个新字段必须尚不存在
-- ============================================================

SELECT
  expected.table_name,
  expected.column_name AS unexpected_existing_column
FROM (
  SELECT 'mdt_consultation' AS table_name, 'fee_type' AS column_name UNION ALL
  SELECT 'mdt_consultation', 'fee_amount' UNION ALL
  SELECT 'mdt_consultation', 'fee_confirmed_amount' UNION ALL
  SELECT 'mdt_consultation', 'fee_confirmed_at' UNION ALL
  SELECT 'mdt_consultation', 'fee_revision' UNION ALL
  SELECT 'mdt_consultation', 'invite_message' UNION ALL
  SELECT 'mdt_consultation', 'chief_complaint' UNION ALL
  SELECT 'mdt_consultation', 'patient_decline_reason' UNION ALL
  SELECT 'mdt_consultation', 'collaboration_status' UNION ALL
  SELECT 'mdt_consultation', 'ai_step' UNION ALL
  SELECT 'mdt_consultation', 'ai_round' UNION ALL
  SELECT 'mdt_consultation_doctor', 'decline_reason' UNION ALL
  SELECT 'mdt_consultation_message', 'content_origin' UNION ALL
  SELECT 'mdt_consultation_message', 'raw_content' UNION ALL
  SELECT 'mdt_consultation_message', 'occurred_at' UNION ALL
  SELECT 'medical_report', 'preferred_reviewer_doctor_id' UNION ALL
  SELECT 'medical_report', 'recommended_department_id'
) AS expected
LEFT JOIN information_schema.columns AS actual
  ON actual.table_schema = 'medbuddy'
 AND actual.table_name = expected.table_name
 AND actual.column_name = expected.column_name
WHERE actual.column_name IS NOT NULL
ORDER BY expected.table_name, expected.column_name;

-- 预期 0 行。

-- ============================================================
-- 5. V001 前置对象检查
-- ============================================================

SELECT
  'v001_columns' AS check_item,
  (
    SELECT COUNT(*)
    FROM information_schema.columns
    WHERE table_schema = 'medbuddy'
      AND (
        (table_name = 'doctor' AND column_name = 'specialties')
        OR (table_name = 'mdt_consultation' AND column_name = 'stage')
        OR (table_name = 'mdt_consultation' AND column_name = 'archived_at')
        OR (table_name = 'mdt_consultation' AND column_name = 'archived_by')
        OR (table_name = 'mdt_consultation' AND column_name = 'archived_version')
        OR (table_name = 'medical_report' AND column_name = 'review_started_at')
        OR (table_name = 'medical_report' AND column_name = 'version')
      )
  ) AS actual_value,
  7 AS expected_value,
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.columns
      WHERE table_schema = 'medbuddy'
        AND (
          (table_name = 'doctor' AND column_name = 'specialties')
          OR (table_name = 'mdt_consultation' AND column_name = 'stage')
          OR (table_name = 'mdt_consultation' AND column_name = 'archived_at')
          OR (table_name = 'mdt_consultation' AND column_name = 'archived_by')
          OR (table_name = 'mdt_consultation' AND column_name = 'archived_version')
          OR (table_name = 'medical_report' AND column_name = 'review_started_at')
          OR (table_name = 'medical_report' AND column_name = 'version')
        )
    ) = 7
    THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

SELECT
  'v001_tables' AS check_item,
  (
    SELECT COUNT(*)
    FROM information_schema.tables
    WHERE table_schema = 'medbuddy'
      AND table_type = 'BASE TABLE'
      AND table_name IN ('mdt_stage_summary', 'mdt_final_opinion', 'system_setting')
  ) AS actual_value,
  3 AS expected_value,
  CASE
    WHEN (
      SELECT COUNT(*)
      FROM information_schema.tables
      WHERE table_schema = 'medbuddy'
        AND table_type = 'BASE TABLE'
        AND table_name IN ('mdt_stage_summary', 'mdt_final_opinion', 'system_setting')
    ) = 3
    THEN 'PASS'
    ELSE 'FAIL'
  END AS result;

-- ============================================================
-- 6. 被修改的 4 张表当前业务数据检查
-- ============================================================

SELECT 'mdt_consultation' AS table_name, COUNT(*) AS row_count FROM `mdt_consultation`
UNION ALL
SELECT 'mdt_consultation_doctor', COUNT(*) FROM `mdt_consultation_doctor`
UNION ALL
SELECT 'mdt_consultation_message', COUNT(*) FROM `mdt_consultation_message`
UNION ALL
SELECT 'medical_report', COUNT(*) FROM `medical_report`;

-- 按当前前提，以上 4 张表均应为 0 行。
-- 本脚本只读，不修改任何数据。
