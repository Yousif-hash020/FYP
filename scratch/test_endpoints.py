import urllib.request, json

req = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/auth/login',
    data=json.dumps({'email': 'admin.samina@demo.neuroproctor.edu', 'password': 'SaminaSecure#9872!'}).encode(),
    headers={'Content-Type': 'application/json'}
)
resp = urllib.request.urlopen(req)
cookie = resp.headers.get('Set-Cookie')
print('Login status:', resp.status)

# Now GET /api/v1/exams
req2 = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/exams',
    headers={'Cookie': cookie}
)
resp2 = urllib.request.urlopen(req2)
data = json.loads(resp2.read().decode())
print('Exams count:', len(data['items']))
if data['items']:
    first_exam = data['items'][0]
    eid = first_exam['id']
    print('First exam:', eid, first_exam['title'], first_exam['start_at'])
    
    # Try reading details
    req3 = urllib.request.Request(
        f'http://127.0.0.1:8000/api/v1/exams/{eid}',
        headers={'Cookie': cookie}
    )
    print('Read exam status:', urllib.request.urlopen(req3).status)
    
    # Try enrollments
    try:
        req4 = urllib.request.Request(
            f'http://127.0.0.1:8000/api/v1/exams/{eid}/enrollments',
            headers={'Cookie': cookie}
        )
        print('Enrollments status:', urllib.request.urlopen(req4).status)
        print('Enrollments body:', urllib.request.urlopen(req4).read().decode())
    except Exception as e:
        print('Enrollments error:', e)

    # Try invigilators
    try:
        req5 = urllib.request.Request(
            f'http://127.0.0.1:8000/api/v1/exams/{eid}/invigilators',
            headers={'Cookie': cookie}
        )
        print('Invigilators status:', urllib.request.urlopen(req5).status)
        print('Invigilators body:', urllib.request.urlopen(req5).read().decode())
    except Exception as e:
        print('Invigilators error:', e)

# Also check GET /api/v1/group-sessions
req6 = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/group-sessions',
    headers={'Cookie': cookie}
)
resp6 = urllib.request.urlopen(req6)
gdata = json.loads(resp6.read().decode())
print('Group sessions count:', len(gdata))
if gdata:
    first_gs = gdata[0]
    print('First GS:', first_gs['session_code'], first_gs['title'], 'invig:', first_gs['primary_invigilator_name'], 'duty:', first_gs['assignment_status'], 'session status:', first_gs['status'])
