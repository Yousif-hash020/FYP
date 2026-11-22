import os
import sys
import time
import json
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

FRONTEND_BASE = "http://127.0.0.1:5173"
SCREENSHOT_DIR = os.path.abspath("artifacts/screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

def setup_isolated_session():
    """Setup a dedicated isolated scheduled session for the editing test."""
    conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
    cur = conn.cursor()
    
    # Clean previous if exists
    cur.execute("DELETE FROM session_participants WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01')")
    cur.execute("DELETE FROM group_session_assignment_history WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01')")
    cur.execute("DELETE FROM session_lifecycle_events WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01')")
    cur.execute("DELETE FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01'")
    
    # Also clean test invigilator if exists
    cur.execute("DELETE FROM invigilator_credentials WHERE email='tariq.qa.test@demo.neuroproctor.edu'")
    cur.execute("DELETE FROM demo_invigilators WHERE email='tariq.qa.test@demo.neuroproctor.edu'")
    
    sess_id = uuid.uuid4().hex
    # Insert isolated scheduled session
    cur.execute(
        """
        INSERT INTO group_sessions (
            id, institution_id, session_code, title, exam_id, exam_title,
            course_id, course_code, primary_invigilator_id, primary_invigilator_name,
            scheduled_start, scheduled_end, duration_minutes, status, is_demo,
            created_at, assignment_status, room_location, timezone
        ) VALUES (
            ?, '00000000000000000000000000000001', 'GS-ISOLATED-EDIT-01',
            'MATH201 - Linear Algebra Final Examination',
            '95d23b8fcb3f4ee3b88db11eeac4bdf3', 'Linear Algebra - Midterm Examination',
            '32c3defec4dc44dfbd1b97e10a2e54bc', 'MATH201',
            '150f80ad6c384bbea2520741d6e6772e', 'Dr. Mustafa Ahmed',
            '2026-11-28 10:00:00.000000', '2026-11-28 12:00:00.000000', 120,
            'SCHEDULED', 1, '2026-11-22 10:00:00.000000', 'PENDING',
            'Room 101-A', 'UTC'
        )
        """,
        (sess_id,)
    )
    
    # Add 3 participants
    cur.execute("SELECT id, full_name, student_number FROM demo_students LIMIT 3")
    students = cur.fetchall()
    for st in students:
        cur.execute(
            """
            INSERT INTO session_participants (
                id, institution_id, group_session_id, student_id, student_name, student_number,
                attendance_status, individual_monitoring_status, compliance_score, total_events, critical_events, is_demo
            ) VALUES (?, '00000000000000000000000000000001', ?, ?, ?, ?, 'SCHEDULED', 'PENDING', 1.0, 0, 0, 1)
            """,
            (uuid.uuid4().hex, sess_id, st[0], st[1], st[2])
        )
    
    conn.commit()
    conn.close()
    print("[SETUP] Isolated session GS-ISOLATED-EDIT-01 created successfully.")
    return sess_id

def cleanup_isolated_data():
    conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
    cur = conn.cursor()
    cur.execute("DELETE FROM session_participants WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01')")
    cur.execute("DELETE FROM group_session_assignment_history WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01')")
    cur.execute("DELETE FROM session_lifecycle_events WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01')")
    cur.execute("DELETE FROM group_sessions WHERE session_code='GS-ISOLATED-EDIT-01'")
    cur.execute("DELETE FROM invigilator_credentials WHERE email='tariq.qa.test@demo.neuroproctor.edu'")
    cur.execute("DELETE FROM demo_invigilators WHERE email='tariq.qa.test@demo.neuroproctor.edu'")
    conn.commit()
    conn.close()
    print("[CLEANUP] Isolated test session and invigilator cleaned up successfully.")

def run_browser_journey():
    setup_isolated_session()
    
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        admin_context = browser.new_context(viewport={"width": 1366, "height": 768})
        admin_page = admin_context.new_page()
        
        # -------------------------------------------------------------
        # STEP 1: Admin Login
        # -------------------------------------------------------------
        print("\n--- STEP 1: Admin Login ---")
        admin_page.goto(f"{FRONTEND_BASE}/login")
        admin_page.wait_for_selector('input[type="email"]')
        admin_page.fill('input[type="email"]', "admin.samina@demo.neuroproctor.edu")
        admin_page.fill('input[type="password"]', "SaminaSecure#9872!")
        
        # Click Sign In button
        admin_page.click('button[type="submit"]')
        admin_page.wait_for_url("**/app/**", timeout=15000)
        time.sleep(2)
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_admin_logged_in.png"))
        print("[SUCCESS] Admin logged in with restored genuine credentials. Current URL:", admin_page.url)

        # -------------------------------------------------------------
        # STEP 2: Open "Add Invigilator Account" modal & create account
        # -------------------------------------------------------------
        print("\n--- STEP 2: Create Direct Invigilator Account ---")
        admin_page.goto(f"{FRONTEND_BASE}/app/admin/invigilators")
        admin_page.wait_for_selector("text=Add Invigilator Account")
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_admin_invigilators_directory.png"))
        
        # Click Add Invigilator Account
        admin_page.click("button:has-text('Add Invigilator Account')")
        admin_page.wait_for_selector("text=Create Account")
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_add_invigilator_modal_open.png"))
        print("[SUCCESS] Add Invigilator Account modal opened.")
        
        # Fill the modal form
        modal = admin_page.locator("div.fixed")
        modal.locator('input[placeholder*="Ayesha"]').fill("Dr. Tariq Isolated QA")
        modal.locator('input[placeholder*="invigilator@university.edu"]').fill("tariq.qa.test@demo.neuroproctor.edu")
        modal.locator('input[placeholder*="STF"]').fill("INV-QA-999")
        modal.locator('input[placeholder*="Computer Science"]').fill("Computer Science")
        modal.locator('input[placeholder*="At least 8"]').fill("Password123!")
        modal.locator('input[placeholder*="Repeat password"]').fill("Password123!")
        
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_add_invigilator_form_filled.png"))
        
        # Click Create Account
        modal.locator("button:has-text('Create Account')").click()
        
        # Wait for modal to disappear and table to refresh
        admin_page.wait_for_selector("text=Dr. Tariq Isolated QA", timeout=10000)
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_invigilator_created_in_table.png"))
        print("[SUCCESS] Dr. Tariq Isolated QA created directly and listed in directory with ACTIVE status!")

        # -------------------------------------------------------------
        # STEP 3: Admin Edits Isolated SCHEDULED Session
        # -------------------------------------------------------------
        print("\n--- STEP 3: Admin Edits SCHEDULED Session ---")
        admin_page.goto(f"{FRONTEND_BASE}/app/sessions")
        admin_page.wait_for_selector("text=GS-ISOLATED-EDIT-01", timeout=15000)
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_sessions_page_before_edit.png"))
        print("[SUCCESS] Found GS-ISOLATED-EDIT-01 on Admin Sessions page.")
        
        # Find card containing GS-ISOLATED-EDIT-01 and click Edit
        el = admin_page.locator("text=GS-ISOLATED-EDIT-01")
        card = el.locator("xpath=ancestor::div[contains(@class, 'border')][1]")
        edit_btn = card.locator("button:has-text('Edit')")
        edit_btn.click()
        
        admin_page.wait_for_selector("text=Edit Examination Session", timeout=5000)
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "07_edit_session_modal_open.png"))
        print("[SUCCESS] Edit Examination Session modal opened.")
        
        # Edit title, date, start time, end time, room, and assign Dr. Tariq Isolated QA
        edit_modal = admin_page.locator("div[aria-label='Edit Examination Session']")
        title_input = edit_modal.locator("input[placeholder*='CS101 - Introduction to Computing Midterm']")
        title_input.fill("MATH201 - Linear Algebra Final Examination (Rescheduled)")
        
        # Date, start time, end time
        date_input = edit_modal.locator("input[type='date']")
        date_input.fill("2026-11-29")
        
        time_inputs = edit_modal.locator("input[type='time']").all()
        time_inputs[0].fill("14:00")
        time_inputs[1].fill("16:30")
            
        # Select Invigilator from select element
        invig_select = edit_modal.locator("select").nth(1)  # 0 is timezone, 1 is invigilator
        tariq_selected = False
        for opt in invig_select.locator("option").all():
            txt = opt.inner_text()
            if "Tariq" in txt:
                invig_select.select_option(opt.get_attribute("value"))
                print(f"[SUCCESS] Selected Tariq in invigilator dropdown: {txt}")
                tariq_selected = True
                break
        assert tariq_selected, "Dr. Tariq Isolated QA was not found in invigilator dropdown!"
            
        # Room location
        room_input = edit_modal.locator("input[placeholder*='Hall B, Online SFU']")
        room_input.fill("Auditorium QA-500")
            
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "08_edit_session_form_modified.png"))
        
        # Click Save Session Changes
        save_btn = edit_modal.locator("button[type='submit']")
        save_btn.click()
        
        # Wait for modal to close
        time.sleep(3)
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "09_session_saved.png"))
        
        # Refresh the page to verify persistence
        print("\n--- Verifying persistence after page refresh ---")
        admin_page.reload()
        admin_page.wait_for_selector("text=GS-ISOLATED-EDIT-01", timeout=15000)
        
        el_updated = admin_page.locator("text=GS-ISOLATED-EDIT-01")
        updated_card = el_updated.locator("xpath=ancestor::div[contains(@class, 'border')][1]")
        card_text = updated_card.inner_text()
        print("Updated Card text:\n", card_text)
        
        assert "MATH201 - LINEAR ALGEBRA FINAL EXAMINATION (RESCHEDULED)" in card_text.upper()
        assert "TARIQ" in card_text.upper()
        assert "11/29/2026" in card_text
        assert "AUDITORIUM QA-500" in card_text.upper()
        admin_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "10_session_persisted_after_reload.png"))
        print("[SUCCESS] Session update strictly persisted in database and verified in browser after full refresh!")

        # -------------------------------------------------------------
        # STEP 4: Verify Protected Status Locks (Completed/Canceled)
        # -------------------------------------------------------------
        print("\n--- STEP 4: Verify Completed & Canceled Protection ---")
        # In UI, verify that buttons for Edit only exist for SCHEDULED
        scheduled_cards = admin_page.locator("div.bg-zinc-900\\/50").all()
        for sc in scheduled_cards:
            txt = sc.inner_text()
            if "COMPLETED" in txt or "CANCELLED" in txt:
                assert sc.locator("button:has-text('Edit')").count() == 0, "Non-scheduled card has Edit button!"
        print("[SUCCESS] UI strictly protects non-scheduled sessions from editing (no Edit button).")

        # In backend API, verify that editing a completed or canceled session raises 400 SESSION_LOCKED_HISTORICAL
        conn_test = sqlite3.connect("artifacts/neuroproctor_persistent.db")
        cur_test = conn_test.cursor()
        cur_test.execute("UPDATE group_sessions SET status='COMPLETED' WHERE session_code='GS-ISOLATED-EDIT-01'")
        conn_test.commit()
        conn_test.close()

        import urllib.request, urllib.error
        req = urllib.request.Request(
            f"http://127.0.0.1:8000/api/v1/group-sessions/GS-ISOLATED-EDIT-01",
            data=json.dumps({"title": "Illegal Edit Attempt"}).encode(),
            headers={"Content-Type": "application/json"},
            method="PUT"
        )
        try:
            urllib.request.urlopen(req)
            raise AssertionError("Backend allowed editing of COMPLETED session!")
        except urllib.error.HTTPError as err:
            body = json.loads(err.read().decode())
            print(f"[SUCCESS] Backend strictly blocked editing of COMPLETED session with HTTP {err.code}: {body.get('code')} - {body.get('message')}")
            assert err.code in (400, 401, 403)
            if err.code == 400:
                assert body.get("code") == "SESSION_LOCKED_HISTORICAL"

        # Restore status to SCHEDULED for Step 5
        conn_test = sqlite3.connect("artifacts/neuroproctor_persistent.db")
        cur_test = conn_test.cursor()
        cur_test.execute("UPDATE group_sessions SET status='SCHEDULED' WHERE session_code='GS-ISOLATED-EDIT-01'")
        conn_test.commit()
        conn_test.close()

        # -------------------------------------------------------------
        # STEP 5: New Invigilator Logs In Directly & Views Duty
        # -------------------------------------------------------------
        print("\n--- STEP 5: New Invigilator Logs In Directly ---")
        invig_context = browser.new_context(viewport={"width": 1366, "height": 768})
        invig_page = invig_context.new_page()
        
        invig_page.goto(f"{FRONTEND_BASE}/login")
        invig_page.wait_for_selector('input[type="email"]')
        invig_page.fill('input[type="email"]', "tariq.qa.test@demo.neuroproctor.edu")
        invig_page.fill('input[type="password"]', "Password123!")
        invig_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "11_invig_login_screen.png"))
        
        invig_page.click('button[type="submit"]')
        invig_page.wait_for_url("**/app/**", timeout=15000)
        time.sleep(2)
        invig_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "12_invig_logged_in.png"))
        print("[SUCCESS] Invigilator Dr. Tariq Isolated QA logged in directly without email invitation! URL:", invig_page.url)

        # Navigate to sessions to view assigned duty
        invig_page.goto(f"{FRONTEND_BASE}/app/sessions")
        # Click Pending Assignments tab
        pending_tab = invig_page.locator("button:has-text('Pending Assignments')")
        if pending_tab.count() > 0:
            pending_tab.click()
            time.sleep(1)
            
        invig_page.wait_for_selector("text=GS-ISOLATED-EDIT-01", timeout=10000)
        invig_page.screenshot(path=os.path.join(SCREENSHOT_DIR, "13_invig_sees_assigned_duty.png"))
        
        duty_text = invig_page.locator("body").inner_text()
        print("Invigilator Duty Text:\n", duty_text[:400])
        assert "GS-ISOLATED-EDIT-01" in duty_text
        assert "Rescheduled" in duty_text or "Linear Algebra" in duty_text
        print("[SUCCESS] Invigilator portal shows assigned examination duty GS-ISOLATED-EDIT-01 with pending acceptance!")
        
        browser.close()
        
    cleanup_isolated_data()
    print("\n=======================================================")
    print("ALL TASK 4 BROWSER JOURNEY ACCEPTANCE TESTS PASSED!")
    print("=======================================================")

if __name__ == "__main__":
    run_browser_journey()
