import sqlite3
import os
import hashlib

db_files = [
    'artifacts/neuroproctor_persistent.db',
    'artifacts/neuroproctor_persistent.db.bak',
    'artifacts/neuroproctor_persistent.db.bak_stage5_start',
    'artifacts/neuroproctor_persistent.db.bak_pre_0033'
]

for path in db_files:
    if not os.path.exists(path):
        print(f'{path} DOES NOT EXIST')
        continue
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    print('\n======================================================')
    print('=== ' + path + ' ===')
    
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cur.fetchall()]
    print(f'Total tables: {len(tables)}')
    
    # check admin_credentials
    if 'admin_credentials' in tables:
        cur.execute("PRAGMA table_info(admin_credentials)")
        admin_cols = [c[1] for c in cur.fetchall()]
        cur.execute(f"SELECT * FROM admin_credentials WHERE email LIKE '%samina%'")
        samina_rows = cur.fetchall()
        for r in samina_rows:
            d = dict(zip(admin_cols, r))
            h = d.get('password_hash')
            h_print = (hashlib.sha256(h.encode()).hexdigest()[:16]) if h else 'None'
            d_safe = {k: v for k, v in d.items() if k != 'password_hash'}
            d_safe['password_hash_sha256_16'] = h_print
            print('  admin.samina:', d_safe)

    # check group_sessions
    if 'group_sessions' in tables:
        cur.execute("SELECT session_code, title, status, scheduled_start, scheduled_end, primary_invigilator_name FROM group_sessions")
        rows = cur.fetchall()
        print(f'group_sessions count: {len(rows)}')
        for r in rows:
            print('  ', r)

    # check courses / exams
    for t in ['courses', 'exams', 'examinations']:
        if t in tables:
            cur.execute(f"SELECT count(*) FROM {t}")
            cnt = cur.fetchone()[0]
            print(f'table {t}: {cnt} rows')
            if cnt <= 15:
                cur.execute(f"SELECT * FROM {t} LIMIT 5")
                print('   sample:', cur.fetchall())

    conn.close()
