-- PrivShare Local Database Schema (MySQL)
-- Aligned with Malaysian PDPA 2010/2024 & Circular No. 2/2025
-- Note: Raw patient PII is processed in volatile RAM only and never stored here.
-- Note: Mock_Auxiliary_Dataset (D4) is kept as a static CSV reference file.

CREATE DATABASE IF NOT EXISTS privshare_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE privshare_db;

-- 1. Users table (authorized hospital staff accounts & RBAC)
CREATE TABLE IF NOT EXISTS Users (
    user_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    department VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('custodian', 'admin') NOT NULL DEFAULT 'custodian',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Datasets table (file metadata only; zero raw patient records)
CREATE TABLE IF NOT EXISTS Datasets (
    dataset_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(20) NOT NULL,
    record_count INT UNSIGNED NOT NULL DEFAULT 0,
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    uploaded_by INT UNSIGNED NULL,
    CONSTRAINT fk_datasets_uploaded_by
        FOREIGN KEY (uploaded_by) REFERENCES Users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 3. Anonymization_Policies table (privacy thresholds & ε-DP budget)
CREATE TABLE IF NOT EXISTS Anonymization_Policies (
    policy_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    dataset_id INT UNSIGNED NOT NULL,
    k_value INT UNSIGNED NOT NULL DEFAULT 5,
    l_value INT UNSIGNED NOT NULL DEFAULT 2,
    epsilon_value DECIMAL(5, 2) NOT NULL,
    generalization_rules JSON NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_policies_dataset
        FOREIGN KEY (dataset_id) REFERENCES Datasets(dataset_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 4. Risk_Assessments table (re-identification risk & DP utility evaluation)
CREATE TABLE IF NOT EXISTS Risk_Assessments (
    assessment_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    policy_id INT UNSIGNED NOT NULL,
    reid_risk_pctg DECIMAL(5, 2) NOT NULL,
    linkage_match_rate DECIMAL(5, 2) NOT NULL,
    dp_utility_note VARCHAR(255) NULL,
    status ENUM('green', 'yellow', 'red') NOT NULL,
    assessed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_assessments_policy
        FOREIGN KEY (policy_id) REFERENCES Anonymization_Policies(policy_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 5. Audit_Logs table (tamper-evident hash-chained export logs for PDPA audits)
CREATE TABLE IF NOT EXISTS Audit_Logs (
    log_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NULL,
    dataset_id INT UNSIGNED NOT NULL,
    assessment_id INT UNSIGNED NOT NULL,
    recipient_name VARCHAR(150) NOT NULL,
    sha256_checksum CHAR(64) NOT NULL,
    override_reason TEXT NULL,
    exported_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    prev_log_sha256 CHAR(64) NULL,
    entry_sha256 CHAR(64) NOT NULL,
    CONSTRAINT fk_audit_user
        FOREIGN KEY (user_id) REFERENCES Users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_audit_dataset
        FOREIGN KEY (dataset_id) REFERENCES Datasets(dataset_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_audit_assessment
        FOREIGN KEY (assessment_id) REFERENCES Risk_Assessments(assessment_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_audit_exported_at (exported_at)
) ENGINE=InnoDB;