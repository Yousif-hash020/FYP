import sqlite3

conn_bak = sqlite3.connect('artifacts/neuroproctor_persistent.db.bak')
cur_bak = conn_bak.cursor()

conn_cur = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cur_cur = conn_cur.cursor()

cur_bak.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables_bak = set(r[0] for r in cur_bak.fetchall() if not r[0].startswith('sqlite_'))

cur_cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables_cur = set(r[0] for r in cur_cur.fetchall() if not r[0].startswith('sqlite_'))

all_tables = sorted(list(tables_bak | tables_cur))

print(f"{'Table':<35} | {'Backup Count':<12} | {'Current Count':<12} | {'Diff'}")
print("-" * 75)
for t in all_tables:
    cnt_bak = "-"
    cnt_cur = "-"
    if t in tables_bak:
        cur_bak.execute(f"SELECT count(*) FROM {t}")
        cnt_bak = cur_bak.fetchone()[0]
    if t in tables_cur:
        cur_cur.execute(f"SELECT count(*) FROM {t}")
        cnt_cur = cur_cur.fetchone()[0]
    diff = ""
    if isinstance(cnt_bak, int) and isinstance(cnt_cur, int):
        d = cnt_cur - cnt_bak
        diff = f"{d:+d}" if d != 0 else "0"
    print(f"{t:<35} | {str(cnt_bak):<12} | {str(cnt_cur):<12} | {diff}")

conn_bak.close()
conn_cur.close()
