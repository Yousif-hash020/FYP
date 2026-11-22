import sqlite3

conn_bak = sqlite3.connect('artifacts/neuroproctor_persistent.db.bak')
cur_bak = conn_bak.cursor()

conn_cur = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cur_cur = conn_cur.cursor()

cur_bak.execute("SELECT id, course_code, title, duration_minutes, scheduled_start, scheduled_end, invigilator_id, invigilator_name, status FROM demo_exams ORDER BY id")
bak_exams = {r[0]: r for r in cur_bak.fetchall()}

cur_cur.execute("SELECT id, course_code, title, duration_minutes, scheduled_start, scheduled_end, invigilator_id, invigilator_name, status FROM demo_exams ORDER BY id")
cur_exams = {r[0]: r for r in cur_cur.fetchall()}

print(f"Total exams in bak: {len(bak_exams)}, in cur: {len(cur_exams)}")

diffs = []
for eid, r_bak in bak_exams.items():
    if eid not in cur_exams:
        print(f"Exam {eid} deleted in cur! {r_bak}")
    else:
        r_cur = cur_exams[eid]
        if r_bak != r_cur:
            print(f"Exam {eid} altered:")
            print(f"  BAK: {r_bak}")
            print(f"  CUR: {r_cur}")

for eid, r_cur in cur_exams.items():
    if eid not in bak_exams:
        print(f"Exam {eid} added in cur: {r_cur}")

conn_bak.close()
conn_cur.close()
