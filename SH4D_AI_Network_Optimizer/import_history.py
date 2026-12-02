import sqlite3
from pathlib import Path

BASE = Path(__file__).parent / "SH4D_AI_Network_Optimizer"

OLD_DB = BASE / "network_dataBackUp.db"
NEW_DB = BASE / "network_data.db"

if not OLD_DB.exists() or not NEW_DB.exists():
    raise FileNotFoundError("One or both databases are missing.")

old = sqlite3.connect(f"file:{OLD_DB}?mode=ro", uri=True)
new = sqlite3.connect(NEW_DB)

try:
    old_count = old.execute(
        "SELECT COUNT(*) FROM samples"
    ).fetchone()[0]

    new.execute("BEGIN")

    new.execute("""
        INSERT INTO samples (
            timestamp,
            download_mbps,
            upload_mbps,
            hour,
            weekday,
            total_bytes,
            connection_status,
            latency_ms
        )
        SELECT
            timestamp,
            download_mbps,
            upload_mbps,
            hour,
            weekday,
            total_bytes,
            'online',
            NULL
        FROM backup.samples
    """) if False else None

    new.execute("ATTACH DATABASE ? AS backup", (str(OLD_DB),))

    new.execute("""
        INSERT INTO samples (
            timestamp,
            download_mbps,
            upload_mbps,
            hour,
            weekday,
            total_bytes,
            connection_status,
            latency_ms
        )
        SELECT
            timestamp,
            download_mbps,
            upload_mbps,
            hour,
            weekday,
            total_bytes,
            'online',
            NULL
        FROM backup.samples
    """)

    new.commit()

    imported = new.execute(
        "SELECT COUNT(*) FROM samples"
    ).fetchone()[0]

    print("IMPORT SUCCESSFUL")
    print("Original observations:", old_count)
    print("New database total:", imported)
    print("Historical latency: NULL (not fabricated)")

except Exception:
    new.rollback()
    raise

finally:
    new.close()
    old.close()