from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.goto("http://127.0.0.1:5173/login")
    page.fill('input[type="email"]', "admin.samina@demo.neuroproctor.edu")
    page.fill('input[type="password"]', "SaminaSecure#9872!")
    page.click('button[type="submit"]')
    page.wait_for_url("**/app/**", timeout=10000)
    
    page.goto("http://127.0.0.1:5173/app/sessions")
    page.wait_for_selector("text=GS-ISOLATED-EDIT-01", timeout=10000)
    
    parent = page.locator("text=GS-ISOLATED-EDIT-01").locator("xpath=ancestor::div[contains(@class, 'border')][1]")
    edit_btn = parent.locator("button:has-text('Edit')")
    edit_btn.click()
    
    page.wait_for_selector("text=Edit Examination Session", timeout=5000)
    print("Modal opened successfully!")
    
    modal = page.locator("div[aria-label='Edit Examination Session']")
    inputs = modal.locator("input").all()
    print(f"Modal has {len(inputs)} input elements.")
    for i in inputs:
        print("  input:", i.get_attribute("type"), "| placeholder:", i.get_attribute("placeholder"), "| val:", i.input_value())
        
    selects = modal.locator("select").all()
    print(f"Modal has {len(selects)} select elements.")
    for s in selects:
        opts = [o.inner_text().strip() for o in s.locator("option").all()[:4]]
        print("  select options:", opts)
        
    browser.close()
