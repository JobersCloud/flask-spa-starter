-- ============================================
-- Table: audit_log
-- User action audit trail
-- ============================================

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='audit_log' AND xtype='U')
BEGIN
    CREATE TABLE audit_log (
        id INT IDENTITY(1,1) PRIMARY KEY,
        fecha DATETIME DEFAULT GETDATE(),
        user_id INT,
        username VARCHAR(100),
        accion VARCHAR(50) NOT NULL,
        recurso VARCHAR(100),
        recurso_id VARCHAR(100),
        ip_address VARCHAR(45),
        user_agent VARCHAR(1000),
        detalles NVARCHAR(MAX),
        resultado VARCHAR(20) DEFAULT 'SUCCESS'
    );

    CREATE INDEX idx_audit_fecha ON audit_log(fecha);
    CREATE INDEX idx_audit_user ON audit_log(user_id);
    CREATE INDEX idx_audit_accion ON audit_log(accion);

    PRINT 'Table audit_log created successfully';
END
ELSE
    PRINT 'Table audit_log already exists';
