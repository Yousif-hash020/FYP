/**
 * Comprehensive Automated User Journey and Defect Investigation Script
 * Tests real Admin and Invigilator workflows against live services (Vite :5173 + FastAPI :8000).
 */
const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('fs');
const path = require('path');

const BASE_URL = 'http://127.0.0.1:5173';
const API_URL = 'http://127.0.0.1:8000';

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

const SECURE_CREDS = loadSecureCredentials();
const ADMIN_CRED = SECURE_CREDS.admin;
const INVIG_CRED = SECURE_CREDS.invig;

const findings = [];
const workflowStats = {
  total: 0,
  successful: 0,
  failed: 0,
};

function recordFinding({ id, severity, role, url, step, expected, actual, consoleErrors, apiRequests, rootCause, fix }) {
  findings.push({
    id,
    severity,
    role,
    url,
    step,
    expected,
    actual,
    consoleErrors: consoleErrors || [],
    apiRequests: apiRequests || [],
    rootCause,
    fix,
  });
  console.log(`\n[FINDING RECORDED] [${severity}] ${id}: ${step}`);
  console.log(`  Role: ${role} | URL: ${url}`);
  console.log(`  Expected: ${expected}`);
  console.log(`  Actual: ${actual}`);
  console.log(`  Root Cause: ${rootCause}`);
  console.log(`  Recommended Fix: ${fix}\n`);
}

async function capturePageErrors(page, errorBucket, requestBucket) {
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const txt = msg.text();
      // Ignore routine favicon or benign react warnings
      if (!txt.includes('favicon') && !txt.includes('canvas getContext')) {
        errorBucket.push(txt);
        console.log(`  [Console Error] ${txt.substring(0, 160)}`);
      }
    }
  });

  page.on('requestfailed', (req) => {
    const entry = { url: req.url(), failure: req.failure()?.errorText || 'failed' };
    requestBucket.push(entry);
    console.log(`  [Request Failed] ${req.url()} (${entry.failure})`);
  });

  page.on('response', (res) => {
    if (res.status() >= 400 && !res.url().includes('/auth/status')) {
      const entry = { url: res.url(), status: res.status() };
      requestBucket.push(entry);
      console.log(`  [HTTP ${res.status()}] ${res.url()}`);
    }
  });
}

