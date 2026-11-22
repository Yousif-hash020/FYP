from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.goto("http://127.0.0.1:5173/login")
    page.fill('input[type="email"]', "tariq.qa.test@demo.neuroproctor.edu")
    page.fill('input[type="password"]', "Password123!")
    page.click('button[type="submit"]')
    page.wait_for_url("**/app/**", timeout=10000)
    print("Invigilator logged in, URL:", page.url)
    
    page.goto("http://127.0.0.1:5173/app/sessions")
    page.wait_for_load_state("networkidle")
    print("Invigilator sessions page body text:\n", page.locator("body").inner_text()[:600])
    browser.close()
