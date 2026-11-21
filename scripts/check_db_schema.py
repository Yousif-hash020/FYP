import sqlite3
import os

db_path = 'artifacts/neuroproctor_persistent.db'
print("Exists:", os.path.exists(db_path))
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cur.fetchall()]
    print("Tables in persistent db:", tables)
    for table in tables:
        if 'user' in table.lower() or 'auth' in table.lower() or 'invig' in table.lower() or 'account' in table.lower():
            print(f"\n--- {table} ---")
            cur.execute(f"PRAGMA table_info({table})")
            print([c[1] for c in cur.fetchall()])
            cur.execute(f"SELECT * FROM {table}")
            for row in cur.fetchall():
                print(row)