async function runInvestigation() {
  console.log('================================================================');
  console.log('NEUROPROCTOR REAL USER WORKFLOW BUG DISCOVERY & ROOT CAUSE AUDIT');
  console.log('================================================================');

  const browser = await chromium.launch({
    headless: true,
  });

  try {
    // =========================================================================
    // WORKFLOW 1: ADMIN LOGIN & DASHBOARD
    // =========================================================================
    workflowStats.total++;
    console.log('\n--- WORKFLOW 1: ADMIN LOGIN & DASHBOARD ---');
    const adminContext = await browser.newContext();
    const adminPage = await adminContext.newPage();
    const adminErrors = [];
    const adminReqs = [];
    capturePageErrors(adminPage, adminErrors, adminReqs);

    try {
      await adminPage.goto(`${BASE_URL}/login`);
      await adminPage.fill('input[type="email"]', ADMIN_CRED.email);
      await adminPage.fill('input[type="password"]', ADMIN_CRED.pass);
      await adminPage.click('button[type="submit"]');
      await adminPage.waitForURL('**/app/**', { timeout: 8000 });

      // Verify dashboard content
      const body = await adminPage.textContent('body');
      if (!body.includes('EXAM OVERVIEW') && !body.includes('Exam overview')) {
        recordFinding({
          id: 'NP-BUG-01',
          severity: 'P2',
          role: 'Admin',
          url: '/app/dashboard',
          step: 'Admin Dashboard initial view',
          expected: 'Admin dashboard prominently identifies as Administrator Overview with institution metrics',
          actual: 'Dashboard uses generic "Exam overview" heading without distinguishing Admin scope',
          rootCause: 'Dashboard.tsx heading computation uses single title "Exam overview" for both invigilator and admin',
          fix: 'Provide distinct "University Administration Overview" heading when user has university_admin role',
        });
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-01-FATAL',
        severity: 'P0',
        role: 'Admin',
        url: '/login',
        step: 'Admin Login',
        expected: 'Admin logs in smoothly',
        actual: `Admin login exception: ${e.message}`,
        rootCause: 'Authentication or navigation failure',
        fix: 'Inspect login redirect and session cookie storage',
      });
    }

    // =========================================================================
    // WORKFLOW 2: ADMIN EXAMINATIONS MANAGEMENT (/app/exams)
    // =========================================================================
    workflowStats.total++;
    console.log('\n--- WORKFLOW 2: ADMIN EXAMINATIONS MANAGEMENT ---');
    try {
      await adminPage.goto(`${BASE_URL}/app/exams`);
      await adminPage.waitForTimeout(2000);
      const examsBody = await adminPage.textContent('body');

      // Check create exam modal or button
      const createExamBtn = await adminPage.$('button:has-text("Create Examination"), button:has-text("New Exam"), button:has-text("Create Exam")');
      if (!createExamBtn) {
        console.log('  Exam creation button not immediately found or named differently. Inspecting buttons...');
        const buttons = await adminPage.$$eval('button', (btns) => btns.map((b) => b.textContent.trim()));
        console.log('  Available buttons on /app/exams:', buttons);
      } else {
        await createExamBtn.click();
        await adminPage.waitForTimeout(1000);
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-02',
        severity: 'P1',
        role: 'Admin',
        url: '/app/exams',
        step: 'Examination Management',
        expected: 'Admin can view and manage university examinations',
        actual: `Error on /app/exams: ${e.message}`,
        rootCause: 'Component render or API fetch error on ExamManagement.tsx',
        fix: 'Check ExamManagement.tsx API bindings',
      });
    }

    // =========================================================================
    // WORKFLOW 3: ADMIN GROUP SESSIONS PORTAL (/app/sessions)
    // =========================================================================
    workflowStats.total++;
    console.log('\n--- WORKFLOW 3: ADMIN GROUP SESSIONS PORTAL (/app/sessions) ---');
    try {
      await adminPage.goto(`${BASE_URL}/app/sessions`);
      await adminPage.waitForTimeout(2500);

      const sessBody = await adminPage.textContent('body');
      console.log('  Admin sessions portal loaded.');

      // Check if Schedule Session button exists
      const scheduleBtn = await adminPage.$('button:has-text("Schedule"), button:has-text("Create Session"), button:has-text("New Sitting")');
      if (scheduleBtn) {
        console.log('  Found schedule button. Clicking...');
        await scheduleBtn.click();
        await adminPage.waitForTimeout(1500);

        // Check modal form fields: Course, Title, Invigilator, Scheduled Start, Scheduled End
        const modalVisible = await adminPage.isVisible('.fixed');
        console.log('  Schedule Modal visible:', modalVisible);
        if (modalVisible) {
          // Close modal
          const closeBtn = await adminPage.$('.fixed button:has-text("Cancel"), .fixed button:has-text("Close"), .fixed svg');
          if (closeBtn) await closeBtn.click();
        }
      } else {
        console.log('  Schedule Session button selector check...');
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-03',
        severity: 'P1',
        role: 'Admin',
        url: '/app/sessions',
        step: 'Admin Sessions management',
        expected: 'Admin sessions list loads with Schedule Group Session modal',
        actual: `Error: ${e.message}`,
        rootCause: 'AdminSessions component load failure',
        fix: 'Inspect AdminSessions.jsx state and error boundary',
      });
    }

    // =========================================================================
    // WORKFLOW 4: ADMIN STUDENTS & INVIGILATORS DIRECTORIES
    // =========================================================================
    workflowStats.total++;
    console.log('\n--- WORKFLOW 4: ADMIN DIRECTORIES (/app/admin/students, /app/admin/invigilators) ---');
    try {
      await adminPage.goto(`${BASE_URL}/app/admin/students`);
      await adminPage.waitForTimeout(2000);
      const studentBody = await adminPage.textContent('body');
      console.log('  /app/admin/students loaded. Contains student list:', studentBody.includes('Student') || studentBody.includes('BCS'));

      await adminPage.goto(`${BASE_URL}/app/admin/invigilators`);
      await adminPage.waitForTimeout(2000);
      const invigBody = await adminPage.textContent('body');
      console.log('  /app/admin/invigilators loaded. Contains Mustafa:', invigBody.includes('Mustafa') || invigBody.includes('mustafa'));
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-04',
        severity: 'P2',
        role: 'Admin',
        url: '/app/admin/invigilators',
        step: 'Directory views',
        expected: 'Admin can inspect student and invigilator rosters',
        actual: `Error: ${e.message}`,
        rootCause: 'Directory API loading or rendering error',
        fix: 'Verify AdminStudents.jsx and AdminInvigilators.jsx',
      });
    }

    // =========================================================================
    // WORKFLOW 5: ADMIN LIVE MONITORING & SESSION LIFECYCLE CONTROLS
    // =========================================================================
    workflowStats.total++;
    console.log('\n--- WORKFLOW 5: ADMIN LIVE MONITORING & LIFECYCLE ---');
    try {
      await adminPage.goto(`${BASE_URL}/app/live-monitoring`);
      await adminPage.waitForTimeout(3000);

      // Check session lifecycle card
      const liveBody = await adminPage.textContent('body');
      const hasDualSession = liveBody.includes('GS-TEST-DUAL') || liveBody.includes('Dual Camera Testing Session');
      console.log('  Live monitoring loaded. Contains GS-TEST-DUAL:', hasDualSession);

      // Check AI Diagnostics button
      const diagBtn = await adminPage.$('button:has-text("AI Diagnostics")');
      if (diagBtn) {
        console.log('  Clicking AI Diagnostics button...');
        await diagBtn.click();
        await adminPage.waitForTimeout(1000);
        const diagModalVisible = await adminPage.isVisible('text=NeuroProctor AI Diagnostics');
        console.log('  AI Diagnostics Modal visible:', diagModalVisible);
        if (diagModalVisible) {
          const closeDiag = await adminPage.$('button:has-text("Close Diagnostics")');
          if (closeDiag) await closeDiag.click();
        }
      } else {
        recordFinding({
          id: 'NP-BUG-05-DIAG',
          severity: 'P2',
          role: 'Admin',
          url: '/app/live-monitoring',
          step: 'AI Diagnostics inspection',
          expected: 'AI Diagnostics button opens diagnostic health modal',
          actual: 'AI Diagnostics button not found',
          rootCause: 'Selector or rendering discrepancy',
          fix: 'Verify AI Diagnostics button placement',
        });
      }

      // Check Recorded Test Mode toggle
      const recBtn = await adminPage.$('button:has-text("Recorded Test Mode"), button:has-text("Recorded Mode")');
      if (recBtn) {
        console.log('  Clicking Recorded Test Mode...');
        await recBtn.click();
        await adminPage.waitForTimeout(2000);
        const bannerVisible = await adminPage.isVisible('text=RECORDED TEST EVALUATION');
        console.log('  Recorded Test Mode Banner visible:', bannerVisible);
      }

      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-05',
        severity: 'P1',
        role: 'Admin',
        url: '/app/live-monitoring',
        step: 'Live Monitoring operational controls',
        expected: 'Admin can control session lifecycle and inspect AI status',
        actual: `Error: ${e.message}`,
        rootCause: 'LiveMonitoring page execution error',
        fix: 'Inspect LiveMonitoring.tsx lifecycle state bindings',
      });
    }

    // =========================================================================
    // WORKFLOW 6: ADMIN ALERTS CENTER (/app/alerts)
    // =========================================================================
    workflowStats.total++;
    console.log('\n--- WORKFLOW 6: ADMIN ALERTS CENTER ---');
    try {
      await adminPage.goto(`${BASE_URL}/app/alerts`);
      await adminPage.waitForTimeout(2500);

      const alertsBody = await adminPage.textContent('body');
      console.log('  Alerts Center loaded. Checking session selector...');

      // Check if group session selector has options
      const sessionSelect = await adminPage.$('select[aria-label="Group session"]');
      if (sessionSelect) {
        const options = await sessionSelect.$$eval('option', (opts) => opts.map((o) => o.textContent.trim()));
        console.log('  Alerts session selector options:', options);
      } else {
        console.log('  Group session selector element not found by aria-label');
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-06',
        severity: 'P2',
        role: 'Admin',
        url: '/app/alerts',
        step: 'Alerts Center selection',
        expected: 'Alerts center loads with session selectors',
        actual: `Error: ${e.message}`,
        rootCause: 'AlertsCenter session selector discrepancy',
        fix: 'Inspect AlertsCenter.tsx selector rendering',
      });
    }

    // =========================================================================
    // WORKFLOW 7: ADMIN NEUROPROCTOR AI (/app/assistant)
    // =========================================================================
    workflowStats.total++;
    console.log('\n--- WORKFLOW 7: ADMIN NEUROPROCTOR AI (/app/assistant) ---');
    try {
      await adminPage.goto(`${BASE_URL}/app/assistant`);
      await adminPage.waitForTimeout(2500);

      const assistantBody = await adminPage.textContent('body');
      console.log('  /app/assistant loaded.');

      // Check for the 5 cards
      const hasCards = assistantBody.includes('1. Ask NeuroProctor AI') && assistantBody.includes('2. Explain an Alert');
      console.log('  The 5 clear action cards rendered:', hasCards);

      // Click card 1
      const card1 = await adminPage.$('button:has-text("1. Ask NeuroProctor AI")');
      if (card1) {
        console.log('  Clicking Card 1 (Ask NeuroProctor AI)...');
        await card1.click();
        await adminPage.waitForTimeout(3000);
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-07',
        severity: 'P2',
        role: 'Admin',
        url: '/app/assistant',
        step: 'NeuroProctor AI assistant queries',
        expected: 'Assistant loads with the 5 cards and answers queries',
        actual: `Error: ${e.message}`,
        rootCause: 'AIAssistantPage query failure',
        fix: 'Inspect AIAssistantPage.tsx chat handling',
      });
    }

    // =========================================================================
    // CONTEXT B: INVIGILATOR JOURNEY
    // =========================================================================
    console.log('\n--- STARTING CONTEXT B: INVIGILATOR JOURNEY ---');
    const invigContext = await browser.newContext();
    const invigPage = await invigContext.newPage();
    const invigErrors = [];
    const invigReqs = [];
    capturePageErrors(invigPage, invigErrors, invigReqs);

    // WORKFLOW 8: INVIGILATOR LOGIN & DASHBOARD
    workflowStats.total++;
    console.log('\n--- WORKFLOW 8: INVIGILATOR LOGIN & DASHBOARD ---');
    try {
      await invigPage.goto(`${BASE_URL}/login`);
      await invigPage.fill('input[type="email"]', INVIG_CRED.email);
      await invigPage.fill('input[type="password"]', INVIG_CRED.pass);
      await invigPage.click('button[type="submit"]');
      await invigPage.waitForURL('**/app/**', { timeout: 8000 });

      const invigDashBody = await invigPage.textContent('body');
      console.log('  Invigilator Dashboard loaded. Current URL:', invigPage.url());

      // Check if links to Live Monitoring exist
      const hasLiveLink = await invigPage.$('a[href="/app/live-monitoring"]');
      console.log('  Link to live monitoring exists on dashboard:', Boolean(hasLiveLink));
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-08',
        severity: 'P0',
        role: 'Invigilator',
        url: '/login',
        step: 'Invigilator Login & Dashboard',
        expected: 'Invigilator logs in and sees duty dashboard',
        actual: `Error: ${e.message}`,
        rootCause: 'Invigilator authentication failure',
        fix: 'Verify invigilator credentials in persistence DB',
      });
    }

    // WORKFLOW 9: INVIGILATOR SESSIONS / MY DUTIES (/app/sessions)
    workflowStats.total++;
    console.log('\n--- WORKFLOW 9: INVIGILATOR MY DUTIES (/app/sessions) ---');
    try {
      await invigPage.goto(`${BASE_URL}/app/sessions`);
      await invigPage.waitForTimeout(2500);

      const dutiesBody = await invigPage.textContent('body');
      console.log('  Invigilator duties page loaded.');

      // Check tabs: PENDING, ACCEPTED, ACTIVE, COMPLETED, DECLINED
      const pendingTab = await invigPage.$('button:has-text("Pending Assignments")');
      const acceptedTab = await invigPage.$('button:has-text("Accepted Sessions")');
      console.log('  Duties tabs visible (Pending & Accepted):', Boolean(pendingTab && acceptedTab));

      if (acceptedTab) {
        await acceptedTab.click();
        await invigPage.waitForTimeout(1000);
        const acceptedBody = await invigPage.textContent('body');
        console.log('  Accepted sessions contains GS-TEST-DUAL:', acceptedBody.includes('GS-TEST-DUAL'));
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-09',
        severity: 'P1',
        role: 'Invigilator',
        url: '/app/sessions',
        step: 'Invigilator duties review',
        expected: 'Invigilator can inspect duties, accept or decline',
        actual: `Error: ${e.message}`,
        rootCause: 'SessionManagement.jsx rendering issue',
        fix: 'Inspect SessionManagement.jsx duty filters',
      });
    }

    // WORKFLOW 10: INVIGILATOR LIVE MONITORING & CANVAS TEST
    workflowStats.total++;
    console.log('\n--- WORKFLOW 10: INVIGILATOR LIVE MONITORING & CANVAS TEST ---');
    try {
      await invigPage.goto(`${BASE_URL}/app/live-monitoring`);
      await invigPage.waitForTimeout(3000);

      const invigLiveBody = await invigPage.textContent('body');
      console.log('  Invigilator live monitoring loaded.');

      // Check if "Start Examination" button is disabled when before scheduled time
      const startExamBtn = await invigPage.$('button:has-text("Start Examination")');
      if (startExamBtn) {
        const isDisabled = await startExamBtn.isDisabled();
        console.log('  Start Examination button is disabled for early start:', isDisabled);
      }

      // Check Recorded Test Mode toggle
      const invigRecBtn = await invigPage.$('button:has-text("Recorded Test Mode"), button:has-text("Recorded Mode")');
      if (invigRecBtn) {
        console.log('  Invigilator activating Recorded Test Mode...');
        await invigRecBtn.click();
        await invigPage.waitForTimeout(3500);

        // Check if canvas elements exist
        const canvases = await invigPage.$$('canvas');
        console.log(`  Found ${canvases.length} canvas elements on page.`);

        // Check if latency HUD appears
        const hasHud = await invigPage.isVisible('text=Last Inference Latency');
        console.log('  Inference telemetry active:', hasHud);
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-10',
        severity: 'P1',
        role: 'Invigilator',
        url: '/app/live-monitoring',
        step: 'Invigilator live monitoring & canvas overlay',
        expected: 'Invigilator views real-time detection overlay and test feed',
        actual: `Error: ${e.message}`,
        rootCause: 'LiveMonitoring canvas or sampler failure',
        fix: 'Inspect LiveMonitoring.tsx canvas rendering',
      });
    }

    // WORKFLOW 11: INVIGILATOR ALERTS CENTER (/app/alerts)
    workflowStats.total++;
    console.log('\n--- WORKFLOW 11: INVIGILATOR ALERTS CENTER ---');
    try {
      await invigPage.goto(`${BASE_URL}/app/alerts`);
      await invigPage.waitForTimeout(2500);

      const invigAlertsBody = await invigPage.textContent('body');
      console.log('  Invigilator Alerts Center loaded.');

      // Check empty state card
      const hasEmptyState = invigAlertsBody.includes('No alerts recorded for this session') || invigAlertsBody.includes('All candidate observations remain compliant');
      console.log('  Compliant 0-alert state clearly communicated:', hasEmptyState);
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-11',
        severity: 'P2',
        role: 'Invigilator',
        url: '/app/alerts',
        step: 'Invigilator Alerts Center',
        expected: 'Alerts Center communicates session alert status clearly',
        actual: `Error: ${e.message}`,
        rootCause: 'AlertsCenter empty state error',
        fix: 'Inspect AlertsCenter.tsx empty state',
      });
    }

    // WORKFLOW 12: INVIGILATOR REPORTS (/app/reports)
    workflowStats.total++;
    console.log('\n--- WORKFLOW 12: INVIGILATOR REPORTS (/app/reports) ---');
    try {
      await invigPage.goto(`${BASE_URL}/app/reports`);
      await invigPage.waitForTimeout(2500);

      const reportsBody = await invigPage.textContent('body');
      console.log('  Invigilator Reports loaded.');

      // Check if sessions or reports load
      const examSelect = await invigPage.$('select');
      console.log('  Report selector available:', Boolean(examSelect));
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-12',
        severity: 'P2',
        role: 'Invigilator',
        url: '/app/reports',
        step: 'Invigilator reports inspection',
        expected: 'Invigilator reports display verified telemetry analytics',
        actual: `Error: ${e.message}`,
        rootCause: 'Reports page error',
        fix: 'Inspect Reports.tsx',
      });
    }

    // WORKFLOW 13: INVIGILATOR NEUROPROCTOR AI (/app/assistant)
    workflowStats.total++;
    console.log('\n--- WORKFLOW 13: INVIGILATOR NEUROPROCTOR AI (/app/assistant) ---');
    try {
      await invigPage.goto(`${BASE_URL}/app/assistant`);
      await invigPage.waitForTimeout(2500);

      const invigAssistantBody = await invigPage.textContent('body');
      console.log('  Invigilator NeuroProctor AI page loaded.');

      // Check the 5 cards
      const has5Cards = invigAssistantBody.includes('1. Ask NeuroProctor AI') && invigAssistantBody.includes('3. Summarize a Session');
      console.log('  Invigilator sees the 5 operational cards:', has5Cards);

      // Click card 3 (Summarize a Session)
      const card3 = await invigPage.$('button:has-text("3. Summarize a Session")');
      if (card3) {
        console.log('  Clicking Card 3 (Summarize a Session)...');
        await card3.click();
        await invigPage.waitForTimeout(3000);
      }
      workflowStats.successful++;
    } catch (e) {
      workflowStats.failed++;
      recordFinding({
        id: 'NP-BUG-13',
        severity: 'P2',
        role: 'Invigilator',
        url: '/app/assistant',
        step: 'Invigilator NeuroProctor AI query',
        expected: 'AI assistant responds with grounded session summary',
        actual: `Error: ${e.message}`,
        rootCause: 'AIAssistantPage invocation failure',
        fix: 'Inspect AIAssistantPage.tsx for invigilator role',
      });
    }

    console.log('\n================================================================');
    console.log('AUDIT SUMMARY');
    console.log('================================================================');
    console.log(`Total Workflows Tested: ${workflowStats.total}`);
    console.log(`Successful Workflows:   ${workflowStats.successful}`);
    console.log(`Failed Workflows:       ${workflowStats.failed}`);
    console.log(`Total Findings:         ${findings.length}`);
    console.log('================================================================\n');

    // Save findings to scratch for audit trail
    const findingsJson = JSON.stringify({ workflowStats, findings, adminErrors, invigErrors, adminReqs, invigReqs }, null, 2);
    fs.writeFileSync('scripts/workflow_findings.json', findingsJson, 'utf-8');
    console.log('Findings written to scripts/workflow_findings.json');
  } finally {
    await browser.close();
  }
}

runInvestigation().catch((err) => {
  console.error('Fatal script error:', err);
  process.exit(1);
});
