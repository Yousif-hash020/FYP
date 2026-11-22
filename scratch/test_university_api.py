import sys
sys.path.insert(0, ".")
sys.path.insert(0, "apps/api/src")
from fastapi.testclient import TestClient
from neuroproctor.main import app

client = TestClient(app)
res_login = client.post("/api/v1/auth/login", json={
    "email": "admin.samina@demo.neuroproctor.edu",
    "password": "SaminaSecure#9872!"
})
print("Login status:", res_login.status_code)
csrf = client.cookies.get("np_csrf") or res_login.json().get("csrf_token", "")
headers = {"X-CSRF-Token": csrf} if csrf else {}

r_batches = client.get("/api/v1/university/batches", headers=headers)
print("Batches:", r_batches.status_code, r_batches.json())

r_programs = client.get("/api/v1/university/programs", headers=headers)
print("Programs:", r_programs.status_code, r_programs.json())

r_sections = client.get("/api/v1/university/sections", headers=headers)
print("Sections:", r_sections.status_code, r_sections.json())

r_roster = client.get("/api/v1/university/roster?batch=SP23&program=BCS&section=C", headers=headers)
print("Roster status:", r_roster.status_code)
d = r_roster.json()
print(f"Total: {d.get('total_students')}, Enrolled: {d.get('face_enrolled_count')}, Pending: {d.get('pending_count')}")
for st in d.get("students", []):
    print(f"  {st['roll_number']} - {st['full_name']} | Enrolled: {st['face_enrolled']} | Templates: {st['template_count']}")
