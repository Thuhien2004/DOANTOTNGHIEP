-- Cơ sở dữ liệu vận hành của hệ thống phát hiện tin giả, nội dung độc hại và tư vấn người dùng
-- DBMS: Microsoft SQL Server (T-SQL), từ phiên bản 2016 trở lên. Khớp ERD (Hình 3.10.1) và các bảng đặc tả 3.10.2.1 - 3.10.2.10.
-- Thứ tự tạo bảng đã sắp theo phụ thuộc khóa ngoại.

IF DB_ID(N'TinGiaDB') IS NULL CREATE DATABASE TinGiaDB;
GO
USE TinGiaDB;
GO

-- Bỏ ghi chú khối dưới đây nếu muốn xóa và tạo lại toàn bộ bảng (mất dữ liệu).
/*
DROP TABLE IF EXISTS system_logs;
DROP TABLE IF EXISTS model_deployments;
DROP TABLE IF EXISTS rule_history;
DROP TABLE IF EXISTS rules;
DROP TABLE IF EXISTS contributions;
DROP TABLE IF EXISTS check_history;
DROP TABLE IF EXISTS model_versions;
DROP TABLE IF EXISTS dataset_versions;
DROP TABLE IF EXISTS sources;
DROP TABLE IF EXISTS users;
*/
GO

-- Tài khoản và phân quyền
CREATE TABLE users (
    user_id              INT IDENTITY(1,1) PRIMARY KEY,
    email                NVARCHAR(255) NOT NULL UNIQUE,
    password_hash        NVARCHAR(255) NOT NULL,
    role                 NVARCHAR(10) NOT NULL DEFAULT 'USER' CHECK (role IN ('USER', 'MODERATOR', 'ADMIN')),
    status               NVARCHAR(10) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'LOCKED')),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Nguồn đối chiếu (chỉ đọc)
CREATE TABLE sources (
    source_id            INT IDENTITY(1,1) PRIMARY KEY,
    name                 NVARCHAR(100) NOT NULL,
    endpoint_url         NVARCHAR(500) NOT NULL,
    status               NVARCHAR(10) NOT NULL DEFAULT 'ENABLED' CHECK (status IN ('ENABLED', 'DISABLED')),
    updated_at           DATETIME2(0) NOT NULL
);
GO

-- Phiên bản tập huấn luyện
CREATE TABLE dataset_versions (
    dataset_version_id   INT IDENTITY(1,1) PRIMARY KEY,
    version_code         NVARCHAR(30) NOT NULL UNIQUE,
    sample_count         INT NOT NULL,
    storage_path         NVARCHAR(500) NOT NULL,
    created_by           INT NOT NULL REFERENCES users(user_id),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Phiên bản mô hình
CREATE TABLE model_versions (
    model_version_id     INT IDENTITY(1,1) PRIMARY KEY,
    version_code         NVARCHAR(30) NOT NULL UNIQUE,
    dataset_version_id   INT NOT NULL REFERENCES dataset_versions(dataset_version_id),
    model_path           NVARCHAR(500) NOT NULL,
    evaluation           NVARCHAR(MAX) NOT NULL CONSTRAINT ck_model_versions_evaluation_json CHECK (ISJSON(evaluation) = 1),
    passed               BIT NOT NULL,
    status               NVARCHAR(10) NOT NULL DEFAULT 'CANDIDATE' CHECK (status IN ('CANDIDATE', 'ACTIVE', 'ARCHIVED')),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Lịch sử kiểm tra (chỉ người dùng đã đăng nhập)
CREATE TABLE check_history (
    history_id           INT IDENTITY(1,1) PRIMARY KEY,
    user_id              INT NOT NULL REFERENCES users(user_id),
    input_text           NVARCHAR(MAX) NOT NULL,
    risk_level           NVARCHAR(10) CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    content_type         NVARCHAR(10) NOT NULL CHECK (content_type IN ('FAKE_NEWS', 'TOXIC', 'BOTH', 'NONE')),
    result_status        NVARCHAR(10) NOT NULL CHECK (result_status IN ('COMPLETE', 'INCOMPLETE', 'UNASSESSED')),
    details              NVARCHAR(MAX) NOT NULL CONSTRAINT ck_check_history_details_json CHECK (ISJSON(details) = 1),
    model_version_id     INT NOT NULL REFERENCES model_versions(model_version_id),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT ck_history_risk_status CHECK ((risk_level IS NULL AND result_status = 'UNASSESSED') OR (risk_level IS NOT NULL AND result_status <> 'UNASSESSED'))
);
GO

-- Đóng góp của người dùng: báo cáo kết quả sai, mẫu dữ liệu mới, đề xuất luật mẫu
CREATE TABLE contributions (
    contribution_id      INT IDENTITY(1,1) PRIMARY KEY,
    user_id              INT NOT NULL REFERENCES users(user_id),
    type                 NVARCHAR(15) NOT NULL CHECK (type IN ('WRONG_RESULT', 'NEW_SAMPLE', 'RULE_PROPOSAL')),
    history_id           INT REFERENCES check_history(history_id),
    content              NVARCHAR(MAX) NOT NULL,
    suggested_label      NVARCHAR(20) NOT NULL,
    reason               NVARCHAR(MAX),
    status               NVARCHAR(10) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'REJECTED')),
    reviewer_id          INT REFERENCES users(user_id),
    reject_reason        NVARCHAR(MAX),
    dataset_version_id   INT REFERENCES dataset_versions(dataset_version_id),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME(),
    reviewed_at          DATETIME2(0),
    CONSTRAINT ck_contrib_history CHECK ((type = 'WRONG_RESULT' AND history_id IS NOT NULL) OR (type <> 'WRONG_RESULT' AND history_id IS NULL)),
    CONSTRAINT ck_contrib_review CHECK ((status = 'PENDING' AND reviewer_id IS NULL) OR (status <> 'PENDING' AND reviewer_id IS NOT NULL))
);
GO

