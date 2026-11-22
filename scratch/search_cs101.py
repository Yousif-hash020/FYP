import sqlite3
import os

db_files = [
    'artifacts/neuroproctor_persistent.db',
    'artifacts/neuroproctor_persistent.db.bak',
    'artifacts/neuroproctor_persistent.db.bak_stage5_start',
    'artifacts/neuroproctor_persistent.db.bak_pre_0033'
]

for path in db_files:
    if not os.path.exists(path):
        continue
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    print('\n======================================================')
    print('=== ' + path + ' ===')
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cur.fetchall()]
    
    # search all tables for CS101 or GS-CS101-01
    for t in tables:
        try:
            cur.execute(f"SELECT * FROM {t} LIMIT 1")
            cols = [c[0] for c in cur.description]
            for col in cols:
                cur.execute(f"SELECT count(*) FROM {t} WHERE cast({col} as text) LIKE '%CS101%'")
                cnt = cur.fetchone()[0]
                if cnt > 0:
                    print(f"  In table '{t}' column '{col}': {cnt} matches for '%CS101%'")
                    cur.execute(f"SELECT * FROM {t} WHERE cast({col} as text) LIKE '%CS101%' LIMIT 3")
                    print(f"    sample: {cur.fetchall()}")
        except Exception as e:
            pass
    conn.close()
