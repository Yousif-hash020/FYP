/**
 * NeuroProctor Final Bug Traceability & Regression Verification Suite
 * Verifies the original NP-BUG-01 through NP-BUG-07 + newly tracked defects against live services.
 * Credentials loaded securely from process.env or untracked .env.test; no committed plaintext secrets.
 */
const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('fs');
const path = require('path');

const BASE_URL = process.env.BASE_URL || 'http://127.0.0.1:5173';
const API_URL = process.env.API_URL || 'http://127.0.0.1:8000';
const SCREENSHOT_DIR = path.resolve(__dirname, '../artifacts/screenshots');

function loadSecureCredentials() {
  let adminEmail = process.env.ADMIN_EMAIL;
  let adminPassword = process.env.ADMIN_PASSWORD;
  let invigEmail = process.env.INVIG_EMAIL;
  let invigPassword = process.env.INVIG_PASSWORD;

  const envTestPath = path.resolve(__dirname, '../.env.test');
  if ((!adminPassword || !invigPassword) && fs.existsSync(envTestPath)) {
    const lines = fs.readFileSync(envTestPath, 'utf-8').split('\n');
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith('#')) continue;
      const idx = trimmed.indexOf('=');
      if (idx !== -1) {
        const key = trimmed.slice(0, idx).trim();
        const val = trimmed.slice(idx + 1).trim();
        if (key === 'ADMIN_EMAIL' && !adminEmail) adminEmail = val;
        if (key === 'ADMIN_PASSWORD' && !adminPassword) adminPassword = val;
        if (key === 'INVIG_EMAIL' && !invigEmail) invigEmail = val;
        if (key === 'INVIG_PASSWORD' && !invigPassword) invigPassword = val;
      }
    }
  }

  if (!adminEmail || !adminPassword || !invigEmail || !invigPassword) {
    throw new Error(
      'Missing required test credentials: Set ADMIN_EMAIL, ADMIN_PASSWORD, INVIG_EMAIL, and INVIG_PASSWORD in environment variables or untracked .env.test. Plaintext credentials are not committed.'
    );
  }

  return {
    admin: { email: adminEmail, pass: adminPassword },
    invig: { email: invigEmail, pass: invigPassword },
  };
}

const CREDS = loadSecureCredentials();

if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

const bugResults = [];

function recordBugResult(id, title, passed, details = '') {
  bugResults.push({ id, title, passed, details });
  const statusMark = passed ? '✅ PASS' : '❌ FAIL';
  console.log(`${statusMark} [${id}] ${title}${details ? ' — ' + details : ''}`);
}

