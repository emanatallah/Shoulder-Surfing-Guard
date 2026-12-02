"""Logging layer: SQLite (incidents.db) + saved incident images.

Changes in this revision (external review):
  * image_path is stored RELATIVE to this file's folder
    ("incidents/2026....jpg"), not absolute. The old absolute path
    broke if the project folder was moved or renamed. Old rows that
    already hold an absolute path still work: resolve_image_path()
    accepts both.
  * Retention: incidents older than RETENTION_DAYS (30) are deleted —
    DB row + image file — when a new incident is logged. Evidence
    images are plain JPGs, NOT encrypted: this is a prototype, so do
    not leave the incidents/ folder on a shared machine, and delete
    it manually if the machine changes hands.
  * Cooldown is only consumed AFTER a successful save; cv2.imwrite()
    is checked; frame=None / empty returns False instead of crashing.
"""
import os
import sqlite3
import time
from datetime import datetime, timedelta

import cv2

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "incidents.db")
IMG_DIR = os.path.join(BASE_DIR, "incidents")
COOLDOWN_SECONDS = 5
RETENTION_DAYS = 30

_last_log_time = 0.0


def _connect():
    return sqlite3.connect(DB_PATH)


def reset_cooldown():
    """Reset the 5 s cooldown (tests, or after a restart / manual run)."""
    global _last_log_time
    _last_log_time = 0.0


def resolve_image_path(stored_path):
    """Turn a stored (relative or old absolute) path into a real path."""
    if not stored_path:
        return stored_path
    if os.path.isabs(stored_path):
        return stored_path
    return os.path.join(BASE_DIR, stored_path)


def init_db():
    """Create incidents.db, the incidents table and the incidents/ folder."""
    os.makedirs(IMG_DIR, exist_ok=True)
    con = _connect()
    try:
        with con:
            con.execute(
                """CREATE TABLE IF NOT EXISTS incidents (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       time TEXT,
                       level TEXT,
                       reason TEXT,
                       image_path TEXT)"""
            )
    finally:
        con.close()


def prune_old_incidents(days=RETENTION_DAYS):
    """Delete incidents older than `days` (row + image file)."""
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    init_db()
    con = _connect()
    try:
        rows = con.execute(
            "SELECT id, image_path FROM incidents WHERE time < ?", (cutoff,)
        ).fetchall()
        with con:
            con.execute("DELETE FROM incidents WHERE time < ?", (cutoff,))
        for _id, stored in rows:
            try:
                os.remove(resolve_image_path(stored))
            except OSError:
                pass
        return len(rows)
    finally:
        con.close()


def log_incident(level, reason, frame):
    """Save the frame + add a row. Waits 5 s between two logs.
    Returns True if logged, False if skipped (cooldown) or failed.
    The cooldown timer is only advanced on success.
    """
    global _last_log_time
    now = time.time()
    if now - _last_log_time < COOLDOWN_SECONDS:
        return False
    if frame is None:
        return False
    try:
        if getattr(frame, "size", 0) == 0:
            return False
    except Exception:
        return False

    init_db()
    stamp_dt = datetime.now()
    stamp = stamp_dt.strftime("%Y-%m-%d %H:%M:%S")
    fname = stamp_dt.strftime("%Y%m%d_%H%M%S_%f") + f"_{level}.jpg"
    path = os.path.join(IMG_DIR, fname)
    try:
        ok = cv2.imwrite(path, frame)
    except cv2.error:
        return False
    if not ok or not os.path.exists(path):
        return False

    # Store a RELATIVE path so the DB survives moving the folder.
    stored_path = os.path.relpath(path, BASE_DIR)
    con = _connect()
    try:
        with con:
            con.execute(
                "INSERT INTO incidents (time, level, reason, image_path) VALUES (?,?,?,?)",
                (stamp, level, reason, stored_path),
            )
    except sqlite3.Error:
        try:
            os.remove(path)
        except OSError:
            pass
        return False
    finally:
        con.close()

    _last_log_time = now
    try:
        prune_old_incidents()
    except Exception:
        pass  # retention must never lose a just-logged incident
    return True


def get_recent(n=20):
    """Return the last n incidents (newest first) as a list of dicts.
    image_path is the stored (relative) path; use resolve_image_path()
    to open the file."""
    init_db()
    con = _connect()
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT id, time, level, reason, image_path FROM incidents ORDER BY id DESC LIMIT ?",
            (n,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()
