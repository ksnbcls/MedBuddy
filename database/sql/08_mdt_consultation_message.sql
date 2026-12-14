-- ============================================================
-- MedBuddy 数据库脚本
-- 模块：MDT 会诊沟通
-- 数据库：medbuddy
-- 目标版本：MySQL 8.0.16
-- 文件：database/sql/08_mdt_consultation_message.sql
--
-- 前置条件：
--   1. 已执行 01_account_permission.sql；
--   2. 已执行 02_organization_department.sql；
--   3. 已执行 03_doctor_patient.sql；
--   4. 已执行 07_mdt_consultation.sql。
--
-- 说明：
--   1. 本脚本只创建 mdt_consultation_message 一张表。
--   2. 医生、患者、AI 主智能体、AI 专业智能体和系统消息统一存储。
--   3. AI 公开消息必须经过医生审核；AI 内部消息不向患者展示。
--   4. 文件实体、附件关联不在本模块处理，留给后续文件管理模块。
--   5. 本脚本不插入任何演示数据。
--   6. 后端必须校验：
--      - 医生发送消息时，doctor_id 属于当前会诊的有效参与医生；
--      - 患者发送消息时，patient_id 等于当前会诊的 patient_id；
--      - AI 消息只允许由后端可信服务生成；
--      - 患者只能查询 visibility_type=1 的消息；
--      - AI 公开消息只有 review_status=2 才允许展示给患者。
--      以上均涉及跨表或业务状态判断，不在 CHECK 约束中实现。
-- ============================================================

USE `medbuddy`;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `mdt_consultation_message` (
  `id`                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '会诊消息主键',
  `consultation_id`   BIGINT UNSIGNED NOT NULL COMMENT '关联 mdt_consultation.id',
  `sender_type`       TINYINT UNSIGNED NOT NULL COMMENT '发送者类型：1=医生，2=患者，3=AI 主智能体，4=AI 专业智能体，5=系统',
  `doctor_id`         BIGINT UNSIGNED NULL COMMENT '医生 ID；sender_type=1 时必填，后端需校验其为当前会诊有效参与医生',
  `patient_id`        BIGINT UNSIGNED NULL COMMENT '患者 ID；sender_type=2 时必填，后端需校验其与会诊患者一致',
  `agent_name`        VARCHAR(100)    NULL COMMENT 'AI 智能体名称；sender_type=3/4 时必填且去除首尾空格后不能为空',
  `message_category`  TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '消息分类：1=普通交流，2=患者补充资料',
  `visibility_type`   TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '可见范围：1=公开消息，2=内部消息',
  `review_status`     TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '审核状态：0=无需审核，1=待审核，2=已通过，3=已驳回；AI 公开消息创建时必须显式写 1',
  `content_type`      TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '内容类型：1=文本，2=图片，3=文件，4=系统消息',
  `content`           TEXT            NULL COMMENT '消息内容；图片/文件不在本表存二进制',
  `sequence_no`       INT UNSIGNED    NOT NULL COMMENT '同一会诊内的消息序号，从 1 开始',
  `created_at`        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '消息创建时间',

  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_mdt_message_consultation_sequence`
    (`consultation_id`, `sequence_no`),
  KEY `idx_mdt_message_consultation_visibility`
    (`consultation_id`, `visibility_type`, `review_status`),
  KEY `idx_mdt_message_doctor_id`
    (`doctor_id`),
  KEY `idx_mdt_message_patient_id`
    (`patient_id`),

  CONSTRAINT `chk_mdt_message_sender_type`
    CHECK (`sender_type` IN (1, 2, 3, 4, 5)),
  CONSTRAINT `chk_mdt_message_category`
    CHECK (`message_category` IN (1, 2)),
  CONSTRAINT `chk_mdt_message_visibility`
    CHECK (`visibility_type` IN (1, 2)),
  CONSTRAINT `chk_mdt_message_review_status`
    CHECK (`review_status` IN (0, 1, 2, 3)),
  CONSTRAINT `chk_mdt_message_content_type`
    CHECK (`content_type` IN (1, 2, 3, 4)),
  CONSTRAINT `chk_mdt_message_sequence_no`
    CHECK (`sequence_no` >= 1),

  -- 医生消息必须有 doctor_id；患者消息必须有 patient_id；
  -- AI 和系统消息两者均为空。
  CONSTRAINT `chk_mdt_message_sender_identity`
    CHECK (
      (`sender_type` = 1 AND `doctor_id` IS NOT NULL AND `patient_id` IS NULL)
      OR (`sender_type` = 2 AND `patient_id` IS NOT NULL AND `doctor_id` IS NULL)
      OR (`sender_type` IN (3, 4, 5) AND `doctor_id` IS NULL AND `patient_id` IS NULL)
    ),

  -- AI 消息必须填写智能体名称；其他发送者不填写。
  CONSTRAINT `chk_mdt_message_agent_name`
    CHECK (
      (`sender_type` IN (3, 4) AND `agent_name` IS NOT NULL AND TRIM(`agent_name`) <> '')
      OR (`sender_type` IN (1, 2, 5) AND `agent_name` IS NULL)
    ),

  -- 患者补充资料只能由患者发送，且必须是公开消息。
  CONSTRAINT `chk_mdt_message_patient_supplement`
    CHECK (
      `message_category` = 1
      OR (`message_category` = 2 AND `sender_type` = 2 AND `visibility_type` = 1)
    ),

  -- 患者消息只能是公开消息。
  CONSTRAINT `chk_mdt_message_patient_visibility`
    CHECK (`sender_type` <> 2 OR `visibility_type` = 1),

  -- 系统发送者与系统消息类型必须一致。
  CONSTRAINT `chk_mdt_message_system_content`
    CHECK (
      (`sender_type` = 5 AND `content_type` = 4)
      OR (`sender_type` <> 5 AND `content_type` <> 4)
    ),

  -- AI 内部消息无需审核；AI 公开消息必须处于待审核/已通过/已驳回；
  -- 医生、患者、系统消息无需审核。
  CONSTRAINT `chk_mdt_message_review_combination`
    CHECK (
      (`sender_type` IN (3, 4) AND `visibility_type` = 2 AND `review_status` = 0)
      OR (`sender_type` IN (3, 4) AND `visibility_type` = 1 AND `review_status` IN (1, 2, 3))
      OR (`sender_type` IN (1, 2, 5) AND `review_status` = 0)
    ),

  CONSTRAINT `fk_mdt_message_consultation`
    FOREIGN KEY (`consultation_id`) REFERENCES `mdt_consultation` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_mdt_message_doctor`
    FOREIGN KEY (`doctor_id`) REFERENCES `doctor` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT,
  CONSTRAINT `fk_mdt_message_patient`
    FOREIGN KEY (`patient_id`) REFERENCES `patient` (`id`)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='MDT 会诊消息表；统一保存医生、患者、AI 与系统消息';
