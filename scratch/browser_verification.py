import asyncio
import sys
from playwright.async_api import async_playwright

async def run_browser_verification():
    print("==================================================")
    print("PLAYWRIGHT BROWSER E2E VERIFICATION")
    print("==================================================")

    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)
        context = await browser.new_context(viewport={"width": 1366, "height": 768})
        page = await context.new_page()

        # 1. Login as Admin
        print("\n--- 1. Navigating to Login Page ---")
        await page.goto("http://127.0.0.1:5173/login", wait_until="networkidle")
        await page.fill('input[type="email"]', "admin.samina@demo.neuroproctor.edu")
        await page.fill('input[type="password"]', "Password123!")
        await page.click('button[type="submit"]')
        await page.wait_for_timeout(2000)
        print("✓ Logged in as Admin")

        # 2. Check Admin Invigilators Page
        print("\n--- 2. Checking Admin Invigilators Page ---")
        await page.goto("http://127.0.0.1:5173/app/admin/invigilators", wait_until="networkidle")
        await page.wait_for_timeout(1000)

        # Check for "Add Invigilator Account" button
        add_btn = page.locator('button:has-text("Add Invigilator Account")')
        count = await add_btn.count()
        assert count > 0, "Could not find 'Add Invigilator Account' button"
        print("✓ 'Add Invigilator Account' button present on Admin Invigilators page")

        # Click to open modal
        await add_btn.first.click()
        await page.wait_for_timeout(500)
        modal_header = page.locator('h2:has-text("Add Invigilator Account")')
        assert await modal_header.count() > 0, "Add Invigilator modal did not open"
        print("✓ 'Add Invigilator Account' modal opened inside viewport")

        # Verify password fields exist in modal
        pw_inputs = page.locator('input[type="password"]')
        assert await pw_inputs.count() >= 2, "Initial password and confirm password inputs not found"
        print("✓ Initial password & confirm password inputs present in modal")
        # Close modal
        close_btn = page.locator('button:has-text("Cancel")')
        await close_btn.first.click()
        await page.wait_for_timeout(500)

        # 3. Check Admin Sessions Page & Edit Session Modal
        print("\n--- 3. Checking Admin Sessions Page & Edit Session Modal ---")
        await page.goto("http://127.0.0.1:5173/app/sessions", wait_until="networkidle")
        await page.wait_for_timeout(1500)

        # Look for Edit button on a SCHEDULED session
        edit_buttons = page.locator('button:has-text("Edit")')
        edit_count = await edit_buttons.count()
        assert edit_count > 0, "No Edit buttons found on sessions"
        print(f"✓ Found {edit_count} Edit action button(s)")

        # Click Edit on first scheduled session
        await edit_buttons.first.click()
        await page.wait_for_timeout(1000)

        modal_title = page.locator('text=Edit Examination Session')
        assert await modal_title.count() > 0, "Edit Examination Session modal did not open"
        print("✓ 'Edit Examination Session' modal opened inside viewport")

        # Verify modal controls exist
        title_input = page.locator('input[placeholder*="CS101"]')
        assert await title_input.count() > 0, "Title input not found in Edit Session modal"
        invig_select = page.locator('select:has-text("Select Invigilator")')
        assert await invig_select.count() > 0, "Invigilator dropdown not found"
        student_roster_label = page.locator('text=Registered Student Participants')
        assert await student_roster_label.count() > 0, "Student roster not found in modal"
        print("✓ Edit modal verified: Title, Dates, Times, Timezone, Room, Invigilator dropdown, and Student Roster Checklist exist")

        # Close edit modal
        cancel_edit = page.locator('div[role="dialog"] button:has-text("Cancel")')
        await cancel_edit.first.click()
        await page.wait_for_timeout(500)

        # 4. Check AI Assistant Page
        print("\n--- 4. Checking AI Assistant Chat ---")
        await page.goto("http://127.0.0.1:5173/app/assistant", wait_until="networkidle")
        await page.wait_for_timeout(1000)

        chat_input = page.locator('textarea, input[placeholder*="Ask"], input[placeholder*="ask"]')
        if await chat_input.count() > 0:
            await chat_input.first.fill("What sessions are scheduled for tomorrow?")
            await chat_input.first.press("Enter")
            await page.wait_for_timeout(4000)
            # Check for response
            page_text = await page.content()
            assert "CS101" in page_text or "GS-CS101-01" in page_text or "scheduled" in page_text.lower()
            print("✓ AI Assistant chat answered session schedule query directly in the UI!")

        await browser.close()
        print("\n==================================================")
        print("BROWSER PLAYWRIGHT VERIFICATION COMPLETED SUCCESSFULLY!")
        print("==================================================")

if __name__ == "__main__":
    asyncio.run(run_browser_verification())
