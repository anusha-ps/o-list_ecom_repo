import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from shared.paths import LOGS
DB = LOGS / "pipeline_runs.db"

def connect():
    conn = sqlite3.connect(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, started TEXT, finished TEXT, status TEXT, message TEXT, rows INTEGER, duration REAL)")

def start_run():
    init_db()
    with connect() as c:
        cur = c.execute("INSERT INTO runs(started,status,message,rows,duration) VALUES(?,?,?,?,?)",
                        (datetime.now(timezone.utc).isoformat(), "RUNNING", "Started", 0, 0))
        return cur.lastrowid

def finish_run(run_id, status, message, rows, duration):
    with connect() as c:
        c.execute("UPDATE runs SET finished=?,status=?,message=?,rows=?,duration=? WHERE id=?",
                  (datetime.now(timezone.utc).isoformat(), status, message, rows, duration, run_id))

def get_runs(limit=30):
    init_db()
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
