-- ============================================
-- Seed: Default system parameters
-- ============================================

-- Allow public user registration
IF NOT EXISTS (SELECT 1 FROM parametros WHERE clave = 'PERMITIR_REGISTRO')
    INSERT INTO parametros (clave, valor, descripcion) VALUES ('PERMITIR_REGISTRO', '1', 'Allow public user registration (1=yes, 0=no)');

PRINT 'Default parameters seeded';
