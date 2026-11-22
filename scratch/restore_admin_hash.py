import sqlite3

conn_bak = sqlite3.connect('artifacts/neuroproctor_persistent.db.bak')
cur_bak = conn_bak.cursor()
cur_bak.execute("SELECT password_hash, updated_at FROM admin_credentials WHERE email LIKE '%samina%'")
orig_hash, orig_updated_at = cur_bak.fetchone()
conn_bak.close()

conn_cur = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cur_cur = conn_cur.cursor()
cur_cur.execute(
    "UPDATE admin_credentials SET password_hash = ?, updated_at = ? WHERE email LIKE '%samina%'",
    (orig_hash, orig_updated_at)
)
conn_cur.commit()
conn_cur.close()

print("Admin Samina password hash successfully restored from backup.")
