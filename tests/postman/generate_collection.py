import json
import uuid

def make_req(name, method, path, headers=None, body=None, tests=None, prerequest=None):
    url_parts = [p for p in path.strip('/').split('/') if p]
    req = {
        'name': name,
        'request': {
            'method': method,
            'header': [],
            'url': {
                'raw': '{{base_url}}/' + path.lstrip('/'),
                'host': ['{{base_url}}'],
                'path': url_parts
            }
        },
        'response': []
    }
    if headers:
        for k, v in headers.items():
            req['request']['header'].append({'key': k, 'value': v, 'type': 'text'})
    if body is not None:
        req['request']['body'] = {
            'mode': 'raw',
            'raw': json.dumps(body, indent=2) if isinstance(body, (dict, list)) else str(body),
            'options': {'raw': {'language': 'json'}}
        }
        if not any(h['key'].lower() == 'content-type' for h in req['request']['header']):
            req['request']['header'].append({'key': 'Content-Type', 'value': 'application/json', 'type': 'text'})
    
    events = []
    if prerequest:
        events.append({
            'listen': 'prerequest',
            'script': {
                'type': 'text/javascript',
                'exec': prerequest if isinstance(prerequest, list) else prerequest.split('\n')
            }
        })
    if tests:
        events.append({
            'listen': 'test',
            'script': {
                'type': 'text/javascript',
                'exec': tests if isinstance(tests, list) else tests.split('\n')
            }
        })
    if events:
        req['event'] = events
    return req