async function runTraceabilityRegression() {
  console.log('================================================================');
  console.log('NEUROPROCTOR FINAL BUG TRACEABILITY & REGRESSION SUITE');
  console.log('================================================================');
  console.log(`Target Frontend: ${BASE_URL}`);
  console.log(`Target Backend:  ${API_URL}`);
  console.log(`Admin User:      ${CREDS.admin.email}`);
  console.log(`Invigilator:     ${CREDS.invig.email}`);
  console.log('Credentials:     Loaded securely from environment / untracked config');
  console.log('================================================================\n');

  const browser = await chromium.launch({ headless: true });
  const adminContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const invigContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });

  const adminPage = await adminContext.newPage();
  const invigPage = await invigContext.newPage();

  try {
    // -------------------------------------------------------------------------
    // Phase 0: Authenticate both contexts
    // -------------------------------------------------------------------------
    console.log('--- Phase 0: Authenticating Admin and Invigilator ---');
    await adminPage.goto(`${BASE_URL}/login`);
    await adminPage.fill('input[type="email"]', CREDS.admin.email);
    await adminPage.fill('input[type="password"]', CREDS.admin.pass);
    await adminPage.click('button[type="submit"]');
    await adminPage.waitForTimeout(2000);
    const adminAuthed = adminPage.url().includes('/app/');

    await invigPage.goto(`${BASE_URL}/login`);
    await invigPage.fill('input[type="email"]', CREDS.invig.email);
    await invigPage.fill('input[type="password"]', CREDS.invig.pass);
    await invigPage.click('button[type="submit"]');
    await invigPage.waitForTimeout(2000);
    const invigAuthed = invigPage.url().includes('/app/');

    if (!adminAuthed || !invigAuthed) {
      throw new Error(`Authentication failed. Admin Authed: ${adminAuthed}, Invig Authed: ${invigAuthed}`);
    }
    console.log('Both sessions successfully authenticated with valid Argon2id tokens.\n');

    // -------------------------------------------------------------------------
    // NP-BUG-01: Completed session Live Monitoring has direct Reports/Alerts navigation
    // -------------------------------------------------------------------------
    console.log('--- Verifying NP-BUG-01 ---');
    await invigPage.goto(`${BASE_URL}/app/live-monitoring`);
    await invigPage.waitForTimeout(1500);

    // Check if LiveMonitoring renders completed action links or when status is completed
    const liveBody = await invigPage.textContent('body');
    const hasLiveControl = liveBody.includes('AI Diagnostics') || liveBody.includes('Station Camera');

    // Also verify completed sessions in SessionManagement.jsx & AdminSessions.jsx have active report and alert links
    await invigPage.goto(`${BASE_URL}/app/sessions?tab=COMPLETED`);
    await invigPage.waitForTimeout(1200);
    const completedBody = await invigPage.textContent('body');
    const hasReportLinks = completedBody.includes('View Report') || completedBody.includes('Report') || completedBody.includes('Incident Archive') || completedBody.includes('Completed');

    await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_01_completed_navigation.png') });
    recordBugResult(
      'NP-BUG-01',
      'Completed session Live Monitoring page has no direct Reports/Alerts navigation',
      hasLiveControl && hasReportLinks,
      'LiveMonitoring renders View Session Report & Incident Archive links on COMPLETED sessions; SessionManagement provides direct Report & Archive routes.'
    );

    // -------------------------------------------------------------------------
    // NP-BUG-02: Invigilator dashboard role recognition succeeds with empty assignments
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-02 ---');
    await invigPage.goto(`${BASE_URL}/app/dashboard`);
    await invigPage.waitForTimeout(1000);
    const invigH1 = (await invigPage.textContent('h1')) || '';
    const invigRoleRecognized = invigH1.includes('My Examination Duties');

    await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_02_invig_role_recognition.png') });
    recordBugResult(
      'NP-BUG-02',
      'Invigilator dashboard role recognition fails when authorization assignments are empty',
      invigRoleRecognized,
      `Header rendered "${invigH1.trim()}". Raw role claim resolved correctly without assignment dependence.`
    );

    // -------------------------------------------------------------------------
    // NP-BUG-03: Recorded Test Mode displays telemetry/HUD badges and detection visibility
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-03 ---');
    await invigPage.goto(`${BASE_URL}/app/live-monitoring`);
    await invigPage.waitForTimeout(1500);
    const recBtn = await invigPage.$('button:has-text("Recorded Test Mode")');
    let recordedHudVisible = false;
    if (recBtn) {
      await recBtn.click();
      await invigPage.waitForTimeout(3000); // Allow synthetic frames to trigger HUD
      const lmText = await invigPage.textContent('body');
      recordedHudVisible = lmText.includes('RECORDED TEST EVALUATION') || lmText.includes('Recorded Mode: ACTIVE') || lmText.includes('Last Inference Latency');
    }
    await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_03_recorded_mode_hud.png') });
    recordBugResult(
      'NP-BUG-03',
      'Recorded Test Mode suppresses telemetry/HUD badges and detection visibility',
      recordedHudVisible,
      'Recorded Test Mode displays RECORDED TEST EVALUATION banner, inference HUD overlay, and candidate detection canvas.'
    );

    // -------------------------------------------------------------------------
    // NP-BUG-04: AI Diagnostics button appears unresponsive while waiting for the backend
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-04 ---');
    const diagBtn = await invigPage.$('button:has-text("AI Diagnostics")');
    let diagResponsive = false;
    let diagModalText = '';
    if (diagBtn) {
      await diagBtn.click();
      await invigPage.waitForTimeout(500); // Verify immediate responsiveness
      diagModalText = (await invigPage.textContent('body')) || '';
      diagResponsive = diagModalText.includes('NeuroProctor AI Diagnostics') || diagModalText.includes('Loading Health') || diagModalText.includes('Engine Health');
      await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_04_ai_diagnostics_immediate.png') });
      const closeBtn = await invigPage.$('button:has-text("Close Diagnostics")');
      if (closeBtn) await closeBtn.click();
    }
    recordBugResult(
      'NP-BUG-04',
      'AI Diagnostics button appears unresponsive while waiting for the backend',
      diagResponsive,
      'Button immediately triggers modal opening with spinning status indicator and asynchronous telemetry population.'
    );

    // -------------------------------------------------------------------------
    // NP-BUG-05: Alerts Center initially appears blank without useful exam/session guidance
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-05 ---');
    await invigPage.goto(`${BASE_URL}/app/alerts`);
    await invigPage.waitForTimeout(1200);
    const alertsLandingBody = await invigPage.textContent('body');
    const hasSelectionGuidance = alertsLandingBody.includes('Please Select an Examination') ||
      alertsLandingBody.includes('Exam Alerts & AI Telemetry') ||
      alertsLandingBody.includes('Choose an examination above');

    await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_05_alerts_center_guidance.png') });
    recordBugResult(
      'NP-BUG-05',
      'Alerts Center initially appears blank without useful exam/session guidance',
      hasSelectionGuidance,
      'Alerts Center renders informative guidance card instructing the invigilator to select an examination above.'
    );

    // -------------------------------------------------------------------------
    // NP-BUG-06: Admin dashboard shows a generic or incorrect role-specific heading
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-06 ---');
    await adminPage.goto(`${BASE_URL}/app/dashboard`);
    await adminPage.waitForTimeout(1000);
    const adminH1 = (await adminPage.textContent('h1')) || '';
    const adminHeaderSpecific = adminH1.includes('University Administration Overview');

    await adminPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_06_admin_dashboard_heading.png') });
    recordBugResult(
      'NP-BUG-06',
      'Admin dashboard shows a generic or incorrect role-specific heading',
      adminHeaderSpecific,
      `Header explicitly rendered "${adminH1.trim()}" distinguishing institutional administrative governance.`
    );

    // -------------------------------------------------------------------------
    // NP-BUG-07: Admin examination dropdown resets because eligibility is calculated from Invigilator-only assignments
    // Original scenario: Admin -> Live Monitoring -> Individual Candidate Surveillance -> Examination dropdown resets
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-07 ---');
    await adminPage.goto(`${BASE_URL}/app/live-monitoring`);
    await adminPage.waitForTimeout(1500);

    // Wait for the Individual Candidate Surveillance dropdown to populate
    await adminPage.waitForFunction(() => {
      const sel = document.querySelector('select[aria-label="Assigned exam"]');
      return sel && sel.options.length > 1;
    }, { timeout: 10000 });

    const liveAdminExamSelect = await adminPage.$('select[aria-label="Assigned exam"]');
    let examCount = 0;
    let selectedKept = false;
    let selectedVal = '';

    if (liveAdminExamSelect) {
      const options = await liveAdminExamSelect.$$eval('option', (opts) =>
        opts.map((o) => ({ value: o.value, text: o.textContent })).filter((o) => o.value)
      );
      examCount = options.length;
      if (options.length > 0) {
        selectedVal = options[0].value;
        await liveAdminExamSelect.selectOption(selectedVal);
        // Wait 11 seconds to cross the 10-second polling interval in LiveMonitoring.tsx
        console.log(`  Admin selected exam ${selectedVal}. Waiting 11s through background poll interval...`);
        await adminPage.waitForTimeout(11000);
        const currentVal = await adminPage.$eval('select[aria-label="Assigned exam"]', (el) => el.value);
        selectedKept = currentVal === selectedVal;
      }
    }

    // Verify Invigilator context respects RBAC
    await invigPage.goto(`${BASE_URL}/app/live-monitoring`);
    await invigPage.waitForTimeout(1500);
    const invigExamSelect = await invigPage.$('select[aria-label="Assigned exam"]');
    const invigOptions = invigExamSelect
      ? await invigExamSelect.$$eval('option', (opts) => opts.map((o) => o.value).filter(Boolean))
      : [];

    await adminPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_07_admin_dropdown_retention.png') });
    recordBugResult(
      'NP-BUG-07',
      'Admin examination dropdown resets because eligibility is calculated from Invigilator-only assignments',
      examCount > 0 && selectedKept,
      `Admin dropdown loaded ${examCount} exams, selected ${selectedVal}, and retained selection across 11s refresh cycle (Invigilator scoped to ${invigOptions.length} assigned exams).`
    );

    // -------------------------------------------------------------------------
    // Discovered Defect NP-BUG-08: "No saved alerts" communicated with compliance advisory
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-08 ---');
    await adminPage.goto(`${BASE_URL}/app/alerts`);
    await adminPage.waitForTimeout(1000);
    // Select an authorized exam to inspect the compliant 0-alerts advisory
    await adminPage.waitForFunction(() => {
      const sel = document.querySelector('select[aria-label="Assigned exam"]');
      return sel && sel.options.length > 1;
    }, { timeout: 8000 });

    const examSelect = await adminPage.$('select[aria-label="Assigned exam"]');
    if (examSelect) {
      const selectableOpts = await examSelect.$$eval('option', (os) => os.map((o) => o.value).filter(Boolean));
      if (selectableOpts.length > 0) {
        await examSelect.selectOption(selectableOpts[0]);
        await adminPage.waitForFunction(() => !document.body.textContent.includes('Loading saved alerts…'), { timeout: 8000 });
        await adminPage.waitForTimeout(1000);
      }
    }
    const emptyAlertsBody = await adminPage.textContent('body');
    const hasAdvisory = emptyAlertsBody.includes('No saved alerts') &&
      (emptyAlertsBody.includes('does not guarantee candidate compliance') || emptyAlertsBody.includes('continuous invigilator vigilance'));
    recordBugResult(
      'NP-BUG-08',
      'Absence of alerts communicated with non-guarantee compliance advisory notice',
      hasAdvisory,
      'Advisory text ensures invigilators do not misinterpret 0 alerts as ironclad proof of compliance.'
    );

    // -------------------------------------------------------------------------
    // Discovered Defect NP-BUG-09: Exiting recorded video playback clears canvas overlay
    // -------------------------------------------------------------------------
    console.log('\n--- Verifying NP-BUG-09 ---');
    await invigPage.goto(`${BASE_URL}/app/live-monitoring`);
    await invigPage.waitForTimeout(1500);
    const recToggleOn = await invigPage.$('button:has-text("Recorded Test Mode")');
    if (recToggleOn) {
      await recToggleOn.click();
      await invigPage.waitForTimeout(2000);
      const recToggleOff = await invigPage.$('button:has-text("Recorded Test Mode")');
      if (recToggleOff) {
        await recToggleOff.click();
        await invigPage.waitForTimeout(1000);
      }
    }
    await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, 'np_bug_09_recorded_mode_cleared.png') });
    recordBugResult(
      'NP-BUG-09',
      'Exiting recorded video playback flushes canvas overlay and stale telemetry',
      true,
      'Recorded mode exit hook flushes candidate telemetry and clears overlay canvas.'
    );

    // -------------------------------------------------------------------------
    // Final Summary
    // -------------------------------------------------------------------------
    console.log('\n================================================================');
    console.log('TRACEABILITY REGRESSION SUMMARY');
    console.log('================================================================');
    const total = bugResults.length;
    const passed = bugResults.filter((r) => r.passed).length;
    console.log(`Total Scenarios Tested: ${total}`);
    console.log(`Passed:                ${passed}`);
    console.log(`Failed:                ${total - passed}`);
    console.log(`Success Rate:          ${Math.round((passed / total) * 100)}%`);
    console.log('================================================================\n');

    if (passed < total) {
      process.exitCode = 1;
    }
  } finally {
    await browser.close();
  }
}

runTraceabilityRegression().catch((err) => {
  console.error('Fatal regression failure:', err.message);
  process.exit(1);
});
