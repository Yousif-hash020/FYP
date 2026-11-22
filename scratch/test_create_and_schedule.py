import urllib.request, json
from datetime import datetime, timedelta, timezone

# 1. Login
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/auth/login',
    data=json.dumps({'email': 'admin.samina@demo.neuroproctor.edu', 'password': 'SaminaSecure#9872!'}).encode(),
    headers={'Content-Type': 'application/json'}
)
resp = urllib.request.urlopen(req)
cookie = resp.headers.get('Set-Cookie')

# 2. Get CSRF token
csrf_req = urllib.request.Request('http://127.0.0.1:8000/api/v1/auth/csrf', headers={'Cookie': cookie})
csrf_data = json.loads(urllib.request.urlopen(csrf_req).read().decode())
csrf_token = csrf_data['csrf_token']
print('CSRF token obtained:', bool(csrf_token))

# 3. Get Courses, Students, Invigilators
courses = json.loads(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/v1/group-sessions/courses', headers={'Cookie': cookie})).read().decode())
students = json.loads(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/v1/group-sessions/students?limit=5', headers={'Cookie': cookie})).read().decode())
invigilators = json.loads(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/v1/group-sessions/invigilators?active_only=true', headers={'Cookie': cookie})).read().decode())

print(f'Found {len(courses)} courses, {len(students)} students, {len(invigilators)} active invigilators.')
selected_course = courses[0]
selected_invig = invigilators[0]
selected_students = [s['id'] for s in students[:3]]

# 4. Schedule a test exam 3 days from now
start_dt = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0)
end_dt = start_dt + timedelta(hours=2)

create_payload = {
    'course_id': selected_course['id'],
    'title': f'Unified Exam & Session Test {int(datetime.now().timestamp())}',
    'scheduled_start': start_dt.isoformat(),
    'scheduled_end': end_dt.isoformat(),
    'primary_invigilator_id': selected_invig['id'],
    'student_ids': selected_students,
    'timezone': 'Asia/Karachi',
    'room_location': 'Computer Lab 4B'
}

req_create = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/group-sessions/create-and-schedule',
    data=json.dumps(create_payload).encode(),
    headers={
        'Content-Type': 'application/json',
        'Cookie': cookie,
        'X-CSRF-Token': csrf_token
    }
)

resp_create = urllib.request.urlopen(req_create)
print('Create & Schedule response status:', resp_create.status)
created_sess = json.loads(resp_create.read().decode())
print('Created session code:', created_sess['session_code'], 'title:', created_sess['title'])
print('Linked exam_id:', created_sess['exam_id'], 'invig:', created_sess['primary_invigilator_name'])
print('Session status:', created_sess['status'], 'Duty status:', created_sess['assignment_status'])
print('Participants enrolled:', created_sess['participant_count'])

# 5. Test schedule editing
sess_id = created_sess["id"]
edit_start = start_dt + timedelta(hours=1)
edit_end = end_dt + timedelta(hours=1)
req_edit = urllib.request.Request(
    f'http://127.0.0.1:8000/api/v1/group-sessions/{sess_id}/schedule',
    data=json.dumps({
        'scheduled_start': edit_start.isoformat(),
        'scheduled_end': edit_end.isoformat(),
        'room_location': 'Hall C - Main Auditorium'
    }).encode(),
    headers={
        'Content-Type': 'application/json',
        'Cookie': cookie,
        'X-CSRF-Token': csrf_token
    },
    method='PATCH'
)
resp_edit = urllib.request.urlopen(req_edit)
print('Schedule update response status:', resp_edit.status)
updated_sess = json.loads(resp_edit.read().decode())
print('Updated room:', updated_sess['room_location'], 'duration:', updated_sess['duration_minutes'])