admin_items = [
    make_req(
        '01 - Admin Valid Login',
        'POST',
        '/api/v1/auth/login',
        body={'email': '{{admin_email}}', 'password': '{{admin_password}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Authenticated as university_admin", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.status).to.eql("authenticated");',
            '    pm.expect(jsonData.user.role).to.eql("university_admin");',
            '    pm.environment.set("admin_session_token", pm.cookies.get("np_session") || "");',
            '    pm.environment.set("admin_csrf_token", jsonData.csrf_token || "");',
            '});'
        ]
    ),
    make_req(
        '02 - Admin Profile & Role Verification',
        'GET',
        '/api/v1/auth/me',
        headers={'Cookie': 'np_session={{admin_session_token}}', 'X-CSRF-Token': '{{admin_csrf_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Role is university_admin", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.role).to.eql("university_admin");',
            '});'
        ]
    ),
    make_req(
        '03 - Admin CSRF Token Verification',
        'GET',
        '/api/v1/auth/csrf',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("CSRF token present", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.csrf_token).to.be.a("string");',
            '    pm.expect(jsonData.csrf_token.length).to.be.above(10);',
            '});'
        ]
    ),
    make_req(
        '04 - Admin Dashboard KPIs',
        'GET',
        '/api/v1/reports/dashboard-stats',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("KPI fields valid", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data).to.have.property("total_candidates");',
            '    pm.expect(data).to.have.property("completed_sessions");',
            '});'
        ]
    ),
    make_req(
        '05 - Admin Invigilator Management - Directory List',
        'GET',
        '/api/v1/invigilators',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Directory list contains invigilators", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.items).to.be.an("array");',
            '    pm.expect(data.total).to.be.above(0);',
            '});'
        ]
    ),
    make_req(
        '06 - Admin University Student DB - Batches',
        'GET',
        '/api/v1/university/batches',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Batches list includes SP23", function () {',
            '    var data = pm.response.json();',
            '    var codes = data.map(function(b) { return b.batch_code; });',
            '    pm.expect(codes).to.include("SP23");',
            '});'
        ]
    ),
    make_req(
        '07 - Admin University Student DB - Enrolled Candidates',
        'GET',
        '/api/v1/university/roster?batch=SP23&program=BCS&section=C',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Section C students verified", function () {',
            '    var data = pm.response.json();',
            '    var rolls = (data.students || []).map(function(s) { return s.roll_number; });',
            '    pm.expect(rolls).to.include("SP23-BCS-158");',
            '    pm.expect(rolls).to.include("SP23-BCS-156");',
            '    pm.expect(rolls).to.include("SP23-BCS-183");',
            '});'
        ]
    ),
    make_req(
        '08 - Admin Group Sessions - Query Completed GS-8D040E98',
        'GET',
        '/api/v1/group-sessions/GS-8D040E98',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Session GS-8D040E98 is COMPLETED", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.session_code).to.eql("GS-8D040E98");',
            '    pm.expect(data.status).to.eql("COMPLETED");',
            '});'
        ]
    ),
    make_req(
        '09 - Admin Reports - Authoritative 15-Point AI Report GS-8D040E98',
        'POST',
        '/api/v1/ai/reports/generate?session_code=GS-8D040E98',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Report grounded in persistent DB", function () {',
            '    var rep = pm.response.json();',
            '    pm.expect(rep.session_code).to.eql("GS-8D040E98");',
            '    pm.expect(rep.scope).to.eql("session_level");',
            '    pm.expect(rep.registered_candidates_count).to.eql(3);',
            '    pm.expect(rep.verified_attendance_count).to.eql(3);',
            '    pm.expect(rep.phone_detection.detected).to.be.true;',
            '    pm.expect(rep.phone_detection.incident_count).to.eql(4);',
            '    pm.expect(rep.overall_compliance_score === null || rep.overall_compliance_score === undefined).to.be.true;',
            '    pm.expect(rep.compliance_assessment).to.include("Pending Human Review");',
            '    pm.expect(rep.human_review_status).to.eql("PENDING");',
            '});'
        ]
    ),
    make_req(
        '09B - Admin Reports - Student Specific Report SP23-BCS-158',
        'POST',
        '/api/v1/ai/reports/generate?session_code=GS-8D040E98&student_number=SP23-BCS-158',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Student specific report isolated", function () {',
            '    var rep = pm.response.json();',
            '    pm.expect(rep.session_code).to.eql("GS-8D040E98");',
            '    pm.expect(rep.scope).to.eql("student_specific");',
            '    pm.expect(rep.student_info.student_number).to.eql("SP23-BCS-158");',
            '    pm.expect(rep.student_info.full_name).to.eql("Muhammade Yousaf");',
            '    pm.expect(rep.overall_compliance_score === null || rep.overall_compliance_score === undefined).to.be.true;',
            '    pm.expect(rep.compliance_assessment).to.include("Pending Human Review");',
            '});'
        ]
    ),
    make_req(
        '10 - Admin Reports - Session Summary GS-8D040E98',
        'POST',
        '/api/v1/ai/reports/session-summary?session_code=GS-8D040E98',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Session summary events verified", function () {',
            '    var sum = pm.response.json();',
            '    pm.expect(sum.total_events).to.eql(6);',
            '    pm.expect(sum.critical_events).to.eql(6);',
            '    pm.expect(sum.human_review_status).to.eql("PENDING");',
            '    pm.expect(sum.overall_compliance_score === null || sum.overall_compliance_score === undefined).to.be.true;',
            '    pm.expect(sum.compliance_assessment).to.include("Pending Human Review");',
            '});'
        ]
    ),
    make_req(
        '11 - Admin AI Assistant - Grounded Query',
        'POST',
        '/api/v1/ai/chat',
        headers={'Cookie': 'np_session={{admin_session_token}}', 'Content-Type': 'application/json'},
        body={'message': 'Explain any critical alerts for GS-8D040E98'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("AI answer is grounded in authentic session data", function () {',
            '    var chat = pm.response.json();',
            '    pm.expect(chat.is_grounded).to.be.true;',
            '    pm.expect(chat.answer).to.include("GS-8D040E98");',
            '});'
        ]
    ),
    make_req(
        '12 - Admin Auth - Invalid Login Returns 401',
        'POST',
        '/api/v1/auth/login',
        body={'email': 'admin.samina@demo.neuroproctor.edu', 'password': 'WrongPassword999!'},
        tests=[
            'pm.test("Status code is 401", function () {',
            '    pm.response.to.have.status(401);',
            '});',
            'pm.test("Code is INVALID_CREDENTIALS", function () {',
            '    var err = pm.response.json();',
            '    pm.expect(err.code).to.eql("INVALID_CREDENTIALS");',
            '});'
        ]
    )
]

invig_items = [
    make_req(
        '01 - Invigilator Valid Login',
        'POST',
        '/api/v1/auth/login',
        body={'email': '{{invig_email}}', 'password': '{{invig_password}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Authenticated as invigilator", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.status).to.eql("authenticated");',
            '    pm.expect(jsonData.user.role).to.eql("invigilator");',
            '    pm.environment.set("invig_session_token", pm.cookies.get("np_session") || "");',
            '    pm.environment.set("invig_csrf_token", jsonData.csrf_token || "");',
            '});'
        ]
    ),
    make_req(
        '02 - Invigilator Profile & Role Verification',
        'GET',
        '/api/v1/auth/me',
        headers={'Cookie': 'np_session={{invig_session_token}}', 'X-CSRF-Token': '{{invig_csrf_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Role is invigilator", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.role).to.eql("invigilator");',
            '});'
        ]
    ),
    make_req(
        '03 - Invigilator Duties - List Assigned Examinations',
        'GET',
        '/api/v1/group-sessions',
        headers={'Cookie': 'np_session={{invig_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Duties returned as array", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data).to.be.an("array");',
            '});'
        ]
    ),
    make_req(
        '04 - Invigilator RBAC Isolation - Denied Admin Directory',
        'GET',
        '/api/v1/invigilators',
        headers={'Cookie': 'np_session={{invig_session_token}}'},
        tests=[
            'pm.test("Status code is 403 Forbidden", function () {',
            '    pm.response.to.have.status(403);',
            '});'
        ]
    ),
    make_req(
        '05 - Invigilator RBAC Isolation - Denied Student DB Management',
        'GET',
        '/api/v1/group-sessions/students',
        headers={'Cookie': 'np_session={{invig_session_token}}'},
        tests=[
            'pm.test("Status code is 403 Forbidden", function () {',
            '    pm.response.to.have.status(403);',
            '});'
        ]
    )
]

integration_items = [
    make_req(
        '01 - Admin Authenticates For Session Scheduling',
        'POST',
        '/api/v1/auth/login',
        body={'email': '{{admin_email}}', 'password': '{{admin_password}}'},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Active session context is admin", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.user.role).to.eql("university_admin");',
            '    pm.environment.set("admin_session_token", pm.cookies.get("np_session") || "");',
            '    pm.environment.set("admin_csrf_token", jsonData.csrf_token || "");',
            '});'
        ]
    ),
    make_req(
        '02 - Admin Creates Isolated Scheduled Examination',
        'POST',
        '/api/v1/group-sessions/create-and-schedule',
        headers={'Cookie': 'np_session={{admin_session_token}}', 'X-CSRF-Token': '{{admin_csrf_token}}'},
        prerequest=[
            'var uniqueOffset = 30 + Math.floor((Date.now() % 500000) / 10);',
            'var start = new Date(Date.now() + uniqueOffset * 3600 * 1000).toISOString();',
            'var end = new Date(Date.now() + (uniqueOffset + 1) * 3600 * 1000).toISOString();',
            'pm.environment.set("dyn_sched_start", start);',
            'pm.environment.set("dyn_sched_end", end);'
        ],
        body={
            'course_id': '{{course_id}}',
            'title': 'Postman Cross-Role Lifecycle Verification',
            'scheduled_start': '{{dyn_sched_start}}',
            'scheduled_end': '{{dyn_sched_end}}',
            'primary_invigilator_id': '{{invigilator_id}}',
            'student_ids': ['{{student_id}}'],
            'room_location': 'Hall Postman-01'
        },
        tests=[
            'pm.test("Status code is 201 Created", function () {',
            '    pm.response.to.have.status(201);',
            '});',
            'pm.test("Session initialized in SCHEDULED and PENDING state", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.status).to.eql("SCHEDULED");',
            '    pm.expect(data.assignment_status).to.eql("PENDING");',
            '    pm.environment.set("test_group_session_id", data.id);',
            '    pm.environment.set("test_group_session_code", data.session_code);',
            '});'
        ]
    ),
    make_req(
        '03 - Invigilator Authenticates For Duty Inspection',
        'POST',
        '/api/v1/auth/login',
        body={'email': '{{invig_email}}', 'password': '{{invig_password}}'},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Active session context is invigilator", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.user.role).to.eql("invigilator");',
            '    pm.environment.set("invig_session_token", pm.cookies.get("np_session") || "");',
            '    pm.environment.set("invig_csrf_token", jsonData.csrf_token || "");',
            '});'
        ]
    ),
    make_req(
        '04 - Invigilator Inspects Pending Duty',
        'GET',
        '/api/v1/group-sessions/{{test_group_session_id}}',
        headers={'Cookie': 'np_session={{invig_session_token}}'},
        tests=[
            'pm.test("Status code is 200", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Assignment status is PENDING", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.assignment_status).to.eql("PENDING");',
            '});'
        ]
    ),
    make_req(
        '05 - Early Start Prohibited Before Duty Acceptance',
        'POST',
        '/api/v1/group-sessions/{{test_group_session_id}}/start',
        headers={'Cookie': 'np_session={{invig_session_token}}', 'X-CSRF-Token': '{{invig_csrf_token}}'},
        body={},
        tests=[
            'pm.test("Status code is 400 Bad Request", function () {',
            '    pm.response.to.have.status(400);',
            '});',
            'pm.test("Code is DUTY_NOT_ACCEPTED", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.code).to.eql("DUTY_NOT_ACCEPTED");',
            '});'
        ]
    ),
    make_req(
        '06 - Invigilator Accepts Examination Duty',
        'POST',
        '/api/v1/group-sessions/{{test_group_session_id}}/respond',
        headers={'Cookie': 'np_session={{invig_session_token}}', 'X-CSRF-Token': '{{invig_csrf_token}}'},
        body={'action': 'ACCEPT'},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Duty accepted successfully", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.assignment_status).to.eql("ACCEPTED");',
            '});'
        ]
    ),
    make_req(
        '07 - Early Start Prohibited (>15m Window)',
        'POST',
        '/api/v1/group-sessions/{{test_group_session_id}}/start',
        headers={'Cookie': 'np_session={{invig_session_token}}', 'X-CSRF-Token': '{{invig_csrf_token}}'},
        body={},
        tests=[
            'pm.test("Status code is 400 Bad Request", function () {',
            '    pm.response.to.have.status(400);',
            '});',
            'pm.test("Code is EARLY_START_PROHIBITED", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.code).to.eql("EARLY_START_PROHIBITED");',
            '});'
        ]
    ),
    make_req(
        '08 - Admin Authenticates To Advance Schedule',
        'POST',
        '/api/v1/auth/login',
        body={'email': '{{admin_email}}', 'password': '{{admin_password}}'},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Admin context restored", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.user.role).to.eql("university_admin");',
            '    pm.environment.set("admin_session_token", pm.cookies.get("np_session") || "");',
            '    pm.environment.set("admin_csrf_token", jsonData.csrf_token || "");',
            '});'
        ]
    ),
    make_req(
        '09 - Admin Advances Schedule For Live Execution',
        'PATCH',
        '/api/v1/group-sessions/{{test_group_session_id}}/schedule',
        headers={'Cookie': 'np_session={{admin_session_token}}', 'X-CSRF-Token': '{{admin_csrf_token}}'},
        prerequest=[
            'var nowStart = new Date(Date.now() - 60000).toISOString();',
            'var nowEnd = new Date(Date.now() + 3600000).toISOString();',
            'pm.environment.set("live_sched_start", nowStart);',
            'pm.environment.set("live_sched_end", nowEnd);'
        ],
        body={
            'scheduled_start': '{{live_sched_start}}',
            'scheduled_end': '{{live_sched_end}}',
            'room_location': 'Hall Postman-01 Active'
        },
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});'
        ]
    ),
    make_req(
        '10 - Invigilator Authenticates To Conduct Live Session',
        'POST',
        '/api/v1/auth/login',
        body={'email': '{{invig_email}}', 'password': '{{invig_password}}'},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Invigilator context active", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.user.role).to.eql("invigilator");',
            '    pm.environment.set("invig_session_token", pm.cookies.get("np_session") || "");',
            '    pm.environment.set("invig_csrf_token", jsonData.csrf_token || "");',
            '});'
        ]
    ),
    make_req(
        '11 - Invigilator Starts Examination Session',
        'POST',
        '/api/v1/group-sessions/{{test_group_session_id}}/start',
        headers={'Cookie': 'np_session={{invig_session_token}}', 'X-CSRF-Token': '{{invig_csrf_token}}'},
        body={},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Session transitioned to LIVE", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.status).to.eql("LIVE");',
            '});'
        ]
    ),
    make_req(
        '12 - Invigilator Completes Examination Session',
        'POST',
        '/api/v1/group-sessions/{{test_group_session_id}}/finish',
        headers={'Cookie': 'np_session={{invig_session_token}}', 'X-CSRF-Token': '{{invig_csrf_token}}'},
        body={},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Session transitioned to COMPLETED", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.status).to.eql("COMPLETED");',
            '});'
        ]
    ),
    make_req(
        '13 - Admin Authenticates To Verify Completion',
        'POST',
        '/api/v1/auth/login',
        body={'email': '{{admin_email}}', 'password': '{{admin_password}}'},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Admin context verified", function () {',
            '    var jsonData = pm.response.json();',
            '    pm.expect(jsonData.user.role).to.eql("university_admin");',
            '    pm.environment.set("admin_session_token", pm.cookies.get("np_session") || "");',
            '    pm.environment.set("admin_csrf_token", jsonData.csrf_token || "");',
            '});'
        ]
    ),
    make_req(
        '14 - Admin Verifies Session is COMPLETED Everywhere',
        'GET',
        '/api/v1/group-sessions/{{test_group_session_id}}',
        headers={'Cookie': 'np_session={{admin_session_token}}'},
        tests=[
            'pm.test("Status code is 200 OK", function () {',
            '    pm.response.to.have.status(200);',
            '});',
            'pm.test("Session status verified as COMPLETED", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.status).to.eql("COMPLETED");',
            '});'
        ]
    ),
    make_req(
        '15 - Admin Immutability Guard: Reassignment Denied on Completed Session',
        'POST',
        '/api/v1/group-sessions/{{test_group_session_id}}/reassign',
        headers={'Cookie': 'np_session={{admin_session_token}}', 'X-CSRF-Token': '{{admin_csrf_token}}'},
        body={
            'new_invigilator_id': '{{invigilator_id}}',
            'reason': 'Automated Immutability Verification'
        },
        tests=[
            'pm.test("Status code is 409 Conflict", function () {',
            '    pm.response.to.have.status(409);',
            '});',
            'pm.test("Code is IMMUTABLE_SESSION_ASSIGNMENT", function () {',
            '    var data = pm.response.json();',
            '    pm.expect(data.code).to.eql("IMMUTABLE_SESSION_ASSIGNMENT");',
            '});'
        ]
    )
]

collection = {
    'info': {
        '_postman_id': str(uuid.uuid4()),
        'name': 'NeuroProctor Enterprise API Test Suite',
        'description': 'End-to-end API test collection covering Admin workflows, Invigilator workflows, and Cross-Role lifecycle integration in NeuroProctor.',
        'schema': 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json'
    },
    'item': [
        {
            'name': '01 - Admin Workflows',
            'item': admin_items
        },
        {
            'name': '02 - Invigilator Workflows',
            'item': invig_items
        },
        {
            'name': '03 - Cross-Role Lifecycle Integration',
            'item': integration_items
        }
    ]
}

with open('tests/postman/NeuroProctor.postman_collection.json', 'w', encoding='utf-8') as f:
    json.dump(collection, f, indent=2)

print('Postman collection successfully generated!')
