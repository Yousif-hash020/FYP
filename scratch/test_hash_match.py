import sqlite3
import bcrypt

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db.bak')
cur = conn.cursor()
cur.execute("SELECT email, password_hash FROM admin_credentials WHERE email LIKE '%samina%'")
email, pw_hash = cur.fetchone()
conn.close()

candidates = [
    "AdminPassword123!",
    "DemoAdmin2026!",
    "Admin@2026!",
    "NeuroProctor2026!",
    "Admin123!",
    "Password123!",
    "samina123",
    "Admin2026",
    "password",
    "admin",
]

print("Testing candidates against backup hash...")
matched = None
for c in candidates:
    try:
        if bcrypt.checkpw(c.encode(), pw_hash.encode()):
            matched = c
            print(f"MATCH FOUND: {c}")
            break
    except Exception as e:
        print("Error checking:", e)
        break

if not matched:
    print("No simple match found. Hash is securely preserved.")
