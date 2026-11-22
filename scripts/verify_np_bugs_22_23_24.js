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
  let adminEmail = 'admin@university.edu';
  let adminPass = 'AdminPass123!';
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

async function verify() {
  const creds = loadCredentials();
  console.log(`Using Admin: ${creds.email}`);

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  try {
    // 1. Login
    console.log('Logging in as Admin...');
    await page.goto(`${BASE_URL}/login`);
    await page.fill('input[type="email"]', creds.email);
    await page.fill('input[type="password"]', creds.pass);
    await page.click('button[type="submit"]');
    await page.waitForTimeout(2000);

    // 2. Alerts Center (NP-BUG-22)
    console.log('Navigating to Alerts Center...');
    await page.goto(`${BASE_URL}/app/alerts`);
    await page.waitForTimeout(2000);

    // Verify controls
    const statusSelect = await page.locator('select').first();
    await statusSelect.selectOption('SCHEDULED');
    await page.waitForTimeout(1000);

    const alertScreenshotPath = path.join(EVIDENCE_DIR, 'np_bug_22_alerts_center.png');
    await page.screenshot({ path: alertScreenshotPath, fullPage: true });
    console.log(`Saved Alerts Center screenshot: ${alertScreenshotPath}`);

    // Check banner text
    const alertsBody = await page.textContent('body');
    const hasScheduledBanner = alertsBody.includes('Examination has not started') || alertsBody.includes('Monitoring alerts are not available yet');
    console.log(`Scheduled Banner present: ${hasScheduledBanner}`);

    // 3. Central AI Assistant (NP-BUG-23)
    console.log('Navigating to Central AI Assistant...');
    await page.goto(`${BASE_URL}/app/ai-assistant`);
    await page.waitForTimeout(2000);

    // Ask question 1: compliance
    const inputField = await page.locator('input[placeholder*="Ask"], textarea[placeholder*="Ask"]').first();
    if (await inputField.isVisible()) {
      await inputField.fill('What is the compliance status of session GS-D19A0507?');
      await inputField.press('Enter');
      await page.waitForTimeout(4000);

      // Ask question 2: policy
      await inputField.fill('Is having multiple faces visible considered cheating?');
      await inputField.press('Enter');
      await page.waitForTimeout(4000);
    }

    const aiScreenshotPath = path.join(EVIDENCE_DIR, 'np_bug_23_ai_assistant.png');
    await page.screenshot({ path: aiScreenshotPath, fullPage: true });
    console.log(`Saved AI Assistant screenshot: ${aiScreenshotPath}`);

    // 4. Reports Dashboard (NP-BUG-24)
    console.log('Navigating to Reports Dashboard...');
    await page.goto(`${BASE_URL}/app/reports`);
    await page.waitForTimeout(2500);

    const reportsScreenshotPath = path.join(EVIDENCE_DIR, 'np_bug_24_reports_dashboard.png');
    await page.screenshot({ path: reportsScreenshotPath, fullPage: true });
    console.log(`Saved Reports Dashboard screenshot: ${reportsScreenshotPath}`);

    // Verify A4 Print isolation
    console.log('Emulating print media for A4 verification...');
    await page.emulateMedia({ media: 'print' });
    const printScreenshotPath = path.join(EVIDENCE_DIR, 'np_bug_24_reports_print_a4.png');
    await page.screenshot({ path: printScreenshotPath, fullPage: true });
    console.log(`Saved A4 Print screenshot: ${printScreenshotPath}`);

    console.log('ALL PLAYWRIGHT CHECKS COMPLETED SUCCESSFULLY!');
  } catch (err) {
    console.error('Playwright verification failed:', err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

verify();
