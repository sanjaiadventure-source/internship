-- MySQL 8.x Database Setup for Online Poll & Survey System (PY-BN-005)
CREATE DATABASE IF NOT EXISTS survey_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'survey_user'@'localhost' IDENTIFIED BY 'survey_password';
GRANT ALL PRIVILEGES ON survey_db.* TO 'survey_user'@'localhost';
FLUSH PRIVILEGES;
