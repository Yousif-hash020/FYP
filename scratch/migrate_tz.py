import sqlite3

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cursor = conn.cursor()

cursor.execute('PRAGMA table_info(group_sessions)')
cols = [r[1] for r in cursor.fetchall()]
if 'timezone' not in cols:
    cursor.execute("ALTER TABLE group_sessions ADD COLUMN timezone VARCHAR(64) DEFAULT 'UTC'")
    print('Added timezone column to group_sessions')
else:
    print('group_sessions already has timezone column')

cursor.execute('PRAGMA table_info(demo_exams)')
exam_cols = [r[1] for r in cursor.fetchall()]
if 'timezone' not in exam_cols:
    cursor.execute("ALTER TABLE demo_exams ADD COLUMN timezone VARCHAR(64) DEFAULT 'UTC'")
    print('Added timezone column to demo_exams')
else:
    print('demo_exams already has timezone column')

conn.commit()
conn.close()
