import json
import urllib.request
import urllib.error
import sqlite3
import uuid

# 1. Login as Admin to get cookie & csrf
login_req = urllib.request.Request(
    "http://127.0.0.1:8000/api/v1/auth/admin/login",
    data=json.dumps({"email": "admin.samina@demo.neuroproctor.edu", "password": "SaminaSecure#9872!"}).encode(),
    headers={"Content-Type": "application/json"}
)
with urllib.request.urlopen(login_req) as resp:
    cookies = resp.headers.get("Set-Cookie")
    data = json.loads(resp.read().decode())
    csrf = data["csrf_token"]
    cookie_header = cookies.split(";")[0]

print("Got Admin Auth: Cookie =", cookie_header[:30], "..., CSRF =", csrf[:16], "...")

# 2. Setup temporary completed and cancelled sessions
conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
cur = conn.cursor()
cur.execute("DELETE FROM group_sessions WHERE session_code IN ('GS-TEST-LOCK-COMP', 'GS-TEST-LOCK-CANC')")

for code, status in [("GS-TEST-LOCK-COMP", "COMPLETED"), ("GS-TEST-LOCK-CANC", "CANCELLED")]:
    cur.execute(
        """
        INSERT INTO group_sessions (
            id, institution_id, session_code, title, exam_id, exam_title,
            course_id, course_code, primary_invigilator_id, primary_invigilator_name,
            scheduled_start, scheduled_end, duration_minutes, status, is_demo,
            created_at, assignment_status, room_location, timezone
        ) VALUES (
            ?, '00000000000000000000000000000001', ?,
            'Status Lock Test Session',
            '95d23b8fcb3f4ee3b88db11eeac4bdf3', 'Linear Algebra - Midterm Examination',
            '32c3defec4dc44dfbd1b97e10a2e54bc', 'MATH201',
            '150f80ad6c384bbea2520741d6e6772e', 'Dr. Mustafa Ahmed',
            '2026-11-20 10:00:00.000000', '2026-11-20 12:00:00.000000', 120,
            ?, 1, '2026-11-20 09:00:00.000000', 'ACCEPTED',
            'Room Lock', 'UTC'
        )
        """,
        (uuid.uuid4().hex, code, status)
    )
conn.commit()
conn.close()

# 3. Test edit on COMPLETED
for code in ["GS-TEST-LOCK-COMP", "GS-TEST-LOCK-CANC"]:
    req = urllib.request.Request(
        f"http://127.0.0.1:8000/api/v1/group-sessions/{code}",
        data=json.dumps({"title": "Attempted Edit on Locked Session"}).encode(),
        headers={
            "Content-Type": "application/json",
            "Cookie": cookie_header,
            "X-CSRF-Token": csrf,
        },
        method="PUT"
    )
    try:
        urllib.request.urlopen(req)
        print(f"FAILED: Backend allowed editing of {code}!")
    except urllib.error.HTTPError as err:
        body = json.loads(err.read().decode())
        print(f"[VERIFIED] Attempting edit on {code} correctly rejected: HTTP {err.code} - {body.get('code')}: {body.get('message')}")
        assert err.code == 400
        assert body.get("code") == "SESSION_LOCKED_HISTORICAL"

# 4. Clean up temporary test sessions
conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
cur = conn.cursor()
cur.execute("DELETE FROM group_sessions WHERE session_code IN ('GS-TEST-LOCK-COMP', 'GS-TEST-LOCK-CANC')")
conn.commit()
conn.close()
print("All locked session edit protection checks passed!")
