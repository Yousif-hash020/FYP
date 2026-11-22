import sqlite3

conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
c = conn.cursor()

c.execute("SELECT id, full_name, email, department, staff_number FROM demo_invigilators")
print("demo_invigilators:")
for r in c.fetchall():
    print(r)

c.execute("SELECT id, invigilator_id, full_name, email, role, status FROM invigilator_credentials")
print("\ninvigilator_credentials:")
for r in c.fetchall():
    print(r)
