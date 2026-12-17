-- PrivShare Local Database Schema (MySQL)
-- Aligned with Malaysian PDPA 2010/2024 & Circular No. 2/2025
-- Local-only execution (no external cloud sync)

CREATE DATABASE IF NOT EXISTS privshare_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE privshare_db;

-- 1. Users table (Data Custodian & System Administrator roles)
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('DATA_CUSTODIAN', 'SYSTEM_ADMINISTRATOR') NOT NULL DEFAULT 'DATA_CUSTODIAN',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Privacy policies table (configurable de-identification & risk thresholds)
CREATE TABLE IF NOT EXISTS privacy_policies (
    policy_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    policy_name VARCHAR(120) NOT NULL UNIQUE,
    pdpa_reference VARCHAR(100) NOT NULL DEFAULT 'PDPA Circular No. 2/2025',
    min_k_anonymity INT UNSIGNED NOT NULL DEFAULT 5,
    min_l_diversity INT UNSIGNED NOT NULL DEFAULT 2,
    quasi_identifiers_json JSON NOT NULL,
    sensitive_attributes_json JSON NOT NULL,
    masking_rules_json JSON NOT NULL,
    updated_by BIGINT UNSIGNED NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_policy_updated_by FOREIGN KEY (updated_by) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 3. Audit logs table (tamper-evident SHA-256 export & operation records; no raw PII stored)
CREATE TABLE IF NOT EXISTS audit_logs (
    audit_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    actor_user_id BIGINT UNSIGNED NULL,
    action_type VARCHAR(64) NOT NULL,
    dataset_label VARCHAR(160) NOT NULL,
    input_format ENUM('CSV', 'JSON') NOT NULL,
    row_count INT UNSIGNED NOT NULL DEFAULT 0,
    k_anonymity_score DECIMAL(8, 2) NULL,
    l_diversity_score DECIMAL(8, 2) NULL,
    linkage_risk_score DECIMAL(6, 4) NULL,
    export_sha256 CHAR(64) NOT NULL,
    prev_log_sha256 CHAR(64) NULL,
    entry_sha256 CHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_actor FOREIGN KEY (actor_user_id) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_audit_created_at (created_at),
    INDEX idx_audit_action (action_type)
) ENGINE=InnoDB;

-- 4. Mock leaked registry table (synthetic quasi-identifier lookup records for linkage simulation)
CREATE TABLE IF NOT EXISTS mock_leaked_registry (
    leak_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    source_label VARCHAR(120) NOT NULL,
    age_band VARCHAR(20) NOT NULL,
    gender VARCHAR(20) NOT NULL,
    postcode VARCHAR(10) NOT NULL,
    district VARCHAR(80) NULL,
    state_name VARCHAR(80) NULL,
    recorded_year SMALLINT UNSIGNED NULL,
    INDEX idx_leak_qi (age_band, gender, postcode)
) ENGINE=InnoDB;

-- Seed a default privacy policy if none exists
INSERT IGNORE INTO privacy_policies (
    policy_name,
    pdpa_reference,
    min_k_anonymity,
    min_l_diversity,
    quasi_identifiers_json,
    sensitive_attributes_json,
    masking_rules_json
) VALUES (
    'Default Healthcare De-Identification Policy',
    'PDPA Circular No. 2/2025',
    5,
    2,
    JSON_ARRAY('age_band', 'gender', 'postcode'),
    JSON_ARRAY('diagnosis', 'icd10_code', 'treatment_notes'),
    JSON_OBJECT(
        'nric', 'hash_or_redact',
        'patient_name', 'redact_entity',
        'phone', 'mask_partial',
        'email', 'mask_partial',
        'postcode', 'generalize_3digit_or_district',
        'clinical_notes', 'presidio_spacy_regex_redact'
    )
);
