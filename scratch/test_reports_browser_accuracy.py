import asyncio
import os
import time
from playwright.async_api import async_playwright

SCREENSHOT_DIR = "artifacts/reports_verification_screenshots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

async def verify_reports_page():
    print("=== STARTING PLAYWRIGHT VERIFICATION FOR NP-BUG-20 ACCURACY ===")
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)
        context = await browser.new_context(viewport={"width": 1366, "height": 768})
        page = await context.new_page()

        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        # 1. Login
        print("Navigating to login...")
        await page.goto("http://127.0.0.1:5173/login", wait_until="networkidle")
        await page.fill('input[type="email"]', "admin.samina@demo.neuroproctor.edu")
        await page.fill('input[type="password"]', "SaminaSecure#9872!")
        await page.click('button[type="submit"]')
        await page.wait_for_url("**/app/**", timeout=15000)
        print("✓ Admin logged in. URL:", page.url)

        # 2. Go to Reports
        print("Navigating to Reports page...")
        t0 = time.time()
        await page.goto("http://127.0.0.1:5173/app/reports", wait_until="networkidle")
        load_time = round(time.time() - t0, 3)
        print(f"✓ Reports page loaded in {load_time}s")

        await page.screenshot(path=f"{SCREENSHOT_DIR}/01_reports_page_initial.png")

        # Verify Dashboard cards
        await page.wait_for_selector("text=Institutional Sittings")
        print("✓ Found 'Institutional Sittings' card")

        # Check for any "Unexpected Error" banner
        has_error = await page.locator("role=alert").count()
        if has_error > 0:
            err_text = await page.locator("role=alert").inner_text()
            print("ALERT FOUND:", err_text)
            assert "Unexpected Error" not in err_text, f"Unexpected error on page: {err_text}"
        else:
            print("✓ No error alert displayed on Reports page.")

        # 3. Select Exam Report (CS101)
        print("Selecting examination CS101...")
        select_exam = page.locator("select#report-exam")
        await select_exam.wait_for(state="visible")
        # Select first available exam option
        options = await select_exam.locator("option").all()
        option_val = ""
        for opt in options:
            val = await opt.get_attribute("value")
            text = await opt.inner_text()
            if "CS101" in text or "Computing" in text:
                option_val = val
                break
        if not option_val and len(options) > 1:
            option_val = await options[1].get_attribute("value")

        print("Selecting exam value:", option_val)
        await select_exam.select_option(option_val)
        await page.wait_for_timeout(1500)
        await page.screenshot(path=f"{SCREENSHOT_DIR}/02_exam_summary_report.png")

        # Verify Exam Summary Report Loaded
        exam_report_heading = await page.locator("section[aria-label='Exam summary report'] h2").inner_text()
        print("✓ Exam summary report loaded for:", exam_report_heading)

        # 4. Switch to Sessions Tab
        print("Switching to Sessions Status Reports tab...")
        await page.click("button:has-text('Session Status Reports')")
        await page.wait_for_timeout(1000)
        await page.screenshot(path=f"{SCREENSHOT_DIR}/03_sessions_tab.png")

        # Verify sessions chip is present and select GS-CS101-01
        await page.wait_for_selector("text=GS-CS101-01")
        print("✓ Found session chip GS-CS101-01")
        await page.click("button:has-text('GS-CS101-01')")
        await page.wait_for_timeout(1500)
        await page.screenshot(path=f"{SCREENSHOT_DIR}/04_session_report_cs101.png")

        # Verify session report details
        sess_heading = await page.locator("#report-printable-area h2").inner_text()
        print("✓ Session report loaded for:", sess_heading)

        # Verify scheduled window / actual sitting metadata
        meta_text = await page.locator("#report-printable-area").inner_text()
        print("Schedule metadata excerpt:", meta_text[:300].replace("\n", " "))
        assert "Actual Sitting: Not recorded" in meta_text or "Not recorded" in meta_text, "Expected 'Not recorded' for unrecorded sitting"
        print("✓ 'Not recorded' verified for unrecorded actual sitting times")

        # Check console errors
        print("Console errors during session:", console_errors)
        assert len([e for e in console_errors if "Unexpected Error" in e]) == 0

        print("\n=== PLAYWRIGHT VERIFICATION COMPLETED SUCCESSFULLY ===")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(verify_reports_page())
