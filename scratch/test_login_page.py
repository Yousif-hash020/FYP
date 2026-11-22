from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel='msedge', headless=True)
    page = browser.new_page()
    page.goto('http://127.0.0.1:5173/login')
    page.wait_for_selector('input[type="email"]', timeout=5000)
    print('Found input on /login! Title:', page.title())
    browser.close()
