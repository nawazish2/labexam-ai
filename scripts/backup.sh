#!/bin/sh
# Runs in the "backup" container (docker-compose.yml): copies the whole database to the
# backups/ folder on this laptop every few minutes and keeps the newest copies. If the
# database is ever lost or damaged, the README's "Backups" section brings a copy back.
set -eu

every="${BACKUP_EVERY:-300}"
keep="${BACKUP_KEEP:-48}"
cd /backups

while true; do
    name="labexam-$(date -u +%Y%m%d-%H%M%S).sql.gz"
    # Written under another name first, so a copy cut short is never mistaken for a whole one
    if pg_dump --clean --if-exists --no-owner -f copy.part && gzip -f copy.part; then
        mv copy.part.gz "$name"
        echo "labexam: backed up to backups/$name"
        # Newest first; everything after the first $keep goes
        ls -1 labexam-*.sql.gz | sort -r | tail -n +"$((keep + 1))" | xargs -r rm -f
    else
        rm -f copy.part copy.part.gz
        echo "labexam: the backup failed; trying again in $every seconds" >&2
    fi
    sleep "$every"
done
