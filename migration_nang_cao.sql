-- Bổ sung cho các tính năng nâng cao: chia sẻ kết quả, bảo mật tài khoản, uy tín tên miền, khóa API.
-- Chỉ THÊM bảng mới, không sửa bảng cũ; chạy lại nhiều lần an toàn. Chạy trên TinGiaDB (và TinGiaDB_Test khi kiểm thử).
USE TinGiaDB;
GO

-- Bảo mật tài khoản: phiên bản token (đăng xuất mọi thiết bị) và xác thực email. Không có dòng = phiên bản 0, đã xác thực.
IF OBJECT_ID('user_security') IS NULL
CREATE TABLE user_security (
    user_id              INT PRIMARY KEY REFERENCES users(user_id),
    token_version        INT NOT NULL DEFAULT 0,
    email_verified       BIT NOT NULL DEFAULT 1
);
GO

-- Mã dùng một lần cho quên mật khẩu và xác thực email (chỉ lưu giá trị băm của mã)
IF OBJECT_ID('auth_tokens') IS NULL
CREATE TABLE auth_tokens (
    token_id             INT IDENTITY(1,1) PRIMARY KEY,
    user_id              INT NOT NULL REFERENCES users(user_id),
    purpose              NVARCHAR(10) NOT NULL CHECK (purpose IN ('RESET', 'VERIFY')),
    token_hash           NVARCHAR(64) NOT NULL UNIQUE,
    expires_at           DATETIME2(0) NOT NULL,
    used_at              DATETIME2(0),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Liên kết chia sẻ kết quả (chỉ đọc, có thể ẩn văn bản gốc, có thể thu hồi)
IF OBJECT_ID('shared_results') IS NULL
CREATE TABLE shared_results (
    share_id             INT IDENTITY(1,1) PRIMARY KEY,
    token                NVARCHAR(64) NOT NULL UNIQUE,
    history_id           INT NOT NULL REFERENCES check_history(history_id),
    hide_text            BIT NOT NULL DEFAULT 1,
    revoked              BIT NOT NULL DEFAULT 0,
    created_by           INT NOT NULL REFERENCES users(user_id),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Uy tín tên miền do quản trị viên quản lý
IF OBJECT_ID('domain_reputation') IS NULL
CREATE TABLE domain_reputation (
    domain_id            INT IDENTITY(1,1) PRIMARY KEY,
    domain               NVARCHAR(255) NOT NULL UNIQUE,
    rating               NVARCHAR(10) NOT NULL CHECK (rating IN ('TRUSTED', 'WARNED')),
    note                 NVARCHAR(500),
    updated_by           INT REFERENCES users(user_id),
    updated_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Khóa API cho đơn vị bên thứ ba (chỉ lưu giá trị băm của khóa)
IF OBJECT_ID('api_keys') IS NULL
CREATE TABLE api_keys (
    key_id               INT IDENTITY(1,1) PRIMARY KEY,
    user_id              INT NOT NULL REFERENCES users(user_id),
    name                 NVARCHAR(100) NOT NULL,
    prefix               NVARCHAR(12) NOT NULL,
    key_hash             NVARCHAR(64) NOT NULL UNIQUE,
    daily_quota          INT NOT NULL DEFAULT 1000,
    status               NVARCHAR(10) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'REVOKED')),
    created_at           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME(),
    last_used_at         DATETIME2(0)
);
GO

IF OBJECT_ID('api_key_usage') IS NULL
CREATE TABLE api_key_usage (
    key_id               INT NOT NULL REFERENCES api_keys(key_id),
    usage_date           DATE NOT NULL,
    request_count        INT NOT NULL DEFAULT 0,
    PRIMARY KEY (key_id, usage_date)
);
GO
