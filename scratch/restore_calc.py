import sqlite3

bak_conn = sqlite3.connect("artifacts/neuroproctor_persistent.db.bak")
bak_c = bak_conn.cursor()
bak_c.execute("SELECT * FROM demo_exams WHERE id = '85b441fdb8894fd3a410f585b458fbd0'")
calc_row = bak_c.fetchone()
print("Calculus I row in backup:", calc_row)

conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
c = conn.cursor()
c.execute("SELECT id FROM demo_exams WHERE id = '85b441fdb8894fd3a410f585b458fbd0'")
if not c.fetchone() and calc_row:
    placeholders = ",".join(["?"] * len(calc_row))
    c.execute(f"INSERT INTO demo_exams VALUES ({placeholders})", calc_row)
    conn.commit()
    print("Calculus I restored to demo_exams successfully.")
