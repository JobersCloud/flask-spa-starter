-- ============================================
-- Table: api_keys
-- API keys for external integrations
-- ============================================

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='api_keys' AND xtype='U')
BEGIN
    CREATE TABLE api_keys (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL,
        api_key VARCHAR(64) NOT NULL UNIQUE,
        nombre VARCHAR(100),
        activo BIT DEFAULT 1,
        fecha_creacion DATETIME DEFAULT GETDATE(),
        fecha_ultimo_uso DATETIME,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE INDEX idx_api_keys_key ON api_keys(api_key);
    CREATE INDEX idx_api_keys_user ON api_keys(user_id);

    PRINT 'Table api_keys created successfully';
END
ELSE
    PRINT 'Table api_keys already exists';
