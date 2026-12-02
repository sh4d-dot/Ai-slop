import sqlite3
from pathlib import Path

db_path = Path(__file__).parent / "SH4D_AI_Network_Optimizer" / "network_data.db"

print("NEW DATABASE:", db_path)
print("EXISTS:", db_path.exists())

if db_path.exists():
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)

    print("\nNEW DATABASE TABLES:")

    tables = db.execute("""
        SELECT name FROM sqlite_master
        WHERE type = 'table'
    """).fetchall()

    for (name,) in tables:
        print(f"\nTABLE: {name}")

        for column in db.execute(f'PRAGMA table_info("{name}")'):
            print(column)

        count = db.execute(
            f'SELECT COUNT(*) FROM "{name}"'
        ).fetchone()[0]

        print("RECORDS:", count)

    db.close()