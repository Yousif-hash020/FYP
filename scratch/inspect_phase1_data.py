import sqlite3

con = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cur = con.cursor()

print('=== GROUP SESSIONS ===')
cur.execute('SELECT id, session_code, title, exam_id, status, assignment_status, scheduled_start FROM group_sessions')
for row in cur.fetchall():
    print(row)

print('\n=== DEMO EXAMS ===')
cur.execute('SELECT id, course_id, course_code, title, duration_minutes, status FROM demo_exams')
for row in cur.fetchall():
    print(row)

print('\n=== DEMO COURSES ===')
cur.execute('SELECT id, code, name, department FROM demo_courses')
for row in cur.fetchall():
    print(row)

print('\n=== TABLE ROW COUNTS ===')
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cur.fetchall()]
for t in ['group_sessions', 'demo_exams', 'demo_courses', 'demo_students', 'demo_invigilators', 'student_session_events', 'demo_ai_events', 'demo_sessions', 'exam_session_attendance', 'session_lifecycle_events', 'alert_records']:
    if t in tables:
        cur.execute(f'SELECT count(*) FROM {t}')
        print(f'{t}: {cur.fetchone()[0]}')
    else:
        print(f'{t}: TABLE NOT FOUND')

print('\n=== CHECK GS-D19A0507 OR SIMILAR SESSIONS ===')
cur.execute("SELECT id, session_code, title, exam_id, status FROM group_sessions WHERE session_code LIKE '%D19%' OR title LIKE '%AI301%' OR title LIKE '%Machine Learning%'")
for row in cur.fetchall():
    print('GS:', row)

cur.execute("SELECT id, course_id, course_code, title FROM demo_exams WHERE title LIKE '%AI301%' OR title LIKE '%Machine Learning%' OR course_code LIKE '%AI%'")
for row in cur.fetchall():
    print('Exam:', row)

print('\n=== CHECK 502 OCCURRENCES ===')
for t in ['student_session_events', 'demo_ai_events', 'demo_sessions']:
    if t in tables:
        cur.execute(f'SELECT count(*) FROM {t}')
        cnt = cur.fetchone()[0]
        print(f'{t} count: {cnt}')
