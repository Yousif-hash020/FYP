const path = require('path');
const { chromium } = require(path.resolve(__dirname, '../apps/web/node_modules/@playwright/test'));
const fs = require('fs');

const BASE_URL = 'http://127.0.0.1:5173';
const SCREENSHOT_DIR = path.resolve(__dirname, '../artifacts/screenshots');

if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

async function verifyLiveMonitoringUI() {
  console.log('================================================================');
  console.log('NP-BUG-16: LIVE MONITORING REAL-TIME ALERTS PANEL PLAYWRIGHT UI TEST');
  console.log('================================================================\n');

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  const results = [];

  try {
    // Step 1: Login
    console.log('[*] Step 1: Authenticating Admin Samina...');
    await page.goto(`${BASE_URL}/login`);
    await page.fill('input[type="email"]', 'admin.samina@demo.neuroproctor.edu');
    await page.fill('input[type="password"]', 'SaminaSecure#9872!');
    await page.click('button[type="submit"]');
    await page.waitForTimeout(2500);

    const loggedIn = page.url().includes('/app');
    console.log(`    - Authenticated URL: ${page.url()} (Success: ${loggedIn})`);
    if (!loggedIn) throw new Error('Failed to log in as admin.');
    results.push({ check: 'Admin Authentication', pass: true });

    // Step 2: Navigate to Live Monitoring
    console.log('\n[*] Step 2: Navigating to Live Monitoring with active session...');
    const targetSessionId = '21c2ed155ecc442ab347267ddff05a33';
    await page.goto(`${BASE_URL}/app/live-monitoring?session=${targetSessionId}`);
    await page.waitForTimeout(3000);

    // Step 3: Verify Layout (Feeds 8-cols, Panel 4-cols)
    console.log('\n[*] Step 3: Verifying Responsive Layout & Side Panel...');
    const panelEl = await page.$('aside');
    const panelText = await page.textContent('body');
    const hasAlertsHeading = panelText.includes('Live Warnings Panel');
    console.log(`    - Live Warnings Panel Heading Present: ${hasAlertsHeading}`);
    results.push({ check: 'Live Warnings Panel Visible', pass: hasAlertsHeading });

    // Capture main layout screenshot
    const layoutPath = path.join(SCREENSHOT_DIR, 'np_bug_16_live_monitoring_layout.png');
    await page.screenshot({ path: layoutPath, fullPage: false });
    console.log(`    - Screenshot saved: ${layoutPath}`);

    // Step 4: Verify Alert Filter Tabs
    console.log('\n[*] Step 4: Testing Filter Tabs...');
    const allTab = await page.$('button:has-text("All")');
    const redTab = await page.$('button:has-text("Red")');
    const amberTab = await page.$('button:has-text("Amber")');
    const newTab = await page.$('button:has-text("New")');

    const tabsPresent = !!(allTab && redTab && amberTab && newTab);
    console.log(`    - All 4 Filter Tabs Present (All, Red, Amber, New): ${tabsPresent}`);
    results.push({ check: 'Alert Filter Tabs (All, Red, Amber, New)', pass: tabsPresent });

    // Click Red filter tab
    if (redTab) {
      await redTab.click();
      await page.waitForTimeout(800);
      console.log('    - Switched to Red filter tab successfully.');
    }
    // Switch back to All
    if (allTab) {
      await allTab.click();
      await page.waitForTimeout(800);
      console.log('    - Switched back to All filter tab.');
    }

    // Step 5: Verify Alert Cards & Actions (Acknowledge / Review)
    console.log('\n[*] Step 5: Inspecting Alert Cards & Testing Status Transitions...');
    const ackButtons = await page.$$('button:has-text("Acknowledge")');
    const reviewButtons = await page.$$('button:has-text("Review")');
    const evidenceButtons = await page.$$('button:has-text("Evidence")');

    console.log(`    - Found ${ackButtons.length} Acknowledge buttons, ${reviewButtons.length} Review buttons, ${evidenceButtons.length} Evidence buttons.`);
    results.push({
      check: 'Action Buttons on Alert Cards',
      pass: ackButtons.length > 0 || evidenceButtons.length > 0,
      details: `${ackButtons.length} Ack, ${reviewButtons.length} Review, ${evidenceButtons.length} Evidence`,
    });

    // Capture focused alerts panel screenshot
    const panelPath = path.join(SCREENSHOT_DIR, 'np_bug_16_alerts_panel.png');
    if (panelEl) {
      await panelEl.screenshot({ path: panelPath });
    } else {
      await page.screenshot({ path: panelPath });
    }
    console.log(`    - Screenshot saved: ${panelPath}`);

    // Test Acknowledge action
    if (ackButtons.length > 0) {
      console.log('    - Clicking Acknowledge button on first alert...');
      await ackButtons[0].click();
      await page.waitForTimeout(1000);
      const updatedBody = await page.textContent('body');
      const hasAckStatus = updatedBody.includes('ACKNOWLEDGED');
      console.log(`    - Status updated to ACKNOWLEDGED: ${hasAckStatus}`);
      results.push({ check: 'Acknowledge Action Status Transition', pass: hasAckStatus });
    }

    // Step 6: Test Evidence Inspection Modal
    console.log('\n[*] Step 6: Testing Evidence Modal Snapshot Viewer...');
    const freshEvidenceButtons = await page.$$('button:has-text("Evidence")');
    if (freshEvidenceButtons.length > 0) {
      console.log('    - Clicking Evidence button...');
      await freshEvidenceButtons[0].click();
      await page.waitForTimeout(1000);

      const modalHeading = await page.$('text="AI Biometric Evidence Snapshot"');
      const hasModal = !!modalHeading;
      console.log(`    - Evidence Review Modal Opened: ${hasModal}`);
      results.push({ check: 'Evidence Review Modal (AI Biometric Evidence Snapshot)', pass: hasModal });

      // Capture modal screenshot
      const modalPath = path.join(SCREENSHOT_DIR, 'np_bug_16_evidence_modal.png');
      await page.screenshot({ path: modalPath });
      console.log(`    - Screenshot saved: ${modalPath}`);

      // Dismiss modal
      const dismissBtn = await page.$('button:has-text("Dismiss View")');
      if (dismissBtn) {
        await dismissBtn.click();
        await page.waitForTimeout(500);
        console.log('    - Dismissed evidence modal cleanly.');
      }
    }

    // Step 7: Summary of UI checks
    console.log('\n================================================================');
    console.log('UI VERIFICATION SUMMARY:');
    console.log('================================================================');
    let allPassed = true;
    for (const r of results) {
      const mark = r.pass ? '✅ PASS' : '❌ FAIL';
      console.log(`${mark} ${r.check}${r.details ? ' (' + r.details + ')' : ''}`);
      if (!r.pass) allPassed = false;
    }

    return allPassed;
  } catch (err) {
    console.error('UI Test Execution Error:', err);
    return false;
  } finally {
    await browser.close();
  }
}

verifyLiveMonitoringUI().then((passed) => {
  console.log(`\nFinal Playwright UI Verification Exit: ${passed ? 'SUCCESS' : 'FAILURE'}`);
  process.exit(passed ? 0 : 1);
});
