import sqlite3
from neuroproctor.modules.demo_university.persistence import DatabaseManager

db = DatabaseManager.get_instance()
db.init_db()

conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
c = conn.cursor()
info = c.execute("PRAGMA table_info(exam_session_attendance)").fetchall()
print("exam_session_attendance columns:")
for col in info:
    print(f"  {col[1]}: {col[2]}")
