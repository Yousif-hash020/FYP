import sqlite3
import json

def compare_dbs():
    db_current = "artifacts/neuroproctor_persistent.db"
    db_backup = "artifacts/neuroproctor_persistent.db.bak"

    conn_curr = sqlite3.connect(db_current)
    conn_bak = sqlite3.connect(db_backup)

    conn_curr.row_factory = sqlite3.Row
    conn_bak.row_factory = sqlite3.Row

    print("=== DATABASE TABLE ROW COUNTS COMPARISON ===")
    cur_curr = conn_curr.cursor()
    cur_bak = conn_bak.cursor()

    cur_curr.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur_curr.fetchall() if not r[0].startswith("sqlite_")]

    for t in tables:
        cur_curr.execute(f"SELECT COUNT(*) FROM {t}")
        c_cnt = cur_curr.fetchone()[0]
        try:
            cur_bak.execute(f"SELECT COUNT(*) FROM {t}")
            b_cnt = cur_bak.fetchone()[0]
        except Exception:
            b_cnt = "N/A (Table missing in backup)"
        print(f"Table {t:<30}: Current={c_cnt:<6} | Backup={b_cnt}")

    # 1. Compare group_sessions
    print("\n=== GROUP SESSIONS COMPARISON ===")
    cur_bak.execute("SELECT id, session_code, title, status, assignment_status, primary_invigilator_name, scheduled_start, scheduled_end FROM group_sessions")
    bak_sessions = {r["session_code"]: dict(r) for r in cur_bak.fetchall()}
    print(f"Backup group sessions count: {len(bak_sessions)}")
    for code, row in bak_sessions.items():
        print(f"  [BAK] {code}: title='{row['title']}', status={row['status']}, duty={row['assignment_status']}, invig='{row['primary_invigilator_name']}', start={row['scheduled_start']}")

    cur_curr.execute("SELECT id, session_code, title, status, assignment_status, primary_invigilator_name, scheduled_start, scheduled_end FROM group_sessions")
    curr_sessions = {r["session_code"]: dict(r) for r in cur_curr.fetchall()}
    print(f"\nCurrent group sessions count: {len(curr_sessions)}")
    for code, row in curr_sessions.items():
        status_tag = "ORIGINAL" if code in bak_sessions else "NEWLY_ADDED"
        print(f"  [CURR-{status_tag}] {code}: title='{row['title']}', status={row['status']}, duty={row['assignment_status']}, invig='{row['primary_invigilator_name']}', start={row['scheduled_start']}")

    # Check differences in existing sessions
    for code in bak_sessions:
        if code in curr_sessions:
            diffs = {}
            for k in bak_sessions[code]:
                if bak_sessions[code][k] != curr_sessions[code][k]:
                    diffs[k] = {"backup": bak_sessions[code][k], "current": curr_sessions[code][k]}
            if diffs:
                print(f"\n  [ALTERED ORIGINAL] {code} differences:")
                for k, v in diffs.items():
                    print(f"    {k}: BACKUP='{v['backup']}' -> CURRENT='{v['current']}'")

    # 2. Compare admin_credentials
    print("\n=== ADMIN CREDENTIALS COMPARISON ===")
    cur_bak.execute("SELECT id, email, full_name, role, password_hash, status FROM admin_credentials")
    bak_admins = {r["email"]: dict(r) for r in cur_bak.fetchall()}
    cur_curr.execute("SELECT id, email, full_name, role, password_hash, status FROM admin_credentials")
    curr_admins = {r["email"]: dict(r) for r in cur_curr.fetchall()}

    for email, b_adm in bak_admins.items():
        if email not in curr_admins:
            print(f"  [DELETED ADMIN] {email}")
        else:
            c_adm = curr_admins[email]
            hash_match = b_adm["password_hash"] == c_adm["password_hash"]
            if not hash_match:
                print(f"  [HASH CHANGED] {email}: FullName='{c_adm['full_name']}', Role='{c_adm['role']}', Status={c_adm['status']}")
            else:
                pass
    print(f"Total admin accounts checked: {len(bak_admins)}. All password hashes match: {all(bak_admins[e]['password_hash'] == curr_admins[e]['password_hash'] for e in bak_admins if e in curr_admins)}")

    # 3. Compare student_session_events
    print("\n=== STUDENT SESSION EVENTS COMPARISON ===")
    cur_bak.execute("SELECT id, group_session_id, event_code, category, severity, description FROM student_session_events")
    bak_events = [dict(r) for r in cur_bak.fetchall()]
    print(f"Backup student_session_events count: {len(bak_events)}")
    for ev in bak_events:
        print(f"  [BAK EVENT] {ev['event_code']}: session={ev['group_session_id']}, cat={ev['category']}, desc={ev['description']}")

    cur_curr.execute("SELECT id, group_session_id, event_code, category, severity, description FROM student_session_events")
    curr_events = [dict(r) for r in cur_curr.fetchall()]
    print(f"Current student_session_events count: {len(curr_events)}")
    for ev in curr_events:
        bak_has = any(b['id'] == ev['id'] for b in bak_events)
        tag = "ORIGINAL" if bak_has else "SYNTHETIC_ADDED"
        print(f"  [CURR EVENT - {tag}] {ev['event_code']}: session={ev['group_session_id']}, cat={ev['category']}, desc={ev['description']}")

    # 4. Compare session_participants
    print("\n=== SESSION PARTICIPANTS COMPARISON ===")
    cur_bak.execute("SELECT count(*) FROM session_participants")
    print(f"Backup participants count: {cur_bak.fetchone()[0]}")
    cur_curr.execute("SELECT count(*) FROM session_participants")
    print(f"Current participants count: {cur_curr.fetchone()[0]}")

    # 5. Compare invigilator_credentials
    print("\n=== INVIGILATOR CREDENTIALS COMPARISON ===")
    cur_bak.execute("SELECT email, full_name, status FROM invigilator_credentials")
    bak_invigs = {r["email"]: dict(r) for r in cur_bak.fetchall()}
    cur_curr.execute("SELECT email, full_name, status FROM invigilator_credentials")
    curr_invigs = {r["email"]: dict(r) for r in cur_curr.fetchall()}
    print(f"Backup invigilators: {len(bak_invigs)} | Current invigilators: {len(curr_invigs)}")
    for email in curr_invigs:
        if email not in bak_invigs:
            print(f"  [NEW INVIGILATOR] {email}: {curr_invigs[email]}")

    conn_curr.close()
    conn_bak.close()

if __name__ == "__main__":
    compare_dbs()
