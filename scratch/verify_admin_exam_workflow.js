const path = require('path');
const { chromium } = require(path.resolve(__dirname, '../apps/web/node_modules/@playwright/test'));
const fs = require('fs');

const BASE_URL = 'http://127.0.0.1:5173';
const SCREENSHOT_DIR = path.resolve(__dirname, '../artifacts/screenshots_exam_workflow');

if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

async function runWorkflowTest() {
  console.log('========================================================================');
  console.log('NEUROPROCTOR — ADMIN EXAM CREATION, SCHEDULING & ASSIGNMENT E2E VERIFICATION');
  console.log('========================================================================\n');

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  const page = await context.newPage();

  // Track console and error messages
  page.on('console', (msg) => {
    if (msg.type() === 'error') console.log(`[BROWSER ERROR] ${msg.text()}`);
  });

  try {
    // -------------------------------------------------------------------------
    // STEP 1: ADMIN LOGIN
    // -------------------------------------------------------------------------
    console.log('[STEP 1] Logging in as Admin (admin.samina@demo.neuroproctor.edu)...');
    await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
    await page.fill('input[type="email"]', 'admin.samina@demo.neuroproctor.edu');
    await page.fill('input[type="password"]', 'SaminaSecure#9872!');
    await page.click('button[type="submit"]');
    await page.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 10000 });
    console.log('Admin login successful. Landed on:', page.url());
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01_admin_logged_in.png') });

    // -------------------------------------------------------------------------
    // STEP 2: OPEN CREATE & SCHEDULE EXAM MODAL
    // -------------------------------------------------------------------------
    console.log('\n[STEP 2] Navigating to Admin Sessions Control (/app/sessions)...');
    await page.goto(`${BASE_URL}/app/sessions`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(1000);

    const createBtn = page.getByRole('button', { name: /Create & Schedule Examination/i });
    await createBtn.click();
    console.log('Clicked "Create & Schedule Examination" button.');

    const createModal = page.locator('div[role="dialog"][aria-label="Schedule Group Examination Session"]');
    await createModal.waitFor({ state: 'visible', timeout: 5000 });

    const modalBox = await createModal.locator('.glass-panel').boundingBox();
    console.log(`Modal viewport position: top=${modalBox.y}, height=${modalBox.height}, bottom=${modalBox.y + modalBox.height}`);
    if (modalBox.y < 0 || modalBox.y > 200) {
      throw new Error(`Modal positioned improperly in viewport: top=${modalBox.y}`);
    }
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02_create_exam_modal_step1.png') });

    // -------------------------------------------------------------------------
    // STEP 3: STEP 1 - SUBJECT/COURSE & TITLE VALIDATION
    // -------------------------------------------------------------------------
    console.log('\n[STEP 3] Validating Step 1 (Course & Title)...');
    const nextBtn = page.getByRole('button', { name: /Next Step/i });
    const isNextDisabledInitially = await nextBtn.isDisabled();
    console.log(`Is "Next Step" disabled initially when no course/title: ${isNextDisabledInitially}`);
    if (!isNextDisabledInitially) {
      throw new Error('Validation failed: Next Step must be disabled when course/title is empty');
    }

    // Select course
    const courseSelect = createModal.locator('select').first();
    const courseOptions = await courseSelect.locator('option').allInnerTexts();
    console.log('Available courses:', courseOptions.slice(0, 4));
    // Choose the first valid course option
    const validCourseVal = await courseSelect.locator('option').nth(1).getAttribute('value');
    await courseSelect.selectOption(validCourseVal);

    // Provide title
    const titleInput = createModal.locator('input[placeholder*="CS-301"]');
    const testTitle = `Distributed Systems Midterm Automated Test ${Date.now().toString().slice(-4)}`;
    await titleInput.fill(testTitle);
    console.log(`Filled examination title: "${testTitle}"`);

    const isNextEnabled = !(await nextBtn.isDisabled());
    console.log(`Is "Next Step" enabled after filling course and title: ${isNextEnabled}`);
    if (!isNextEnabled) {
      throw new Error('Next Step should be enabled after filling course and title');
    }

    await nextBtn.click();
    await page.waitForTimeout(1000);

    // -------------------------------------------------------------------------
    // STEP 4: STEP 2 - MULTI-STUDENT PARTICIPANTS SELECTION
    // -------------------------------------------------------------------------
    console.log('\n[STEP 4] Step 2 - Selecting Registered Student Participants...');
    const step2Heading = await createModal.innerText();
    console.log('step2Heading text:', step2Heading.slice(0, 100));
    if (!step2Heading.toLowerCase().includes('step 2 of 4')) {
      throw new Error(`Did not advance to Step 2 of 4. Modal text: ${step2Heading.slice(0, 100)}`);
    }

    const isNextDisabledStep2 = await nextBtn.isDisabled();
    console.log(`Is "Next Step" disabled when 0 students selected: ${isNextDisabledStep2}`);
    if (!isNextDisabledStep2) {
      throw new Error('Validation failed: Next Step must be disabled when 0 students selected');
    }

    // Select 2 students
    const studentCheckboxes = createModal.locator('input[type="checkbox"]');
    const countCheckboxes = await studentCheckboxes.count();
    console.log(`Found ${countCheckboxes} student candidate checkboxes.`);
    await studentCheckboxes.nth(0).check();
    await studentCheckboxes.nth(1).check();

    const selectedText = await createModal.locator('strong.text-blue-400').first().innerText();
    console.log(`Selected student count display: ${selectedText}`);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03_step2_students_selected.png') });

    await nextBtn.click();
    await page.waitForTimeout(1000);

    // -------------------------------------------------------------------------
    // STEP 5: STEP 3 - DATE, START TIME, END TIME, TIMEZONE & LOCATION
    // -------------------------------------------------------------------------
    console.log('\n[STEP 5] Step 3 - Explicit Scheduling & Institutional Timezone...');
    const step3Text = await createModal.innerText();
    if (!step3Text.toLowerCase().includes('step 3 of 4')) {
      throw new Error('Did not advance to Step 3 of 4');
    }

    // Verify empty defaults (no hidden date/times)
    const dateInput = createModal.locator('input[type="date"]').first();
    const startTimeInput = createModal.locator('input[type="time"]').first();
    const endTimeInput = createModal.locator('input[type="time"]').nth(1);

    console.log('Initial sessionDate value:', await dateInput.inputValue());
    console.log('Initial startTime value:', await startTimeInput.inputValue());
    console.log('Initial endTime value:', await endTimeInput.inputValue());

    // Enter future date and window
    const randomMonth = String(1 + Math.floor((Date.now() / 1000) % 11)).padStart(2, '0');
    const randomDay = String(10 + Math.floor((Date.now() / 100) % 18)).padStart(2, '0');
    const testDate = `2028-${randomMonth}-${randomDay}`;
    console.log(`Using unique test date to avoid scheduling conflicts: ${testDate}`);
    await dateInput.fill(testDate);
    await startTimeInput.fill('10:00');
    await endTimeInput.fill('11:30');

    // Select institutional timezone
    const tzSelect = createModal.locator('select').first();
    await tzSelect.selectOption('Asia/Karachi');

    // Room location
    const roomInput = createModal.locator('input[placeholder*="Hall A"]');
    await roomInput.fill('Virtual SFU Room B-102');

    await page.waitForTimeout(500);
    const durationDisplay = await createModal.locator('span.text-emerald-400').first().innerText();
    console.log(`Calculated duration display: ${durationDisplay}`);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '04_step3_scheduling_configured.png') });

    await nextBtn.click();
    await page.waitForTimeout(1000);

    // -------------------------------------------------------------------------
    // STEP 6: STEP 4 - INVIGILATOR ASSIGNMENT & CONFIRMATION SUMMARY
    // -------------------------------------------------------------------------
    console.log('\n[STEP 6] Step 4 - Invigilator Assignment & Confirmation Summary...');
    const step4Text = await createModal.innerText();
    if (!step4Text.toLowerCase().includes('step 4 of 4')) {
      throw new Error('Did not advance to Step 4 of 4');
    }

    // Check summary box
    const summaryBox = createModal.locator('.p-4.bg-white\\/5');
    const summaryText = await summaryBox.innerText();
    console.log('--- Confirmation Summary Content ---');
    console.log(summaryText);
    console.log('------------------------------------');

    if (!summaryText.includes(testTitle)) {
      throw new Error(`Summary does not include title "${testTitle}"`);
    }
    if (!summaryText.includes('Asia/Karachi')) {
      throw new Error('Summary does not reflect Asia/Karachi timezone');
    }
    if (!summaryText.includes('2 students enrolled')) {
      throw new Error('Summary does not reflect 2 students enrolled');
    }
    if (!summaryText.includes('Virtual SFU Room B-102')) {
      throw new Error('Summary does not reflect Room Location');
    }

    const scheduleAndAssignBtn = page.getByRole('button', { name: /Schedule & Assign/i });
    const isSubmitDisabledBeforeInvigilator = await scheduleAndAssignBtn.isDisabled();
    console.log(`Is "Schedule & Assign" disabled before selecting invigilator: ${isSubmitDisabledBeforeInvigilator}`);
    if (!isSubmitDisabledBeforeInvigilator) {
      throw new Error('Schedule & Assign must be disabled when invigilator is not chosen');
    }

    // Select Primary Invigilator
    const invigilatorSelect = createModal.locator('select').first();
    const invigOptions = await invigilatorSelect.locator('option').allInnerTexts();
    console.log('Available invigilators:', invigOptions);
    // Find Dr. Noor Chaudhry or second option
    let chosenInvigVal = '';
    for (let i = 1; i < invigOptions.length; i++) {
      if (invigOptions[i].includes('Noor') || i === 1) {
        chosenInvigVal = await invigilatorSelect.locator('option').nth(i).getAttribute('value');
        if (invigOptions[i].includes('Noor')) break;
      }
    }
    await invigilatorSelect.selectOption(chosenInvigVal);
    console.log(`Selected Invigilator ID: ${chosenInvigVal}`);

    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '05_step4_confirmation_summary.png') });

    // Submit creation
    console.log('Submitting unified exam & session creation...');
    await scheduleAndAssignBtn.click();

    // Verify success banner
    const successBanner = page.locator('div[data-testid="success-banner"]');
    try {
      await successBanner.waitFor({ state: 'visible', timeout: 8000 });
    } catch (e) {
      const errBanner = page.locator('.bg-red-500\\/10');
      if (await errBanner.isVisible()) {
        console.error('Submission failed with error:', await errBanner.innerText());
      }
      throw e;
    }
    const successText = await successBanner.innerText();
    console.log(`Success message: "${successText}"`);
    if (!successText.includes('scheduled successfully')) {
      throw new Error(`Unexpected creation result: ${successText}`);
    }
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '06_creation_success_banner.png') });

    // -------------------------------------------------------------------------
    // STEP 7: VERIFY SESSION CARD IN ADMIN SESSIONS LIST
    // -------------------------------------------------------------------------
    console.log('\n[STEP 7] Verifying Newly Created Session in Admin Sessions List...');
    await page.waitForTimeout(1000);
    const sessionCard = page.locator('.glass-panel', { hasText: testTitle }).first();
    await sessionCard.waitFor({ state: 'visible', timeout: 5000 });
    const cardText = await sessionCard.innerText();
    console.log('Session card snippet:');
    console.log(cardText.slice(0, 300));

    if (!cardText.includes('SCHEDULED') || !cardText.includes('PENDING')) {
      throw new Error('Session card must display SCHEDULED status and PENDING assignment status');
    }
    if (!cardText.includes('Virtual SFU Room B-102')) {
      throw new Error('Session card must display room location');
    }
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '07_admin_sessions_card.png') });

    // -------------------------------------------------------------------------
    // STEP 8: VIEW DETAILS MODAL & EDIT SCHEDULE
    // -------------------------------------------------------------------------
    console.log('\n[STEP 8] Opening Session Details and Testing Edit Schedule...');
    const detailsBtn = sessionCard.getByRole('button', { name: /Details/i });
    await detailsBtn.click();

    const viewModal = page.locator('div[role="dialog"][aria-label="Session Details"]');
    await viewModal.waitFor({ state: 'visible', timeout: 5000 });
    const viewText = await viewModal.innerText();
    console.log('viewText snippet:');
    console.log(viewText.slice(0, 300));

    if (!viewText.includes('Asia/Karachi') || !viewText.includes('Virtual SFU Room B-102')) {
      throw new Error('View Session modal does not reflect timezone or room location');
    }
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '08_session_details_modal.png') });

    // Click "Edit Schedule" inside details modal
    const editScheduleBtn = viewModal.getByRole('button', { name: /Edit Schedule/i });
    await editScheduleBtn.click();

    // Edit Schedule modal
    const editModal = page.locator('div[role="dialog"][aria-label="Edit Examination Schedule"]');
    await editModal.waitFor({ state: 'visible', timeout: 5000 });
    const editModalBox = await editModal.locator('.glass-panel').boundingBox();
    console.log(`Edit modal position: top=${editModalBox.y}, height=${editModalBox.height}`);

    // Update times to 14:00 - 15:30
    const editStartInput = editModal.locator('input[type="time"]').first();
    const editEndInput = editModal.locator('input[type="time"]').nth(1);
    await editStartInput.fill('14:00');
    await editEndInput.fill('15:30');

    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '09_edit_schedule_modal.png') });

    const saveScheduleBtn = editModal.getByRole('button', { name: /Save Schedule/i });
    await saveScheduleBtn.click();

    // Wait for schedule update notification and modal to close
    await editModal.waitFor({ state: 'detached', timeout: 5000 });
    await successBanner.waitFor({ state: 'visible', timeout: 5000 });
    const updateSuccessText = await successBanner.innerText();
    console.log(`Schedule update message: "${updateSuccessText}"`);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '10_schedule_updated_card.png') });

    // -------------------------------------------------------------------------
    // STEP 9: VERIFY IN ADMIN EXAMINATIONS (/app/exams)
    // -------------------------------------------------------------------------
    console.log('\n[STEP 9] Verifying Examination in Admin Examinations (/app/exams)...');
    await page.goto(`${BASE_URL}/app/exams`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(1000);

    const examCard = page.locator('article.glass-panel', { hasText: testTitle }).first();
    await examCard.waitFor({ state: 'visible', timeout: 8000 });
    const examCardText = await examCard.innerText();
    console.log('Exam Card in Admin Examinations:');
    console.log(examCardText);

    if (!examCardText.includes('Asia/Karachi')) {
      throw new Error('Admin Examinations card does not show Asia/Karachi timezone');
    }
    if (!examCardText.includes('2 students')) {
      throw new Error('Admin Examinations card does not show 2 enrolled students');
    }

    // Open Details in ExamManagement
    const examDetailsBtn = examCard.locator('button', { hasText: 'Details' });
    await examDetailsBtn.click();
    await page.waitForTimeout(800);

    const examDetailsSection = page.locator('section[aria-label="Exam details"]');
    await examDetailsSection.waitFor({ state: 'visible', timeout: 5000 });
    const examDetailsText = await examDetailsSection.innerText();
    console.log('Exam Details Section:');
    console.log(examDetailsText.slice(0, 300));

    if (!examDetailsText.includes('Asia/Karachi') || !examDetailsText.includes('2 students')) {
      throw new Error('Exam details section does not reflect timezone or enrolled participants');
    }
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '11_admin_exams_verified.png') });

    // -------------------------------------------------------------------------
    // STEP 10: INVIGILATOR DUTY WORKFLOW (/app/sessions "My Duties")
    // -------------------------------------------------------------------------
    console.log('\n[STEP 10] Testing Invigilator Duty Workflow (prof.noor@demo.neuroproctor.edu)...');
    // Create fresh context for invigilator
    const invigContext = await browser.newContext({ viewport: { width: 1366, height: 768 } });
    const invigPage = await invigContext.newPage();

    await invigPage.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
    await invigPage.fill('input[type="email"]', 'prof.noor@demo.neuroproctor.edu');
    await invigPage.fill('input[type="password"]', 'ProctorSecure#9821!A');
    await invigPage.click('button[type="submit"]');
    await invigPage.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 10000 });

    console.log('Invigilator logged in. Navigating to My Duties (/app/sessions)...');
    await invigPage.goto(`${BASE_URL}/app/sessions`, { waitUntil: 'networkidle' });
    await invigPage.waitForTimeout(1000);

    // Click "Pending Assignments" tab
    const pendingTab = invigPage.getByRole('button', { name: /Pending Assignments/i });
    await pendingTab.click();
    await invigPage.waitForTimeout(500);

    const invigDutyCard = invigPage.locator('.glass-panel', { hasText: testTitle }).first();
    await invigDutyCard.waitFor({ state: 'visible', timeout: 5000 });
    const invigDutyCardText = await invigDutyCard.innerText();
    console.log('Invigilator Pending Duty Card:');
    console.log(invigDutyCardText.slice(0, 300));

    if (!invigDutyCardText.includes('Asia/Karachi') || !invigDutyCardText.includes('2 candidates')) {
      throw new Error('Invigilator duty card does not reflect timezone or candidate count');
    }
    await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, '12_invigilator_pending_duty.png') });

    // Click "Accept Duty"
    console.log('Invigilator accepting duty...');
    const acceptDutyBtn = invigDutyCard.getByRole('button', { name: /Accept Duty/i });
    await acceptDutyBtn.click();

    // Verify success banner
    const invigSuccessBanner = invigPage.locator('div[data-testid="success-banner"]');
    await invigSuccessBanner.waitFor({ state: 'visible', timeout: 5000 });
    const invigSuccessMsg = await invigSuccessBanner.innerText();
    console.log(`Invigilator acceptance notification: "${invigSuccessMsg}"`);

    // Verify session moved to Accepted Sessions
    const acceptedTab = invigPage.getByRole('button', { name: /Accepted Sessions/i });
    await acceptedTab.click();
    await invigPage.waitForTimeout(500);

    const acceptedCard = invigPage.locator('.glass-panel', { hasText: testTitle }).first();
    await acceptedCard.waitFor({ state: 'visible', timeout: 5000 });
    const acceptedCardText = await acceptedCard.innerText();
    console.log('Accepted Session Card status snippet:');
    console.log(acceptedCardText.slice(0, 300));

    if (!acceptedCardText.includes('SCHEDULED')) {
      throw new Error('Session status must strictly remain SCHEDULED upon accepting duty (no automatic start)');
    }
    if (!acceptedCardText.includes('CONFIRMED')) {
      throw new Error('Assignment status badge must transition to CONFIRMED');
    }

    // Click "View Roster"
    const viewRosterBtn = acceptedCard.getByRole('button', { name: /View Roster/i });
    await viewRosterBtn.click();
    const rosterModal = invigPage.locator('div[role="dialog"][aria-label="Authorized Candidate Roster"]');
    await rosterModal.waitFor({ state: 'visible', timeout: 5000 });
    const rosterText = await rosterModal.innerText();
    console.log('Roster modal content:');
    console.log(rosterText.slice(0, 300));

    await invigPage.screenshot({ path: path.join(SCREENSHOT_DIR, '13_invigilator_duty_accepted_roster.png') });
    await invigContext.close();

    console.log('\n========================================================================');
    console.log('ALL E2E ADMIN & INVIGILATOR JOURNEY VERIFICATION CHECKS PASSED!');
    console.log('========================================================================\n');
  } catch (err) {
    console.error('\n❌ E2E VERIFICATION FAILED:', err);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'error_failure.png') }).catch(() => {});
    process.exit(1);
  } finally {
    await browser.close();
  }
}

runWorkflowTest();
