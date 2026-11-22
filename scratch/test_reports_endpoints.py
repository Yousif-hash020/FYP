import asyncio
import httpx
import json

async def test_api():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000/api/v1") as client:
        # 1. Login as Admin
        login_res = await client.post("/auth/login", json={
            "email": "admin.samina@demo.neuroproctor.edu",
            "password": "Password123!"
        })
        print(f"Login status: {login_res.status_code}")
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        cookies = login_res.cookies

        # 2. Test GET /reports/dashboard-stats
        print("\n--- Testing GET /reports/dashboard-stats ---")
        dash_res = await client.get("/reports/dashboard-stats", cookies=cookies)
        print(f"Status: {dash_res.status_code}")
        print("Data:", json.dumps(dash_res.json(), indent=2))
        assert dash_res.status_code == 200

        # 3. Test GET /reports/exams/{exam_id} for CS101
        print("\n--- Testing GET /reports/exams/{cs101_id} ---")
        exam_res = await client.get("/reports/exams/132bff63-7e81-4469-bdb5-3c417179e790", cookies=cookies)
        print(f"Status: {exam_res.status_code}")
        print("Data:", json.dumps(exam_res.json(), indent=2))
        assert exam_res.status_code == 200, f"Exam report failed: {exam_res.text}"

        # 4. Test GET /reports/sessions/GS-CS101-01 (SCHEDULED)
        print("\n--- Testing GET /reports/sessions/GS-CS101-01 (SCHEDULED) ---")
        s1 = await client.get("/reports/sessions/GS-CS101-01", cookies=cookies)
        print(f"Status: {s1.status_code}")
        s1_data = s1.json()
        print(f"Classification: {s1_data.get('report_classification')}")
        print(f"Status message: {s1_data.get('status_message')}")
        print(f"Registered candidates: {s1_data.get('registered_candidates_count')}")
        assert s1.status_code == 200

        # 5. Test GET /reports/sessions/GS-CS401-01 (LIVE)
        print("\n--- Testing GET /reports/sessions/GS-CS401-01 (LIVE) ---")
        s2 = await client.get("/reports/sessions/GS-CS401-01", cookies=cookies)
        print(f"Status: {s2.status_code}")
        s2_data = s2.json()
        print(f"Classification: {s2_data.get('report_classification')}")
        print(f"Status message: {s2_data.get('status_message')}")
        print(f"Elapsed mins: {s2_data.get('elapsed_duration_minutes')}")
        assert s2.status_code == 200

        # 6. Test GET /reports/sessions/GS-MTH101-01 (COMPLETED)
        print("\n--- Testing GET /reports/sessions/GS-MTH101-01 (COMPLETED) ---")
        s3 = await client.get("/reports/sessions/GS-MTH101-01", cookies=cookies)
        print(f"Status: {s3.status_code}")
        s3_data = s3.json()
        print(f"Classification: {s3_data.get('report_classification')}")
        print(f"Status message: {s3_data.get('status_message')}")
        print(f"AI Monitoring: {json.dumps(s3_data.get('ai_monitoring'), indent=2)}")
        print(f"Incidents count: {len(s3_data.get('incidents', []))}")
        print(f"Candidates count: {len(s3_data.get('candidates', []))}")
        assert s3.status_code == 200

        # 7. Test GET /reports/sessions/GS-PHY101-01 (CANCELLED)
        print("\n--- Testing GET /reports/sessions/GS-PHY101-01 (CANCELLED) ---")
        s4 = await client.get("/reports/sessions/GS-PHY101-01", cookies=cookies)
        print(f"Status: {s4.status_code}")
        s4_data = s4.json()
        print(f"Classification: {s4_data.get('report_classification')}")
        print(f"Status message: {s4_data.get('status_message')}")
        print(f"Cancellation reason: {s4_data.get('cancellation_reason')}")
        print(f"Canceled before monitoring: {s4_data.get('canceled_before_monitoring')}")
        assert s4.status_code == 200

        print("\n✓ ALL BACKEND REPORT ENDPOINTS RETURNED 200 OK!")

if __name__ == "__main__":
    asyncio.run(test_api())
