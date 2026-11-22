import asyncio
import json
from playwright.async_api import async_playwright

async def reproduce_reports():
    print("=== REPRODUCING REPORTS PAGE ERROR ===")
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)
        context = await browser.new_context(viewport={"width": 1366, "height": 768})
        page = await context.new_page()

        # Capture console and network
        failed_requests = []
        page.on("console", lambda msg: print(f"[CONSOLE {msg.type}]: {msg.text}"))
        async def on_response(response):
            if response.status >= 400:
                body = ""
                try:
                    body = await response.text()
                except Exception:
                    pass
                failed_requests.append({
                    "url": response.url,
                    "status": response.status,
                    "method": response.request.method,
                    "body": body
                })
        page.on("response", on_response)

        # 1. Login
        print("Logging in...")
        await page.goto("http://127.0.0.1:5173/login", wait_until="networkidle")
        await page.fill('input[type="email"]', "admin.samina@demo.neuroproctor.edu")
        await page.fill('input[type="password"]', "Password123!")
        await page.click('button[type="submit"]')
        await page.wait_for_timeout(2000)
        print("Logged in successfully.")

        # 2. Go to Reports
        print("Navigating to /app/reports...")
        await page.goto("http://127.0.0.1:5173/app/reports", wait_until="networkidle")
        await page.wait_for_timeout(1000)

        # 3. Check dropdown
        select = page.locator('#report-exam')
        options = await select.locator('option').all_inner_texts()
        print(f"Exam options in select: {options}")

        option_values = await select.locator('option').evaluate_all(
            "opts => opts.map(o => ({ value: o.value, text: o.innerText }))"
        )
        print(f"Option values: {json.dumps(option_values, indent=2)}")

        for opt in option_values:
            val = opt["value"]
            if not val:
                continue
            print(f"\n--- Testing selection: {opt['text']} (value={val}) ---")
            await select.select_option(val)
            await page.wait_for_timeout(2000)

            # Check for error in DOM
            alerts = page.locator('[role="alert"]')
            alert_count = await alerts.count()
            if alert_count > 0:
                for i in range(alert_count):
                    txt = await alerts.nth(i).inner_text()
                    print(f"!!! ALERT DETECTED on page: {txt}")
            else:
                print("No alert detected.")

        print("\n=== SUMMARY OF FAILED HTTP REQUESTS ===")
        for req in failed_requests:
            print(f"FAILED: {req['method']} {req['url']} -> {req['status']}")
            print(f"Response: {req['body']}\n")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(reproduce_reports())
