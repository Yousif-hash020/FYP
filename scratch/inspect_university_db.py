import sqlite3

conn = sqlite3.connect("artifacts/university_students.db")
c = conn.cursor()
tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print("Tables in university_students.db:", tables)
for t in tables:
    count = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    print(f"  {t}: {count} rows")

print("\n--- Students ---")
for r in c.execute("SELECT id, roll_number, full_name, email FROM university_students").fetchall():
    print(" ", r)

print("\n--- Photos ---")
for r in c.execute("SELECT upload_order_index, original_filename, relative_storage_path, pose_type, yaw_ratio, is_primary FROM university_student_photos ORDER BY upload_order_index").fetchall():
    print(" ", r)

print("\n--- Templates ---")
for r in c.execute("SELECT t.id, s.roll_number, t.model_name, t.l2_norm, t.det_score, t.template_status FROM university_face_templates t JOIN university_students s ON t.student_id = s.id").fetchall():
    print(" ", r)

print("\n--- Operational vs University Database Check ---")
for db_name in ["artifacts/university_students.db", "artifacts/neuroproctor_persistent.db"]:
    conn_chk = sqlite3.connect(db_name)
    tbl_cnt = conn_chk.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    print(f"  {db_name}: {tbl_cnt} tables")
