import urllib.request, json

# 1. Login as the assigned invigilator (Dr. Mustafa Ahmed -> invigilator.mustafa@demo.neuroproctor.edu)
# Let's verify password or login
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/v1/auth/login',
    data=json.dumps({'email': 'prof.mustafa@demo.neuroproctor.edu', 'password': 'ProctorSecure#9821!A'}).encode(),
    headers={'Content-Type': 'application/json'}
)
resp = urllib.request.urlopen(req)
cookie = resp.headers.get('Set-Cookie')
print('Invigilator login status:', resp.status)

# 2. Get CSRF token
csrf_req = urllib.request.Request('http://127.0.0.1:8000/api/v1/auth/csrf', headers={'Cookie': cookie})
csrf_data = json.loads(urllib.request.urlopen(csrf_req).read().decode())
csrf_token = csrf_data['csrf_token']

# 3. Get sessions assigned to this invigilator
req_sess = urllib.request.Request('http://127.0.0.1:8000/api/v1/group-sessions', headers={'Cookie': cookie})
sess_list = json.loads(urllib.request.urlopen(req_sess).read().decode())
print(f'Invigilator sees {len(sess_list)} assigned sessions.')

# Find the session we created (GS-EC0C4CA7)
target = next((s for s in sess_list if s['session_code'] == 'GS-EC0C4CA7'), None)
if target:
    print('Target session found:', target['session_code'], target['title'], 'Assignment status:', target['assignment_status'], 'Session status:', target['status'])
    # Accept duty
    tid = target["id"]
    req_accept = urllib.request.Request(
        f'http://127.0.0.1:8000/api/v1/group-sessions/{tid}/respond',
        data=json.dumps({'action': 'ACCEPT'}).encode(),
        headers={
            'Content-Type': 'application/json',
            'Cookie': cookie,
            'X-CSRF-Token': csrf_token
        }
    )
    resp_accept = urllib.request.urlopen(req_accept)
    accepted_data = json.loads(resp_accept.read().decode())
    print('Accept response status:', resp_accept.status)
    print('Accepted session assignment status:', accepted_data['assignment_status'])
    print('Accepted session STATUS remains:', accepted_data['status'])
else:
    print('Target session not found in invigilator list!')
