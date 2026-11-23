import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

ARTIFACTS_DIR = Path("artifacts")
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

ADMIN_EMAIL = "admin.samina@demo.neuroproctor.edu"
ADMIN_PASSWORD = "SaminaSecure#9872!"

INVIG_EMAIL = "yousaf@gmail.com"
INVIG_PASSWORD = "12345678"

BASE_URL = "http://localhost:5173"

async def run_verification():
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = await p.chromium.launch(channel="msedge", headless=True)
        
        # -------------------------------------------------------------------
        # 1. ADMIN DASHBOARD VERIFICATION
        # -------------------------------------------------------------------
        print("\n--- 1. TESTING ADMIN LOGIN & DASHBOARD ---")
        context_admin = await browser.new_context(viewport={"width": 1440, "height": 900})
        page_admin = await context_admin.new_page()
        
        await page_admin.goto(f"{BASE_URL}/login")
        await page_admin.wait_for_selector("input[type='email']")
        await page_admin.fill("input[type='email']", ADMIN_EMAIL)
        await page_admin.fill("input[type='password']", ADMIN_PASSWORD)
        await page_admin.click("button[type='submit']")
        
        # Wait for dashboard
        await page_admin.wait_for_url(f"{BASE_URL}/app/dashboard", timeout=15000)
        await page_admin.wait_for_selector("text=Institutional Examination Operations", timeout=10000)
        
        # Verify Admin content
        admin_overview_badge = await page_admin.locator("text=University Administration Overview").is_visible()
        inst_ops_heading = await page_admin.locator("text=Institutional Examination Operations").is_visible()
        kpi_students = await page_admin.locator("text=Total Students").is_visible()
        kpi_invigilators = await page_admin.locator("text=Active Invigilators").is_visible()
        invig_portal_badge = await page_admin.locator("text=Invigilator Portal").is_visible()
        
        print(f"  [Admin] 'University Administration Overview' visible: {admin_overview_badge}")
        print(f"  [Admin] 'Institutional Examination Operations' visible: {inst_ops_heading}")
        print(f"  [Admin] 'Total Students' KPI visible: {kpi_students}")
        print(f"  [Admin] 'Active Invigilators' KPI visible: {kpi_invigilators}")
        print(f"  [Admin] 'Invigilator Portal' NOT visible: {not invig_portal_badge}")
        
        # Verify Admin Sidebar links
        sidebar_exams = await page_admin.locator("nav a[href='/app/exams']").is_visible()
        sidebar_students = await page_admin.locator("nav a[href='/app/admin/students']").is_visible()
        sidebar_invigs = await page_admin.locator("nav a[href='/app/admin/invigilators']").is_visible()
        print(f"  [Admin Sidebar] 'Examinations' link: {sidebar_exams}")
        print(f"  [Admin Sidebar] 'Students' link: {sidebar_students}")
        print(f"  [Admin Sidebar] 'Invigilators' link: {sidebar_invigs}")
        
        # Capture Admin Screenshot
        admin_screenshot_path = ARTIFACTS_DIR / "admin_dashboard_verified.png"
        await page_admin.screenshot(path=str(admin_screenshot_path), full_page=True)
        print(f"  [Admin] Screenshot saved to: {admin_screenshot_path}")
        
        await context_admin.close()
        
        # -------------------------------------------------------------------
        # 2. INVIGILATOR DASHBOARD VERIFICATION
        # -------------------------------------------------------------------
        print("\n--- 2. TESTING INVIGILATOR LOGIN & DASHBOARD ---")
        context_invig = await browser.new_context(viewport={"width": 1440, "height": 900})
        page_invig = await context_invig.new_page()
        
        await page_invig.goto(f"{BASE_URL}/login")
        await page_invig.wait_for_selector("input[type='email']")
        await page_invig.fill("input[type='email']", INVIG_EMAIL)
        await page_invig.fill("input[type='password']", INVIG_PASSWORD)
        await page_invig.click("button[type='submit']")
        
        # Wait for dashboard
        await page_invig.wait_for_url(f"{BASE_URL}/app/dashboard", timeout=15000)
        await page_invig.wait_for_selector("text=My Examination Duties", timeout=10000)
        
        # Verify Invigilator content
        invig_badge = await page_invig.locator("text=Invigilator Portal").is_visible()
        duties_heading = await page_invig.locator("text=My Examination Duties").is_visible()
        welcome_user = await page_invig.locator("text=Muhammad Yousaf").first.is_visible()
        admin_overview_badge_invig = await page_invig.locator("text=University Administration Overview").is_visible()
        manage_exams_btn = await page_invig.locator("text=Manage exams").is_visible()
        exams_on_page_15 = await page_invig.locator("text=Exams on this page").is_visible()
        kpi_pending = await page_invig.locator("text=Pending Duties").is_visible()
        kpi_scheduled = await page_invig.locator("text=Scheduled Duties").is_visible()
        
        print(f"  [Invigilator] 'Invigilator Portal' badge visible: {invig_badge}")
        print(f"  [Invigilator] 'My Examination Duties' heading visible: {duties_heading}")
        print(f"  [Invigilator] 'Muhammad Yousaf' personalized text: {welcome_user}")
        print(f"  [Invigilator] 'University Administration Overview' NOT visible: {not admin_overview_badge_invig}")
        print(f"  [Invigilator] 'Manage exams' button NOT visible: {not manage_exams_btn}")
        print(f"  [Invigilator] 'Exams on this page' (15) NOT visible: {not exams_on_page_15}")
        print(f"  [Invigilator] 'Pending Duties' KPI visible: {kpi_pending}")
        print(f"  [Invigilator] 'Scheduled Duties' KPI visible: {kpi_scheduled}")
        
        # Verify Invigilator Sidebar links (MUST NOT have Admin links)
        sidebar_exams_invig = await page_invig.locator("nav a[href='/app/exams']").is_visible()
        sidebar_students_invig = await page_invig.locator("nav a[href='/app/admin/students']").is_visible()
        sidebar_invigs_invig = await page_invig.locator("nav a[href='/app/admin/invigilators']").is_visible()
        sidebar_duties_invig = await page_invig.locator("nav a[href='/app/sessions']").is_visible()
        sidebar_monitoring_invig = await page_invig.locator("nav a[href='/app/live-monitoring']").is_visible()
        
        print(f"  [Invigilator Sidebar] 'Examinations' NOT present: {not sidebar_exams_invig}")
        print(f"  [Invigilator Sidebar] 'Students' NOT present: {not sidebar_students_invig}")
        print(f"  [Invigilator Sidebar] 'Invigilators' NOT present: {not sidebar_invigs_invig}")
        print(f"  [Invigilator Sidebar] 'My Duties' present: {sidebar_duties_invig}")
        print(f"  [Invigilator Sidebar] 'Live Monitoring' present: {sidebar_monitoring_invig}")
        
        # Capture Invigilator Screenshot
        invig_screenshot_path = ARTIFACTS_DIR / "invigilator_dashboard_verified.png"
        await page_invig.screenshot(path=str(invig_screenshot_path), full_page=True)
        print(f"  [Invigilator] Screenshot saved to: {invig_screenshot_path}")
        
        # -------------------------------------------------------------------
        # 3. TEST REFRESH PERSISTENCE
        # -------------------------------------------------------------------
        print("\n--- 3. TESTING PAGE REFRESH PERSISTENCE ---")
        await page_invig.reload()
        await page_invig.wait_for_selector("text=My Examination Duties", timeout=10000)
        refreshed_duties = await page_invig.locator("text=My Examination Duties").is_visible()
        refreshed_admin_overview = await page_invig.locator("text=University Administration Overview").is_visible()
        print(f"  [Refresh] Remained on 'My Examination Duties': {refreshed_duties}")
        print(f"  [Refresh] 'University Administration Overview' still NOT visible: {not refreshed_admin_overview}")
        
        # -------------------------------------------------------------------
        # 4. TEST DIRECT URL PROTECTION (RBAC GUARDS)
        # -------------------------------------------------------------------
        print("\n--- 4. TESTING DIRECT URL ACCESS (RBAC) ---")
        # Invigilator trying to access /app/exams
        await page_invig.goto(f"{BASE_URL}/app/exams")
        await page_invig.wait_for_timeout(2000)
        current_url = page_invig.url
        blocked_from_exams = "/app/exams" not in current_url or await page_invig.locator("text=Access").is_visible()
        print(f"  [RBAC] Invigilator direct access to /app/exams blocked/redirected: {blocked_from_exams} (URL: {current_url})")
        
        # Invigilator trying to access /app/admin/students
        await page_invig.goto(f"{BASE_URL}/app/admin/students")
        await page_invig.wait_for_timeout(2000)
        current_url_students = page_invig.url
        blocked_from_students = "/app/admin/students" not in current_url_students or await page_invig.locator("text=Access").is_visible()
        print(f"  [RBAC] Invigilator direct access to /app/admin/students blocked/redirected: {blocked_from_students} (URL: {current_url_students})")
        
        await context_invig.close()
        await browser.close()
        print("\n--- VERIFICATION COMPLETED SUCCESSFULLY ---")

if __name__ == "__main__":
    asyncio.run(run_verification())
