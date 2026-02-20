-- ============================================
-- Table: users
-- Core user table with roles
-- ============================================

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='users' AND xtype='U')
BEGIN
    CREATE TABLE users (
        id INT IDENTITY(1,1) PRIMARY KEY,
        username VARCHAR(100) NOT NULL UNIQUE,
        password_hash VARCHAR(256) NOT NULL,
        email VARCHAR(200),
        full_name VARCHAR(200),
        pais VARCHAR(10),
        rol VARCHAR(20) DEFAULT 'usuario',
        active BIT DEFAULT 1,
        email_verificado BIT DEFAULT 0,
        token_verificacion VARCHAR(256),
        token_expiracion DATETIME,
        debe_cambiar_password BIT DEFAULT 0,
        fecha_ultimo_cambio_password DATETIME,
        created_at DATETIME DEFAULT GETDATE(),
        updated_at DATETIME DEFAULT GETDATE()
    );

    CREATE INDEX idx_users_username ON users(username);
    CREATE INDEX idx_users_email ON users(email);
    CREATE INDEX idx_users_active ON users(active);

    PRINT 'Table users created successfully';
END
ELSE
    PRINT 'Table users already exists';
