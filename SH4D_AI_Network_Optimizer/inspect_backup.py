import sqlite3
from pathlib import Path

db_path = Path(__file__).parent / "SH4D_AI_Network_Optimizer" / "network_dataBackUp.db"

db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)

print("OLD DATABASE SCHEMA:")
for row in db.execute("PRAGMA table_info(samples)"):
    print(row)

print("\nFIRST 3 OBSERVATIONS:")
for row in db.execute("SELECT * FROM samples LIMIT 3"):
    print(row)

print("\nTOTAL OBSERVATIONS:")
print(db.execute("SELECT COUNT(*) FROM samples").fetchone()[0])

db.close()