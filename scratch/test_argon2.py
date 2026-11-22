import sqlite3
import sys

sys.path.insert(0, "apps/api/src")
from neuroproctor.modules.identity.passwords import verify_password

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db.bak')
cur = conn.cursor()
cur.execute("SELECT email, password_hash FROM admin_credentials WHERE email LIKE '%samina%'")
email, pw_hash = cur.fetchone()
conn.close()

for c in ["AdminSamina@2026!", "SaminaSecure#9872!"]:
    print(c, verify_password(c, pw_hash))
