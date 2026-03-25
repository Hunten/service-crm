# backup_manager.py
# -*- coding: utf-8 -*-
"""
Automatic Backup Manager
------------------------
Creates timestamped CSV backups of the orders database.
- Auto-backup runs every 6 hours in a background thread
- Backup before every write operation
- Automatic cleanup of backups older than X days
- Manual restore from latest backup
"""

import shutil
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path


class BackupManager:
    def __init__(self, source_file='data/orders.csv', backup_dir='backups'):
        self.source     = Path(source_file)
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def create_backup(self):
        """Create a timestamped backup of the CSV database."""
        if not self.source.exists():
            return None
        try:
            timestamp   = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_file = self.backup_dir / f"orders_backup_{timestamp}.csv"
            shutil.copy2(self.source, backup_file)
            print(f"✅ Backup created: {backup_file.name}")
            self._cleanup_old_backups()
            return backup_file
        except Exception as e:
            print(f"❌ Backup failed: {e}")
            return None

    def _cleanup_old_backups(self, keep_days=30):
        """Delete backups older than keep_days days."""
        cutoff = datetime.now() - timedelta(days=keep_days)
        for f in self.backup_dir.glob("orders_backup_*.csv"):
            try:
                if datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
                    f.unlink()
                    print(f"🗑️ Old backup deleted: {f.name}")
            except Exception:
                pass

    def restore_latest(self):
        """Restore the most recent backup."""
        backups = sorted(self.backup_dir.glob("orders_backup_*.csv"), reverse=True)
        if not backups:
            print("⚠️ No backups found!")
            return False
        latest = backups[0]
        shutil.copy2(latest, self.source)
        print(f"✅ Restored from: {latest.name}")
        return True

    def list_backups(self):
        """Return a list of all available backups with metadata."""
        backups = sorted(self.backup_dir.glob("orders_backup_*.csv"), reverse=True)
        return [
            {
                'file': f.name,
                'size': f"{f.stat().st_size / 1024:.1f} KB",
                'date': datetime.fromtimestamp(f.stat().st_mtime).strftime('%d.%m.%Y %H:%M')
            }
            for f in backups
        ]

    def start_auto_backup(self, interval_hours=6):
        """Start a background thread that creates backups every interval_hours."""
        def _backup_loop():
            while True:
                time.sleep(interval_hours * 3600)
                self.create_backup()

        thread = threading.Thread(target=_backup_loop, daemon=True)
        thread.start()
        print(f"🔄 Auto-backup started: every {interval_hours}h")
