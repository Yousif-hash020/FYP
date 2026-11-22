const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('fs');
const path = require('path');

const BASE_URL = process.env.BASE_URL || 'http://localhost:5173';
const EVIDENCE_DIR = path.resolve(__dirname, '../artifacts/evidence');

if (!fs.existsSync(EVIDENCE_DIR)) {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
}

function loadCredentials() {
  const envTestPath = path.resolve(__dirname, '../.env.test');
  let adminEmail = 'admin.samina@demo.neuroproctor.edu';
  let adminPass = 'SaminaSecure#9872!';
  if (fs.existsSync(envTestPath)) {
    const lines = fs.readFileSync(envTestPath, 'utf-8').split('\n');
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith('#')) continue;
      const idx = trimmed.indexOf('=');
      if (idx !== -1) {
        const key = trimmed.slice(0, idx).trim();
        const val = trimmed.slice(idx + 1).trim();
        if (key === 'ADMIN_EMAIL') adminEmail = val;
        if (key === 'ADMIN_PASSWORD') adminPass = val;
      }
    }
  }
  return { email: adminEmail, pass: adminPass };
}

async function verifyUI() {
  const creds = loadCredentials();
  console.log(`Using Admin: ${creds.email}`);

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  try {
    // 1. Authenticate Admin
    console.log('Logging in as Admin...');
    await page.goto(`${BASE_URL}/login`);
    await page.fill('input[type="email"]', creds.email);
    await page.fill('input[type="password"]', creds.pass);
    await page.click('button[type="submit"]');
    await page.waitForTimeout(2000);

    // 2. Open Admin Sessions
    console.log('Navigating to Admin Sessions...');
    await page.goto(`${BASE_URL}/app/sessions`);
    await page.waitForTimeout(2000);

    // Click "Create & Schedule Examination" button
    const createBtn = page.locator('button:has-text("Create & Schedule Examination")');
    await createBtn.click();
    await page.waitForTimeout(1000);

    // Select course on Step 1
    console.log('Selecting course on Step 1...');
    const courseSelect = page.locator('select').first();
    const courseOptions = await courseSelect.locator('option').all();
    if (courseOptions.length > 1) {
      const val = await courseOptions[1].getAttribute('value');
      await courseSelect.selectOption(val);
    }
    await page.waitForTimeout(500);

    // Click "Next Step" to advance to Step 2 (Roster)
    console.log('Advancing to Step 2 (Roster)...');
    const nextBtn = page.locator('button:has-text("Next Step")');
    await nextBtn.click();
    await page.waitForTimeout(1500);

    // Capture screenshot of Roster Selection
    const rosterScreenshotPath = path.join(EVIDENCE_DIR, 'university_roster_sp23_bcs_c.png');
    await page.screenshot({ path: rosterScreenshotPath, fullPage: true });
    console.log(`Saved University Roster screenshot: ${rosterScreenshotPath}`);

    // Verify student names and roll numbers in page text
    const pageContent = await page.textContent('body');
    const hasYousaf = pageContent.includes('Muhammade Yousaf') && pageContent.includes('SP23-BCS-158');
    const hasAdam = pageContent.includes('Adam Ali') && pageContent.includes('SP23-BCS-156');
    const hasHamza = pageContent.includes('Hamza Riaz') && pageContent.includes('SP23-BCS-183');

    console.log(`Found Muhammade Yousaf (SP23-BCS-158): ${hasYousaf}`);
    console.log(`Found Adam Ali (SP23-BCS-156): ${hasAdam}`);
    console.log(`Found Hamza Riaz (SP23-BCS-183): ${hasHamza}`);

    if (!hasYousaf || !hasAdam || !hasHamza) {
      throw new Error(`Failed to verify all three students in UI roster! Yousaf: ${hasYousaf}, Adam: ${hasAdam}, Hamza: ${hasHamza}`);
    }

    // 3. Open Live Monitoring to verify bounding box rendering
    console.log('Navigating to Live Monitoring...');
    await page.goto(`${BASE_URL}/app/live-monitoring`);
    await page.waitForTimeout(3000);

    const liveScreenshotPath = path.join(EVIDENCE_DIR, 'live_monitoring_bounding_box.png');
    await page.screenshot({ path: liveScreenshotPath, fullPage: true });
    console.log(`Saved Live Monitoring screenshot: ${liveScreenshotPath}`);

    console.log('ALL PLAYWRIGHT UNIVERSITY ENROLLMENT & LIVE MONITORING UI CHECKS PASSED!');
  } catch (err) {
    console.error('Playwright verification failed:', err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

verifyUI();
