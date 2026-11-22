import sqlite3

con = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cur = con.cursor()

print("=== DEMO_AI_EVENTS SCHEMA ===")
cur.execute("PRAGMA table_info(demo_ai_events)")
for c in cur.fetchall():
    print(c)

print("\n=== DEMO_AI_EVENTS CATEGORIES ===")
cur.execute("SELECT category, count(*) FROM demo_ai_events GROUP BY category")
for r in cur.fetchall():
    print(r)

print("\n=== STUDENT_SESSION_EVENTS ===")
cur.execute("SELECT id, group_session_id, event_code, category, severity, description FROM student_session_events")
for r in cur.fetchall():
    print(r)

print("\n=== CHECK ANY OCCURRENCE OF 502 IN DB ===")
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cur.fetchall()]
for t in tables:
    cur.execute(f"PRAGMA table_info({t})")
    cols = [c[1] for c in cur.fetchall()]
    for col in cols:
        try:
            cur.execute(f"SELECT count(*) FROM {t} WHERE cast({col} as text) LIKE '%502%'")
            cnt = cur.fetchone()[0]
            if cnt > 0:
                print(f"Table {t}, Col {col}: {cnt} matches for 502")
        except Exception:
            pass
