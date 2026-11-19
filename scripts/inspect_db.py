from pathlib import Path
import sqlite3

p = Path("artifacts/neuroproctor_persistent.db")
print("Exists:", p.exists())
if p.exists():
    print("Size:", p.stat().st_size, "bytes")
    con = sqlite3.connect(p)
    cur = con.cursor()
    tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print("Tables:", [t[0] for t in tables])
    for t in tables:
        count = cur.execute(f"SELECT COUNT(*) FROM {t[0]}").fetchone()[0]
        print(f"  {t[0]}: {count} rows")
    con.close()
