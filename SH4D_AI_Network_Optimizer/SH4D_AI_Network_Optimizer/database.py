import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).with_name("network_data.db")


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create or safely extend the project database."""
    with connect() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            download_mbps REAL NOT NULL,
            upload_mbps REAL NOT NULL,
            hour INTEGER NOT NULL,
            weekday INTEGER NOT NULL,
            total_bytes INTEGER NOT NULL
        )
        """)

        existing = {
            row[1] for row in
            conn.execute("PRAGMA table_info(samples)").fetchall()
        }

        if "connection_status" not in existing:
            conn.execute("""
                ALTER TABLE samples
                ADD COLUMN connection_status TEXT NOT NULL DEFAULT 'online'
            """)

        if "latency_ms" not in existing:
            conn.execute("""
                ALTER TABLE samples ADD COLUMN latency_ms REAL
            """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS training_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            feature_version INTEGER NOT NULL,
            trained_samples INTEGER NOT NULL,
            duration_seconds REAL,
            status TEXT NOT NULL,
            message TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS anomaly_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            score REAL,
            download_mbps REAL,
            upload_mbps REAL,
            connection_status TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS experiments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            status TEXT NOT NULL DEFAULT 'running',
            notes TEXT,
            sample_count INTEGER DEFAULT 0,
            anomaly_count INTEGER DEFAULT 0,
            avg_download REAL DEFAULT 0,
            avg_upload REAL DEFAULT 0
        )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_samples_timestamp
            ON samples(timestamp)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_samples_connection
            ON samples(connection_status)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_anomaly_timestamp
            ON anomaly_events(timestamp)
        """)


def insert_sample(sample):
    with connect() as conn:
        conn.execute("""
        INSERT INTO samples(
            timestamp, download_mbps, upload_mbps,
            hour, weekday, total_bytes,
            connection_status, latency_ms
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            sample["timestamp"],
            sample["download_mbps"],
            sample["upload_mbps"],
            sample["hour"],
            sample["weekday"],
            sample["total_bytes"],
            sample.get("connection_status", "unknown"),
            sample.get("latency_ms")
        ))


def get_recent(limit=60):
    with connect() as conn:
        rows = conn.execute("""
        SELECT timestamp, download_mbps, upload_mbps,
               hour, weekday, total_bytes,
               connection_status, latency_ms
        FROM samples
        ORDER BY id DESC LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in reversed(rows)]


def get_training_rows(limit=100000):
    with connect() as conn:
        rows = conn.execute("""
        SELECT timestamp, download_mbps, upload_mbps,
               hour, weekday, total_bytes,
               connection_status, latency_ms
        FROM samples
        WHERE connection_status = 'online'
        ORDER BY id DESC LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in reversed(rows)]


def get_summary():
    with connect() as conn:
        row = conn.execute("""
        SELECT
            COUNT(*) AS samples,
            COALESCE(AVG(download_mbps), 0) AS avg_down,
            COALESCE(MAX(download_mbps), 0) AS peak_down,
            COALESCE(AVG(upload_mbps), 0) AS avg_up,
            COALESCE(SUM(total_bytes), 0) AS bytes_seen,
            SUM(CASE WHEN connection_status='online' THEN 1 ELSE 0 END)
                AS online_samples,
            SUM(CASE WHEN connection_status='offline' THEN 1 ELSE 0 END)
                AS offline_samples,
            COALESCE(
                AVG(CASE WHEN connection_status='online'
                    THEN latency_ms END), 0
            ) AS avg_latency
        FROM samples
        """).fetchone()

    result = dict(row)
    total = result["samples"] or 0
    result["online_percent"] = (
        round((result["online_samples"] or 0) * 100 / total, 1)
        if total else 0
    )
    return result


def get_learning_stats():
    with connect() as conn:
        totals = conn.execute("""
        SELECT
            COUNT(*) AS samples,
            SUM(CASE WHEN connection_status='online' THEN 1 ELSE 0 END)
                AS online_samples
        FROM samples
        """).fetchone()

        hourly = conn.execute("""
        SELECT hour,
               AVG(download_mbps + upload_mbps) AS avg_rate,
               COUNT(*) AS n
        FROM samples
        WHERE connection_status='online'
        GROUP BY hour
        """).fetchall()

    return {
        "samples": totals["samples"] or 0,
        "online_samples": totals["online_samples"] or 0,
        "hourly": [dict(row) for row in hourly]
    }


# ---------------------------------------------------------
# AI TRAINING HISTORY
# ---------------------------------------------------------

