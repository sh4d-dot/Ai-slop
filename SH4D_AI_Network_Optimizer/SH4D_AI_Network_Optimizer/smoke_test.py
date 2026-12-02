"""Run with: python smoke_test.py."""
import tempfile, sqlite3
from pathlib import Path
import database
from learner import make_features
original = database.DB_PATH
try:
    with tempfile.TemporaryDirectory() as tmp:
        database.DB_PATH = Path(tmp) / "test.db"
        with sqlite3.connect(database.DB_PATH) as legacy:
            legacy.execute("CREATE TABLE samples (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, download_mbps REAL NOT NULL, upload_mbps REAL NOT NULL, hour INTEGER NOT NULL, weekday INTEGER NOT NULL, total_bytes INTEGER NOT NULL)")
            legacy.execute("INSERT INTO samples(timestamp,download_mbps,upload_mbps,hour,weekday,total_bytes) VALUES ('2026-11-29T10:00:00',0.4,0.1,10,6,1000)")
        database.init_db()
        migrated = database.get_recent(10)
        assert len(migrated) == 1 and migrated[0]["connection_status"] == "online"
        database.insert_sample({"timestamp":"2026-11-30T12:00:00","download_mbps":1.2,"upload_mbps":0.2,"hour":12,"weekday":0,"total_bytes":350000,"connection_status":"online","latency_ms":45.0})
        rows = database.get_recent(10)
        assert len(rows) == 2
        assert make_features(rows).shape == (2, 7)
        summary = database.get_summary()
        assert summary["samples"] == 2 and summary["online_percent"] == 100.0
        assert database.get_learning_stats()["online_samples"] == 2
    print("PASS: legacy migration, telemetry schema, summaries, and AI feature engineering")
finally:
    database.DB_PATH = original
