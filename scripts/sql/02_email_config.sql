-- ============================================
-- Table: email_config
-- SMTP email configurations
-- ============================================

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='email_config' AND xtype='U')
BEGIN
    CREATE TABLE email_config (
        id INT IDENTITY(1,1) PRIMARY KEY,
        nombre_configuracion VARCHAR(100) NOT NULL,
        smtp_server VARCHAR(200) NOT NULL,
        smtp_port INT NOT NULL DEFAULT 587,
        email_from VARCHAR(200) NOT NULL,
        email_password VARCHAR(200) NOT NULL,
        email_to VARCHAR(500),
        activo BIT DEFAULT 0,
        fecha_creacion DATETIME DEFAULT GETDATE(),
        fecha_modificacion DATETIME
    );

    PRINT 'Table email_config created successfully';
END
ELSE
    PRINT 'Table email_config already exists';
