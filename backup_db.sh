#!/bin/bash
# Бэкап базы данных
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/root/crypto-bot/backups"
pg_dump -h localhost -U crypto_user crypto_bot > "$BACKUP_DIR/backup_$DATE.sql"
# Удаляем бэкапы старше 7 дней
find "$BACKUP_DIR" -name "*.sql" -mtime +7 -delete
echo "Backup created: backup_$DATE.sql"
