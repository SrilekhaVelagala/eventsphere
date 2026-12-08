#!/usr/bin/env python3
"""
Online SQLite backup utility for EventSphere.
Creates timestamped consistent snapshots using sqlite3.Connection.backup()
and retains only the most recent backups (default: 7).
"""
import argparse
import datetime
import json
import os
import sqlite3
from typing import Optional


BACKUP_PREFIX = "eventsphere_backup_"
BACKUP_SUFFIX = ".db"


def _default_db_path() -> str:
    env_db = os.getenv("EVENTSPHERE_DB")
    if env_db:
        return env_db
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(repo_root, "backend", "eventsphere.db")


def _default_backups_dir(db_path: str) -> str:
    env_dir = os.getenv("BACKUPS_DIR")
    if env_dir:
        return env_dir
    if os.path.isdir("/data"):
        return "/data/backups"
    return os.path.join(os.path.dirname(os.path.abspath(db_path)), "backups")


def create_backup(
    db_path: Optional[str] = None,
    backups_dir: Optional[str] = None,
    keep: int = 7,
) -> dict:
    """Create an online SQLite backup and prune older snapshots beyond `keep`."""
    if keep < 1:
        raise ValueError("keep must be at least 1")

    resolved_db = os.path.abspath(db_path or _default_db_path())
    if not os.path.exists(resolved_db):
        raise FileNotFoundError(f"Source database does not exist: {resolved_db}")

    resolved_dir = os.path.abspath(backups_dir or _default_backups_dir(resolved_db))
    os.makedirs(resolved_dir, exist_ok=True)

    now = datetime.datetime.now(datetime.timezone.utc)
    timestamp = now.strftime("%Y%m%d_%H%M%S_%f")
    filename = f"{BACKUP_PREFIX}{timestamp}{BACKUP_SUFFIX}"
    dest_path = os.path.join(resolved_dir, filename)

    src = sqlite3.connect(resolved_db, timeout=30.0)
    dst = sqlite3.connect(dest_path)
    try:
        with dst:
            src.backup(dst)
    finally:
        dst.close()
        src.close()

    # Keep the newest `keep` backups based on filename timestamp order
    all_backups = sorted(
        (
            f
            for f in os.listdir(resolved_dir)
            if f.startswith(BACKUP_PREFIX) and f.endswith(BACKUP_SUFFIX)
        ),
        reverse=True,
    )
    for stale in all_backups[keep:]:
        try:
            os.remove(os.path.join(resolved_dir, stale))
        except OSError:
            pass

    kept_count = min(len(all_backups), keep)
    return {
        "filename": filename,
        "path": dest_path,
        "created_at": now.isoformat(),
        "backups_kept": kept_count,
        "size_bytes": os.path.getsize(dest_path),
    }


def main():
    parser = argparse.ArgumentParser(description="Create an online SQLite backup for EventSphere.")
    parser.add_argument("--db", dest="db_path", default=None, help="Path to source SQLite database.")
    parser.add_argument("--backups-dir", dest="backups_dir", default=None, help="Directory for backup files.")
    parser.add_argument("--keep", type=int, default=7, help="Number of newest backups to keep (default: 7).")
    args = parser.parse_args()

    info = create_backup(db_path=args.db_path, backups_dir=args.backups_dir, keep=args.keep)
    print(json.dumps({"filename": info["filename"], "backups_kept": info["backups_kept"], "size_bytes": info["size_bytes"]}))


if __name__ == "__main__":
    main()
