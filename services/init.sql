-- Each service owns a separate database on the shared MySQL server.
CREATE DATABASE IF NOT EXISTS studydesk_auth;
CREATE DATABASE IF NOT EXISTS studydesk_tasks;
GRANT ALL PRIVILEGES ON studydesk_auth.* TO 'studydesk'@'%';
GRANT ALL PRIVILEGES ON studydesk_tasks.* TO 'studydesk'@'%';
