import asyncio
from playwright.async_api import async_playwright

async def inspect():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel='msedge', headless=True)
        page = await browser.new_page()
        await page.goto('http://127.0.0.1:5173/login', wait_until='networkidle')
        await page.fill('input[type="email"]', 'admin.samina@demo.neuroproctor.edu')
        await page.fill('input[type="password"]', 'Password123!')
        await page.click('button[type="submit"]')
        await page.wait_for_timeout(2000)
        await page.goto('http://127.0.0.1:5173/app/admin/invigilators', wait_until='networkidle')
        await page.wait_for_timeout(1000)
        print('URL:', page.url)
        buttons = await page.locator('button').all_inner_texts()
        print('Buttons:', buttons)
        add_btn = page.locator('button:has-text("Add Invigilator Account")')
        print('add_btn count:', await add_btn.count())
        if await add_btn.count() > 0:
            await add_btn.first.click()
            await page.wait_for_timeout(1000)
            print('After click h3s:', await page.locator('h3').all_inner_texts())
            print('After click dialogs:', await page.locator('div[role="dialog"]').count())
            all_text = await page.locator('body').inner_text()
            print('Contains Add Invigilator:', 'Add Invigilator' in all_text)
            print('Snippet:\n', all_text[:500])
        await browser.close()

asyncio.run(inspect())
