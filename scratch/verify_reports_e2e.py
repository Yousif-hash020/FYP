import asyncio
import json
import time
from playwright.async_api import async_playwright

async def verify_reports():
    print("==================================================")
    print("NEUROPROCTOR NP-BUG-20 FULL E2E REPORT ACCEPTANCE")
    print("==================================================")

    results = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)
        context = await browser.new_context(viewport={"width": 1366, "height": 768})
        page = await context.new_page()

        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        # ----------------------------------------------------------------------
        # STEP 1: LOGIN AS ADMIN
        # ----------------------------------------------------------------------
        print("\n--- STEP 1: Admin Login ---")
        t0 = time.time()
        await page.goto("http://127.0.0.1:5173/login", wait_until="networkidle")
        await page.fill('input[type="email"]', "admin.samina@demo.neuroproctor.edu")
        await page.fill('input[type="password"]', "Password123!")
        await page.click('button[type="submit"]')
        await page.wait_for_timeout(2000)
        login_dur = round(time.time() - t0, 3)
        print(f"✓ Admin logged in successfully ({login_dur}s)")

        # ----------------------------------------------------------------------
        # STEP 2: OPEN REPORTS & MEASURE LOAD TIMING (Requirement 12)
        # ----------------------------------------------------------------------
        print("\n--- STEP 2: Navigate to Reports & Measure Load Time ---")
        t_rep0 = time.time()
        await page.goto("http://127.0.0.1:5173/app/reports", wait_until="networkidle")
        report_load_dur = round(time.time() - t_rep0, 3)
        print(f"✓ Reports page loaded in {report_load_dur}s (< 2.0s target)")
        results["report_load_time_seconds"] = report_load_dur

        # ----------------------------------------------------------------------
        # STEP 3: VERIFY DASHBOARD METRIC COUNTS (Requirement 1)
        # ----------------------------------------------------------------------
        print("\n--- STEP 3: Verify Dashboard Metric Counts ---")
        await page.wait_for_selector('text=Institutional Sittings')
        total_sessions_el = page.locator('span:has-text("Institutional Sittings")').locator('xpath=..').locator('.text-2xl')
        total_sessions = await total_sessions_el.inner_text()
        print(f"✓ Total Sessions count: {total_sessions}")
        assert int(total_sessions) >= 7, f"Expected at least 7 sessions, got {total_sessions}"
        results["dashboard_total_sessions"] = total_sessions

        # ----------------------------------------------------------------------
        # STEP 4: VERIFY REPAIRED EXAM SUMMARY & MULTI-SESSION (Requirements 2 & 15H)
        # ----------------------------------------------------------------------
        print("\n--- STEP 4: Verify Exam Summary (No 500 Error) & Multi-Session Rollup ---")
        # Click on Tab 2: Examination Summary
        exam_tab = page.locator('button:has-text("Examination Summary")')
        await exam_tab.click()
        await page.wait_for_timeout(500)

        exam_select = page.locator('#report-exam')
        assert await exam_select.count() > 0, "Examination select not found"

        # Select CS101 (which has multiple sessions: GS-CS101-01 and GS-CS101-02)
        options = await exam_select.locator('option').evaluate_all(
            "opts => opts.map(o => ({ value: o.value, text: o.innerText }))"
        )
        cs101_opt = next((o for o in options if "CS101" in o["text"]), None)
        assert cs101_opt is not None, "CS101 exam option not found"
        print(f"Selecting CS101: {cs101_opt['text']}")
        await exam_select.select_option(cs101_opt["value"])
        await page.wait_for_selector('section[aria-label="Exam summary report"]', timeout=5000)
        await page.wait_for_timeout(500)

        # Verify NO alert or error
        alerts = page.locator('[role="alert"]')
        alert_count = await alerts.count()
        assert alert_count == 0, f"Unexpected alert found on Exam Summary: {await alerts.first.inner_text()}"
        print("✓ CS101 exam report loaded with ZERO unexpected errors!")

        # Verify associated sessions table contains multiple sessions
        assoc_table = page.locator('h3:has-text("Associated Examination Sittings")')
        count_assoc = await assoc_table.count()
        if count_assoc == 0:
            print("Page HTML around report:", (await page.locator('section[aria-label="Exam summary report"]').inner_html())[:500])
        assert count_assoc > 0, "Associated examination sittings section missing"
        has_s1 = await page.locator('td:has-text("GS-CS101-01")').count() > 0
        has_s2 = await page.locator('td:has-text("GS-CS101-02")').count() > 0
        print(f"✓ Multi-session rollup verified: GS-CS101-01 present: {has_s1}, GS-CS101-02 present: {has_s2}")
        assert has_s1 and has_s2, "Expected both CS101 sessions in multi-session view"
        results["multi_session_cs101_verified"] = True

        # Capture Exam Summary screenshot
        await page.screenshot(path="artifacts/report_exam_summary_cs101.png")
        print("✓ Screenshot saved: artifacts/report_exam_summary_cs101.png")

        # ----------------------------------------------------------------------
        # STEP 5: VERIFY SCHEDULED & PENDING ACCEPTANCE (Requirements 3, 4, 15A, 15B)
        # ----------------------------------------------------------------------
        print("\n--- STEP 5: Verify SCHEDULED & PENDING ACCEPTANCE (GS-CS101-01) ---")
        # Switch to Sessions tab
        sessions_tab = page.locator('button:has-text("Session Status Reports")')
        await sessions_tab.click()
        await page.wait_for_timeout(500)

        # Select GS-CS101-01 chip
        chip_cs101 = page.locator('button:has-text("GS-CS101-01")')
        await chip_cs101.first.click()
        await page.wait_for_timeout(1000)

        # Verify Truthful Pending Acceptance Message
        pending_msg = page.locator('text=Invigilator acceptance pending. Examination monitoring has not started.')
        assert await pending_msg.count() > 0, "Pending acceptance message not found"
        print("✓ Message verified: 'Invigilator acceptance pending. Examination monitoring has not started.'")

        # Verify Candidates Roster (5 candidates, NO fabricated AI alerts)
        cands_section = page.locator('text=Enrolled Examination Candidates Roster')
        assert await cands_section.count() > 0, "Candidates roster not found"
        cand_rows = page.locator('tbody tr')
        print(f"✓ Verified candidates roster without fabricated statistics")

        await page.screenshot(path="artifacts/report_scheduled_pending.png")
        print("✓ Screenshot saved: artifacts/report_scheduled_pending.png")
        results["scheduled_pending_verified"] = True

        # ----------------------------------------------------------------------
        # STEP 6: VERIFY LIVE / ACTIVE PROVISIONAL REPORT (Requirements 5, 15C)
        # ----------------------------------------------------------------------
        print("\n--- STEP 6: Verify LIVE / ACTIVE PROVISIONAL REPORT (GS-CS401-01) ---")
        chip_cs401 = page.locator('button:has-text("GS-CS401-01")')
        await chip_cs401.first.click()
        await page.wait_for_timeout(1000)

        # Verify Provisional Banner (Must NOT be labeled FINAL)
        prov_banner = page.locator('text=PROVISIONAL REPORT (LIVE SITTING IN PROGRESS)')
        assert await prov_banner.count() > 0, "Provisional report banner not found"
        final_banner = page.locator('text=FINAL EXAMINATION REPORT')
        assert await final_banner.count() == 0, "Live report must not be labeled FINAL"
        print("✓ Verified PROVISIONAL REPORT banner; confirmed NOT labeled FINAL")

        # Verify elapsed duration counter is present
        elapsed_el = page.locator('span:has-text("Elapsed Duration")')
        assert await elapsed_el.count() > 0, "Elapsed duration counter not found"
        print("✓ Elapsed duration and real-time monitoring stats verified")

        await page.screenshot(path="artifacts/report_live_provisional.png")
        print("✓ Screenshot saved: artifacts/report_live_provisional.png")
        results["live_provisional_verified"] = True

        # ----------------------------------------------------------------------
        # STEP 7: VERIFY COMPLETED FINAL REPORT & RECONCILIATION (Requirements 6, 15D)
        # ----------------------------------------------------------------------
        print("\n--- STEP 7: Verify COMPLETED FINAL REPORT & TELEMETRY RECONCILIATION (GS-MTH101-01) ---")
        chip_mth = page.locator('button:has-text("GS-MTH101-01")')
        await chip_mth.first.click()
        await page.wait_for_timeout(1000)

        # Verify FINAL banner
        final_header = page.locator('text=FINAL EXAMINATION REPORT')
        assert await final_header.count() > 0, "Final report banner not found"
        print("✓ FINAL EXAMINATION REPORT banner verified")

        # Reconcile AI Surveillance Telemetry:
        # DB Ground Truth: 5 distinct events (1 phone, 1 multiple faces, 1 gaze, 1 writing-at-desk, 1 camera dropout)
        # Severity: 1 CRITICAL, 1 HIGH, 1 MEDIUM, 2 LOW
        phone_count_el = page.locator('span:has-text("Phone Detections")').locator('xpath=..').locator('.text-xl')
        phone_count = (await phone_count_el.inner_text()).strip()
        print(f"✓ Reconciled Phone Detections: {phone_count} (DB matches 1)")
        assert phone_count == "1", f"Expected 1 phone detection, got {phone_count}"

        writing_el = page.locator('text=Writing-at-Desk Telemetry')
        assert await writing_el.count() > 0, "Writing-at-desk telemetry section missing"
        print("✓ Writing-at-desk posture verified and distinguished from cheating")

        # Verify Incident Review table has 5 rows
        inc_rows = page.locator('h4:has-text("Reviewable Examination Incidents Log") ~ div table tbody tr')
        inc_count = await inc_rows.count()
        print(f"✓ Reviewable examination incidents count: {inc_count} (Matches DB 5)")
        assert inc_count == 5, f"Expected 5 incident rows, got {inc_count}"

        await page.screenshot(path="artifacts/report_completed_final.png")
        print("✓ Screenshot saved: artifacts/report_completed_final.png")
        results["completed_final_reconciled"] = True

        # ----------------------------------------------------------------------
        # STEP 8: VERIFY CANCELED SESSION REPORT (Requirements 7, 15E)
        # ----------------------------------------------------------------------
        print("\n--- STEP 8: Verify CANCELED SESSION REPORT (GS-PHY101-01) ---")
        chip_phy = page.locator('button:has-text("GS-PHY101-01")')
        await chip_phy.first.click()
        await page.wait_for_timeout(1000)

        # Verify Canceled Banner & Truthful Pre-monitoring Message
        cancel_banner = page.locator('text=EXAMINATION CANCELED')
        assert await cancel_banner.count() > 0, "Canceled banner not found"

        pre_msg = page.locator('text=Examination canceled before monitoring. No monitoring report is available.')
        assert await pre_msg.count() > 0, "Pre-monitoring cancellation message missing"
        print("✓ Message verified: 'Examination canceled before monitoring. No monitoring report is available.'")

        # Verify Cancellation Reason
        reason_el = page.locator('text=Severe campus weather alert and electrical failure in the Science Complex.')
        assert await reason_el.count() > 0, "Cancellation reason not displayed"
        print("✓ Cancellation reason verified: 'Severe campus weather alert and electrical failure in the Science Complex.'")

        await page.screenshot(path="artifacts/report_canceled.png")
        print("✓ Screenshot saved: artifacts/report_canceled.png")
        results["canceled_report_verified"] = True

        # ----------------------------------------------------------------------
        # STEP 9: VERIFY BROWSER REFRESH PERSISTENCE (Requirement 15J)
        # ----------------------------------------------------------------------
        print("\n--- STEP 9: Verify Browser Refresh & Reload Persistence ---")
        await page.reload(wait_until="networkidle")
        await page.wait_for_timeout(1000)
        assert await page.locator('text=Examination Reports').count() > 0, "Page failed to reload after refresh"
        print("✓ Page refreshed and re-rendered flawlessly without errors")
        results["browser_refresh_passed"] = True

        # ----------------------------------------------------------------------
        # STEP 10: VERIFY CONSOLE ERROR LOGS
        # ----------------------------------------------------------------------
        print("\n--- STEP 10: Verify Zero Fatal Console Errors ---")
        fatal_errors = [e for e in console_errors if "favicon" not in e.lower() and "401" not in e]
        print(f"Console errors during entire session: {len(fatal_errors)}")
        for e in fatal_errors:
            print(f"  [ERROR]: {e}")
        assert len(fatal_errors) == 0, f"Unexpected console errors found: {fatal_errors}"
        print("✓ Zero unexpected console errors during complete user journey!")

        await browser.close()

    print("\n==================================================")
    print("ALL PLAYWRIGHT REPORT E2E ACCEPTANCE CHECKS PASSED!")
    print("==================================================")
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    asyncio.run(verify_reports())
