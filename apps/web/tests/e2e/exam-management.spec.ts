import { expect, test, type Page } from "@playwright/test";

const principalId = "045e0d01-cc2a-4894-9b2b-92a0051f21f0";
const institutionId = "e8f28fb0-12cf-4fde-9609-50e313b131d8";
const examId = "efdbd80f-09bf-46c7-9af2-7a3aa497dad9";

async function authenticateAdmin(page: Page): Promise<void> {
  await page.route("**/api/v1/auth/session", (route) => route.fulfill({ json: {
    user: { subject: "synthetic-admin", display_name: "Synthetic Admin", email: null, authenticated_at: Math.floor(Date.now() / 1000) },
    expires_at: Math.floor(Date.now() / 1000) + 3600,
  } }));
  await page.route("**/api/v1/authorization/context", (route) => route.fulfill({ json: {
    schema_version: "1.0",
    principal: { id: principalId, institution_id: institutionId, status: "active" },
    assignments: [{ id: "synthetic-admin-assignment", principal_id: principalId, institution_id: institutionId, role: "university_admin", scope_type: "institution", scope_id: institutionId }],
  } }));
}

test("administrator cannot submit an incomplete exam and can create a synthetic draft", async ({ page }) => {
  await authenticateAdmin(page);
  const exam = {
    id: examId,
    institution_id: institutionId,
    title: "Biology final",
    course: "BIO 201",
    start_at: "2030-01-01T10:00:00Z",
    end_at: "2030-01-01T12:00:00Z",
    status: "draft",
    revision: 1,
    policy_version: 1,
    policy: {
      schema_version: "1.0",
      camera_required: true,
      screen_required: false,
      live_requests_allowed: false,
      recording_allowed: false,
      recording_notice: null,
      recording_retention_days: 7,
      supervised_alternative: true,
      allowed_tools: [],
      coverage_notice: "Models are not configured; no exam analysis is enabled.",
    },
  };
  let created = false;
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "synthetic-csrf" } }));
  await page.route("**/api/v1/exams**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (request.method() === "POST" && path === "/api/v1/exams") {
      const payload = request.postDataJSON();
      expect(request.headers()["x-csrf-token"]).toBe("synthetic-csrf");
      expect(payload).toMatchObject({ title: "Biology final", course: "BIO 201" });
      expect(new Date(payload.start_at).toISOString()).toBe(payload.start_at);
      expect(new Date(payload.end_at).getTime()).toBeGreaterThan(new Date(payload.start_at).getTime());
      expect(payload.policy.coverage_notice).toContain("Models are not configured");
      created = true;
      await route.fulfill({ status: 201, json: exam });
      return;
    }
    if (path.endsWith("/policies")) {
      await route.fulfill({ json: { items: [{ version: 1, created_at: "2029-12-01T00:00:00Z", policy: exam.policy }], offset: 0, limit: 20 } });
      return;
    }
    if (path.endsWith("/enrollments") || path.endsWith("/invigilators")) {
      await route.fulfill({ json: { principal_ids: [], offset: 0, limit: 20 } });
      return;
    }
    if (path === `/api/v1/exams/${examId}`) {
      await route.fulfill({ json: exam });
      return;
    }
    await route.fulfill({ json: { items: created ? [exam] : [], offset: 0, limit: 20 } });
  });

  await page.goto("/app/sessions");
  await expect(page.getByRole("heading", { name: "Exam & Policy Management" })).toBeVisible();
  await page.getByRole("button", { name: "New exam" }).click();
  await page.getByRole("button", { name: "Save schedule" }).click();
  expect(await page.getByLabel("Exam title").evaluate((element) => (element as HTMLInputElement).validity.valueMissing)).toBe(true);
  expect(created).toBe(false);

  await page.getByLabel("Exam title").fill("Biology final");
  await page.getByLabel("Course").fill("BIO 201");
  await page.getByLabel("Start (local time)").fill("2030-01-01T10:00");
  await page.getByLabel("End (local time)").fill("2030-01-01T12:00");
  await page.getByRole("button", { name: "Save schedule" }).click();
  await expect(page.getByRole("heading", { name: "Biology final", exact: true })).toBeVisible();
  await expect(page.getByText(/Models are not configured/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Publish exam" })).toBeEnabled();
  expect(created).toBe(true);
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
});
