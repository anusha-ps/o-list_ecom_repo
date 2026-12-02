import sqlite3
from datetime import datetime, timezone
from shared.paths import LOGS

DB = LOGS / "pipeline_runs.db"


def now():
    return datetime.now(timezone.utc).isoformat()


def connect():
    conn = sqlite3.connect(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, started TEXT, "
                  "finished TEXT, status TEXT, message TEXT, rows INTEGER, duration REAL, trigger TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS steps (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, "
                  "step TEXT, status TEXT, started TEXT, duration REAL, detail TEXT)")
        cols = {r["name"] for r in c.execute("PRAGMA table_info(runs)")}
        if "trigger" not in cols:
            c.execute("ALTER TABLE runs ADD COLUMN trigger TEXT")


def start_run(trigger="manual"):
    init_db()
    with connect() as c:
        cur = c.execute("INSERT INTO runs(started,status,message,rows,duration,trigger) VALUES(?,?,?,?,?,?)",
                        (now(), "RUNNING", "Started", 0, 0, trigger))
        return cur.lastrowid


def finish_run(run_id, status, message, rows, duration):
    with connect() as c:
        c.execute("UPDATE runs SET finished=?,status=?,message=?,rows=?,duration=? WHERE id=?",
                  (now(), status, message, rows, round(duration, 3), run_id))


def log_step(run_id, step, status, started, duration, detail=""):
    with connect() as c:
        c.execute("INSERT INTO steps(run_id,step,status,started,duration,detail) VALUES(?,?,?,?,?,?)",
                  (run_id, step, status, started, round(duration, 3), detail))


def get_runs(limit=30):
    init_db()
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,))]


def get_run(run_id):
    init_db()
    with connect() as c:
        run = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if run is None:
            return None
        steps = c.execute("SELECT step,status,started,duration,detail FROM steps WHERE run_id=? ORDER BY id",
                          (run_id,))
        return {**dict(run), "steps": [dict(s) for s in steps]}


def get_stats():
    init_db()
    with connect() as c:
        row = c.execute("SELECT COUNT(*) total, SUM(status='SUCCESS') success, SUM(status='FAILED') failed, "
                        "SUM(status='SKIPPED') skipped, AVG(duration) avg_duration, MAX(started) last_run "
                        "FROM runs").fetchone()
        return dict(row)