def record_training_run(
    feature_version,
    trained_samples,
    duration_seconds,
    status,
    message=""
):
    with connect() as conn:
        conn.execute("""
        INSERT INTO training_runs(
            timestamp, feature_version, trained_samples,
            duration_seconds, status, message
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(timespec="seconds"),
            feature_version,
            trained_samples,
            duration_seconds,
            status,
            message
        ))


def get_training_history(limit=20):
    with connect() as conn:
        rows = conn.execute("""
        SELECT *
        FROM training_runs
        ORDER BY id DESC
        LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in rows]


# ---------------------------------------------------------
# ANOMALY HISTORY
# ---------------------------------------------------------

def record_anomaly_event(sample, score):
    with connect() as conn:
        conn.execute("""
        INSERT INTO anomaly_events(
            timestamp, score, download_mbps,
            upload_mbps, connection_status
        )
        VALUES (?, ?, ?, ?, ?)
        """, (
            sample.get("timestamp"),
            score,
            sample.get("download_mbps", 0),
            sample.get("upload_mbps", 0),
            sample.get("connection_status", "unknown")
        ))


def get_anomaly_history(limit=100):
    with connect() as conn:
        rows = conn.execute("""
        SELECT *
        FROM anomaly_events
        ORDER BY id DESC
        LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in rows]


def get_anomaly_stats():
    with connect() as conn:
        result = conn.execute("""
        SELECT
            COUNT(*) AS anomaly_events,
            COALESCE(AVG(score), 0) AS average_score,
            COALESCE(MIN(score), 0) AS lowest_score
        FROM anomaly_events
        """).fetchone()

    return dict(result)


# ---------------------------------------------------------
# EXPERIMENT LABORATORY
# ---------------------------------------------------------

def start_experiment(name, notes=""):
    with connect() as conn:
        cursor = conn.execute("""
        INSERT INTO experiments(name, started_at, status, notes)
        VALUES (?, ?, 'running', ?)
        """, (
            name,
            datetime.now().isoformat(timespec="seconds"),
            notes
        ))

        return cursor.lastrowid


def finish_experiment(experiment_id):
    ended_at = datetime.now().isoformat(timespec="seconds")

    with connect() as conn:
        experiment = conn.execute(
            "SELECT started_at FROM experiments WHERE id = ?",
            (experiment_id,)
        ).fetchone()

        if not experiment:
            return

        stats = conn.execute("""
        SELECT
            COUNT(*) AS sample_count,
            SUM(CASE WHEN a.id IS NOT NULL THEN 1 ELSE 0 END)
                AS anomaly_count,
            COALESCE(AVG(s.download_mbps), 0) AS avg_download,
            COALESCE(AVG(s.upload_mbps), 0) AS avg_upload
        FROM samples s
        LEFT JOIN anomaly_events a ON a.timestamp = s.timestamp
        WHERE s.timestamp >= ? AND s.timestamp <= ?
        """, (experiment["started_at"], ended_at)).fetchone()

        conn.execute("""
        UPDATE experiments
        SET ended_at = ?, status = 'completed',
            sample_count = ?, anomaly_count = ?,
            avg_download = ?, avg_upload = ?
        WHERE id = ?
        """, (
            ended_at,
            stats["sample_count"] or 0,
            stats["anomaly_count"] or 0,
            stats["avg_download"] or 0,
            stats["avg_upload"] or 0,
            experiment_id
        ))

def get_experiments(limit=30):
    with connect() as conn:
        rows = conn.execute("""
        SELECT *
        FROM experiments
        ORDER BY id DESC
        LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in rows]


# ---------------------------------------------------------
# DATASET INTELLIGENCE
# ---------------------------------------------------------

def get_dataset_stats():
    with connect() as conn:
        totals = conn.execute("""
        SELECT
            COUNT(*) AS total_samples,
            SUM(CASE WHEN connection_status='online' THEN 1 ELSE 0 END)
                AS online_samples,
            SUM(CASE WHEN connection_status='offline' THEN 1 ELSE 0 END)
                AS offline_samples,
            COALESCE(AVG(download_mbps), 0) AS avg_download,
            COALESCE(MAX(download_mbps), 0) AS peak_download,
            COALESCE(AVG(upload_mbps), 0) AS avg_upload,
            COALESCE(MAX(upload_mbps), 0) AS peak_upload,
            COALESCE(AVG(latency_ms), 0) AS avg_latency,
            COALESCE(MAX(latency_ms), 0) AS peak_latency
        FROM samples
        """).fetchone()

        hourly = conn.execute("""
        SELECT hour,
               COUNT(*) AS samples,
               AVG(download_mbps) AS avg_download,
               AVG(upload_mbps) AS avg_upload
        FROM samples
        GROUP BY hour
        ORDER BY hour
        """).fetchall()

    return {
        "totals": dict(totals),
        "hourly": [dict(row) for row in hourly]
    }