-- Luật mẫu
CREATE TABLE rules (
    rule_id              INT IDENTITY(1,1) PRIMARY KEY,
    rule_code            NVARCHAR(20) NOT NULL UNIQUE,
    violation_type       NVARCHAR(10) NOT NULL CHECK (violation_type IN ('FAKE_NEWS', 'TOXIC')),
    match_type           NVARCHAR(10) NOT NULL CHECK (match_type IN ('PHRASE', 'PATTERN')),
    content              NVARCHAR(MAX) NOT NULL,
    min_risk             NVARCHAR(10) NOT NULL CHECK (min_risk IN ('MEDIUM', 'HIGH')),
    status               NVARCHAR(10) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'INACTIVE')),
    contribution_id      INT REFERENCES contributions(contribution_id),
    approved_by          INT NOT NULL REFERENCES users(user_id),
    updated_at           DATETIME2(0) NOT NULL
);
GO

-- Lịch sử thay đổi luật mẫu
CREATE TABLE rule_history (
    rule_log_id          INT IDENTITY(1,1) PRIMARY KEY,
    rule_id              INT NOT NULL REFERENCES rules(rule_id),
    action               NVARCHAR(12) NOT NULL CHECK (action IN ('CREATE', 'UPDATE', 'DEACTIVATE', 'REACTIVATE')),
    before_data          NVARCHAR(MAX) CONSTRAINT ck_rule_history_before_data_json CHECK (ISJSON(before_data) = 1),
    after_data           NVARCHAR(MAX) NOT NULL CONSTRAINT ck_rule_history_after_data_json CHECK (ISJSON(after_data) = 1),
    actor_id             INT NOT NULL REFERENCES users(user_id),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Lịch sử triển khai và hoàn tác mô hình
CREATE TABLE model_deployments (
    deployment_id        INT IDENTITY(1,1) PRIMARY KEY,
    model_version_id     INT NOT NULL REFERENCES model_versions(model_version_id),
    action               NVARCHAR(10) NOT NULL CHECK (action IN ('DEPLOY', 'ROLLBACK')),
    actor_id             INT NOT NULL REFERENCES users(user_id),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Nhật ký hệ thống
CREATE TABLE system_logs (
    log_id               INT IDENTITY(1,1) PRIMARY KEY,
    actor_id             INT REFERENCES users(user_id),
    action               NVARCHAR(50) NOT NULL,
    target               NVARCHAR(100),
    detail               NVARCHAR(MAX),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Chỉ mục
CREATE UNIQUE INDEX ux_model_versions_active ON model_versions (status) WHERE status = 'ACTIVE';  -- chỉ một phiên bản đang chạy
CREATE INDEX ix_check_history_user ON check_history (user_id, created_at DESC);
CREATE INDEX ix_check_history_model ON check_history (model_version_id);
CREATE INDEX ix_contributions_user ON contributions (user_id);
CREATE INDEX ix_contributions_status ON contributions (status, type);
CREATE INDEX ix_contributions_unused ON contributions (dataset_version_id) WHERE status = 'ACCEPTED';
CREATE INDEX ix_rules_active ON rules (status, violation_type);
CREATE INDEX ix_rule_history_rule ON rule_history (rule_id, created_at);
CREATE INDEX ix_model_deployments_model ON model_deployments (model_version_id, created_at);
CREATE INDEX ix_system_logs_time ON system_logs (created_at);
GO
