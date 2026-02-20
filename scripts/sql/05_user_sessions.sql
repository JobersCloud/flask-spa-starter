-- ============================================
-- Table: user_sessions
-- Active session tracking
-- ============================================

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='user_sessions' AND xtype='U')
BEGIN
    CREATE TABLE user_sessions (
        id INT IDENTITY(1,1) PRIMARY KEY,
        session_token VARCHAR(64) NOT NULL UNIQUE,
        user_id INT NOT NULL,
        ip_address VARCHAR(45),
        created_at DATETIME DEFAULT GETDATE(),
        last_activity DATETIME DEFAULT GETDATE(),
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE INDEX idx_sessions_token ON user_sessions(session_token);
    CREATE INDEX idx_sessions_user ON user_sessions(user_id);

    PRINT 'Table user_sessions created successfully';
END
ELSE
    PRINT 'Table user_sessions already exists';
