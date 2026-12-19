-- Migración 005: columna backup_type en app_backups
ALTER TABLE app_backups ADD COLUMN backup_type TEXT NOT NULL DEFAULT 'apk';
