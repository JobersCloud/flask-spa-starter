-- ============================================
-- Table: parametros
-- System parameters (key-value)
-- ============================================

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='parametros' AND xtype='U')
BEGIN
    CREATE TABLE parametros (
        id INT IDENTITY(1,1) PRIMARY KEY,
        clave VARCHAR(100) NOT NULL UNIQUE,
        valor VARCHAR(500),
        descripcion VARCHAR(500),
        fecha_modificacion DATETIME DEFAULT GETDATE()
    );

    CREATE INDEX idx_parametros_clave ON parametros(clave);

    PRINT 'Table parametros created successfully';
END
ELSE
    PRINT 'Table parametros already exists';
