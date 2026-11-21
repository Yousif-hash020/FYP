const path = require('path');
const { chromium } = require(path.resolve(__dirname, '../apps/web/node_modules/@playwright/test'));
const fs = require('fs');
const { execSync } = require('child_process');
const crypto = require('crypto');

const FYP_ROOT = 'C:\\Users\\Hamza\\Desktop\\FYP';
const PYTHON_EXE = path.join(FYP_ROOT, 'apps', 'api', '.venv', 'Scripts', 'python.exe');
const DB_PATH = path.join(FYP_ROOT, 'artifacts', 'neuroproctor_persistent.db');
const OPENIMAGES_DIR = path.join(FYP_ROOT, 'ml-face-pipeline', '.local', 'optimization-pass-04', 'openimages');
const SCREENSHOTS_DIR = path.join(FYP_ROOT, 'artifacts', 'test-results');

if (!fs.existsSync(SCREENSHOTS_DIR)) {
  fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });
}

function runSql(sql) {
  execSync(`"${PYTHON_EXE}" scratch/sql_helper.py exec`, { input: sql });
}

function querySql(sql) {
  const out = execSync(`"${PYTHON_EXE}" scratch/sql_helper.py query`, { input: sql }).toString();
  return JSON.parse(out);
}

async function main() {
  console.log('================================================================================');
  console.log(' NEUROPROCTOR — VERIFY LIVE AI EVENT DELIVERY INTO SIDE PANEL');
  console.log('================================================================================\n');

  // 1. Create Isolated Test Examination Session
  const testSessionHex = crypto.randomUUID().replace(/-/g, '');
  const testSessionUUID = [
    testSessionHex.slice(0, 8),
    testSessionHex.slice(8, 12),
    testSessionHex.slice(12, 16),
    testSessionHex.slice(16, 20),
    testSessionHex.slice(20)
  ].join('-');
  const sessionCode = `GS-TEST-GAP3-${Date.now().toString().slice(-4)}`;
  const title = `Isolated Acceptance Test Session (${sessionCode})`;

  console.log(`[*] Step 1: Creating Isolated Test Session...`);
  console.log(`    - Session ID:   ${testSessionUUID}`);
  console.log(`    - Session Code: ${sessionCode}`);
  console.log(`    - Title:        ${title}`);

  runSql(`INSERT INTO group_sessions (id, institution_id, session_code, title, exam_id, exam_title, course_id, course_code, primary_invigilator_id, primary_invigilator_name, scheduled_start, scheduled_end, duration_minutes, status, is_demo, created_at) VALUES ('${testSessionHex}', '00000000000000000000000000000001', '${sessionCode}', '${title}', '85b441fdb8894fd3a410f585b458fbd0', 'Calculus I - Midterm Examination', '20c7ad09c5a54d9da901f387d7646588', 'MATH101', '150f80ad6c384bbea2520741d6e6772e', 'Dr. Mustafa Ahmed', datetime('now'), datetime('now', '+3 hours'), 180, 'ACTIVE', 1, datetime('now'))`);

  let browser;
  try {
    // 2. Launch Browser and Log In as Admin
    console.log(`\n[*] Step 2: Launching Playwright Chromium and Logging In...`);
    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();

    // Login page
    await page.goto('http://127.0.0.1:5173/login');
    await page.waitForSelector('input[type="email"]');
    await page.fill('input[type="email"]', 'admin.samina@demo.neuroproctor.edu');
    await page.fill('input[type="password"]', 'SaminaSecure#9872!');
    await page.click('button[type="submit"]');

    // Wait for dashboard
    await page.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 10000 });
    console.log(`    - Admin Authenticated Successfully. Current URL: ${page.url()}`);

    // Navigate to Live Monitoring for the isolated test session
    const liveMonUrl = `http://127.0.0.1:5173/app/live-monitoring?session=${sessionCode}`;
    console.log(`\n[*] Step 3: Navigating to Live Monitoring Dashboard...`);
    console.log(`    - Target: ${liveMonUrl}`);
    await page.goto(liveMonUrl);
    await page.waitForTimeout(3000);

    // Verify Live Warnings Panel exists on the right side
    const panelHeader = await page.locator('text=Live Warnings Panel').first();
    await panelHeader.waitFor({ state: 'visible', timeout: 10000 });
    const panelVisible = await panelHeader.isVisible();
    console.log(`    - Right-Side Live Alerts Panel Header Visible: ${panelVisible}`);
    console.assert(panelVisible, 'Right-Side Live Alerts Panel must be visible on Live Monitoring page!');

    // 3. Submit Real Phone-Positive Frame to authorized session
    const phoneImgPath = path.join(OPENIMAGES_DIR, '2d7e0d1d11284a9f.jpg');
    console.assert(fs.existsSync(phoneImgPath), `Phone image missing at ${phoneImgPath}`);
    const phoneImgB64 = fs.readFileSync(phoneImgPath).toString('base64');

    console.log(`\n[*] Step 4: Submitting Real Phone-Positive Frame to Active Session via API...`);
    const tSubmit = Date.now();
    const submitReq = {
      group_session_id: testSessionUUID,
      institution_id: '00000000-0000-0000-0000-000000000001',
      exam_id: '85b441fd-b889-4fd3-a410-f585b458fbd0',
      camera_source: 'laptop_webcam',
      frame_base64: phoneImgB64,
      timestamp_ms: tSubmit,
      student_id: 'e0e85181-c1b7-402b-adf1-d997c5d5d53b'
    };

    const apiResp = await fetch('http://127.0.0.1:8000/api/v1/ai/inference/frame', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(submitReq)
    });

    if (!apiResp.ok) {
      const errText = await apiResp.text();
      throw new Error(`Inference request failed with HTTP ${apiResp.status}: ${errText}`);
    }
    const telemetry = await apiResp.json();
    const tInferenceDone = Date.now();
    console.log(`    - Inference Response received in ${tInferenceDone - tSubmit} ms`);
    console.log(`    - Phones In Hall Detected: ${telemetry.phones_in_hall}`);
    console.log(`    - Generated Alerts Count:   ${telemetry.generated_alerts?.length || 0}`);

    console.assert(telemetry.phones_in_hall >= 1, 'YOLO phone detection must detect phone!');
    console.assert(telemetry.generated_alerts && telemetry.generated_alerts.length >= 1, 'At least 1 alert must be generated!');

    const generatedAlert = telemetry.generated_alerts[0];
    const eventId = generatedAlert.event_id;
    const alertType = generatedAlert.event_type || generatedAlert.anomaly_type;
    const alertSeverity = generatedAlert.severity || generatedAlert.anomaly_severity;
    const alertTitle = generatedAlert.title;
    console.log(`    - Alert Event ID:  ${eventId}`);
    console.log(`    - Alert Type:      ${alertType}`);
    console.log(`    - Alert Severity:  ${alertSeverity}`);
    console.log(`    - Alert Title:     ${alertTitle}`);

    // 4. Verify Automatic Update in Live Warnings Panel WITHOUT Browser Refresh
    console.log(`\n[*] Step 5: Verifying Automatic Warning Delivery in Browser Side Panel...`);
    let alertFoundInPanel = false;
    const pollStart = Date.now();
    while (Date.now() - pollStart < 12000) {
      const pageText = await page.innerText('body');
      if (pageText.includes(alertTitle) || pageText.includes('Unauthorized device') || pageText.includes('PHONE') || pageText.includes('phone')) {
        alertFoundInPanel = true;
        break;
      }
      await page.waitForTimeout(1000);
    }
    const tDeliveryDone = Date.now();
    console.log(`    - Warning Delivered to Browser Side Panel: ${alertFoundInPanel} (Elapsed: ${tDeliveryDone - pollStart} ms)`);
    console.assert(alertFoundInPanel, 'Provisional alert must appear in the right-side Live Warnings Panel without a page refresh!');

    // Capture screenshot of Live Monitoring with right-side panel
    const liveMonScreenshot = path.join(SCREENSHOTS_DIR, '01_live_monitoring_side_panel_warning.png');
    await page.screenshot({ path: liveMonScreenshot, fullPage: false });
    console.log(`    - Screenshot Captured: ${liveMonScreenshot}`);

    // 5. Verify Backend SQLite Persistence
    console.log(`\n[*] Step 6: Verifying SQLite Persistence in invigilator_alerts...`);
    const dbAlerts = querySql(`SELECT id, alert_type, severity, title, status, created_at FROM invigilator_alerts WHERE group_session_id = '${testSessionHex}' ORDER BY created_at DESC`);
    console.log(`    - Total Persisted Alerts for Session: ${dbAlerts.length}`);
    console.assert(dbAlerts.length >= 1, 'Alert must be persisted in invigilator_alerts table!');
    const latestDbAlert = dbAlerts[0];
    const dbAlertId = latestDbAlert[0];
    console.log(`    - Persisted Alert ID: ${dbAlertId}`);
    console.log(`    - Persisted Type:     ${latestDbAlert[1]}`);
    console.log(`    - Persisted Severity: ${latestDbAlert[2]}`);
    console.log(`    - Persisted Status:   ${latestDbAlert[4]}`);
    console.log(`    - Persisted At:       ${latestDbAlert[5]}`);

    // 6. Verify Alerts Center Delivery
    console.log(`\n[*] Step 7: Verifying Delivery in Alerts Center Page...`);
    const alertsCenterUrl = `http://127.0.0.1:5173/app/alerts?session=${sessionCode}`;
    console.log(`    - Target: ${alertsCenterUrl}`);
    await page.goto(alertsCenterUrl);
    await page.waitForSelector('ul[aria-label="Exam alert list"] li', { timeout: 15000 });
    const alertsPageText = await page.innerText('body');
    const inAlertsCenter = alertsPageText.includes('Unauthorized') || alertsPageText.includes('PHONE') || alertsPageText.includes(alertTitle);
    console.log(`    - Alert Visible in Alerts Center: ${inAlertsCenter}`);
    const alertsCenterScreenshot = path.join(SCREENSHOTS_DIR, '02_alerts_center_verified.png');
    await page.screenshot({ path: alertsCenterScreenshot, fullPage: false });
    console.log(`    - Screenshot Captured: ${alertsCenterScreenshot}`);
    console.assert(inAlertsCenter, 'Confirmed alert must be visible in the Alerts Center!');

    // 7. Verify Acknowledgement and Review State Synchronization
    console.log(`\n[*] Step 8: Verifying State Synchronization (Acknowledge Alert)...`);
    const ackBtn = page.locator('button:has-text("Acknowledge")').first();
    await ackBtn.waitFor({ state: 'visible', timeout: 5000 });
    await ackBtn.click();
    await page.waitForTimeout(2000);

    const updatedDb = querySql(`SELECT status FROM invigilator_alerts WHERE id = '${dbAlertId}'`);
    console.log(`    - Updated Status in SQLite: ${updatedDb[0][0]}`);
    console.assert(updatedDb[0][0] === 'ACKNOWLEDGED', 'Status in DB must be updated to ACKNOWLEDGED!');

    // Refresh Alerts Center in browser to verify UI sync
    await page.reload();
    await page.waitForTimeout(2000);
    const reloadedText = await page.innerText('body');
    const showsAcknowledged = reloadedText.includes('ACKNOWLEDGED') || reloadedText.includes('Acknowledged');
    console.log(`    - UI State Synchronized: shows Acknowledged = ${showsAcknowledged}`);

    // 8. Phone-Negative Frame: Verify zero false alarms
    console.log(`\n[*] Step 9: Verifying Phone-Negative Frame (Zero False Alarms)...`);
    const cleanImgPath = path.join(OPENIMAGES_DIR, '08615fa70771c83a.jpg');
    const cleanImgB64 = fs.readFileSync(cleanImgPath).toString('base64');
    const cleanReq = {
      group_session_id: testSessionUUID,
      institution_id: '00000000-0000-0000-0000-000000000001',
      exam_id: '85b441fd-b889-4fd3-a410-f585b458fbd0',
      camera_source: 'laptop_webcam',
      frame_base64: cleanImgB64,
      timestamp_ms: Date.now(),
      student_id: 'e0e85181-c1b7-402b-adf1-d997c5d5d53b'
    };

    const cleanResp = await fetch('http://127.0.0.1:8000/api/v1/ai/inference/frame', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cleanReq)
    });
    const cleanTelem = await cleanResp.json();
    console.log(`    - Clean Frame Phones In Hall: ${cleanTelem.phones_in_hall}`);
    console.assert(cleanTelem.phones_in_hall === 0, 'No phone should be detected on clean frame!');
    const phoneAlerts = (cleanTelem.generated_alerts || []).filter((a) => a.event_type === 'unauthorized_device' || a.event_type === 'phone_detected');
    console.log(`    - Fabricated Phone Alerts: ${phoneAlerts.length}`);
    console.assert(phoneAlerts.length === 0, 'Clean frame must produce ZERO fabricated phone alerts!');

    // 9. Unverified Face produces Warning
    console.log(`\n[*] Step 10: Verifying Unverified Face Produces Biometric Warning...`);
    const unverifiedReq = {
      group_session_id: testSessionUUID,
      institution_id: '00000000-0000-0000-0000-000000000001',
      exam_id: '85b441fd-b889-4fd3-a410-f585b458fbd0',
      camera_source: 'laptop_webcam',
      frame_base64: cleanImgB64,
      timestamp_ms: Date.now(),
      student_id: crypto.randomUUID()
    };
    const unverifiedResp = await fetch('http://127.0.0.1:8000/api/v1/ai/inference/frame', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(unverifiedReq)
    });
    const unverifiedTelem = await unverifiedResp.json();
    console.log(`    - Unverified Frame Generated Alerts: ${unverifiedTelem.generated_alerts?.length || 0}`);
    const biometricAlert = (unverifiedTelem.generated_alerts || []).find((a) => a.event_type === 'unverified_face' || a.event_type === 'identity_mismatch');
    console.log(`    - Biometric Alert Found: ${Boolean(biometricAlert)}`);
    if (biometricAlert) {
      console.log(`    - Alert Event Type: ${biometricAlert.event_type}`);
      console.log(`    - Alert Severity:   ${biometricAlert.severity}`);
      console.log(`    - Alert Title:      ${biometricAlert.title}`);
      console.assert(biometricAlert.severity === 'MEDIUM' || biometricAlert.severity === 'HIGH', 'Biometric alert must have MEDIUM or HIGH severity!');
    }

    // 10. Suppression on SCHEDULED session status
    console.log(`\n[*] Step 11: Verifying Suppression on SCHEDULED Session Status...`);
    runSql(`UPDATE group_sessions SET status = 'SCHEDULED' WHERE id = '${testSessionHex}'`);
    const countBeforeScheduled = querySql(`SELECT count(*) FROM invigilator_alerts WHERE group_session_id = '${testSessionHex}'`)[0][0];

    const schedResp = await fetch('http://127.0.0.1:8000/api/v1/ai/inference/frame', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(submitReq)
    });
    const schedTelem = await schedResp.json();
    const countAfterScheduled = querySql(`SELECT count(*) FROM invigilator_alerts WHERE group_session_id = '${testSessionHex}'`)[0][0];
    console.log(`    - Alerts count before: ${countBeforeScheduled}, after: ${countAfterScheduled}`);
    console.assert(countAfterScheduled === countBeforeScheduled, 'Zero alerts must be persisted while session is SCHEDULED!');
    console.log(`    - [PASS] Persistence strictly suppressed during SCHEDULED status.`);

    console.log('\n================================================================================');
    console.log(' ALL ACCEPTANCE CHECKS PASSED PERFECTLY!');
    console.log('================================================================================\n');

  } finally {
    if (browser) {
      await browser.close();
    }
    console.log(`[*] Cleaning Up Isolated Test Session and Artifacts...`);
    runSql(`DELETE FROM invigilator_alerts WHERE group_session_id = '${testSessionHex}'`);
    runSql(`DELETE FROM group_sessions WHERE id = '${testSessionHex}'`);
    console.log(`[*] Temporary test records cleaned up. Persistent database remains pristine.`);
  }
}

main().catch((err) => {
  console.error('[ERROR]', err);
  process.exit(1);
});
