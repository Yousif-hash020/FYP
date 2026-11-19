import { expect, test, type Page } from "@playwright/test";

const principalId = "0edc6df8-e3a2-4199-a764-11ab377d4336";
const institutionId = "6f8ad727-581b-44d1-8744-cd8fc15700a5";
const examId = "b6b79690-0d97-4165-b039-6ee92210a6a2";
const alertId = "7594b2b4-390e-4564-9843-b3497756f23d";

async function authenticateInvigilator(page: Page): Promise<void> {
  await page.route("**/api/v1/auth/session", (route) => route.fulfill({ json: {
    user: {
      subject: "synthetic-invigilator",
      display_name: "Synthetic Invigilator",
      email: null,
      authenticated_at: Math.floor(Date.now() / 1000),
    },
    expires_at: Math.floor(Date.now() / 1000) + 3600,
  } }));
  await page.route("**/api/v1/authorization/context", (route) => route.fulfill({ json: {
    schema_version: "1.0",
    principal: { id: principalId, institution_id: institutionId, status: "active" },
    assignments: [{
      id: "synthetic-invigilator-assignment",
      principal_id: principalId,
      institution_id: institutionId,
      role: "invigilator",
      scope_type: "exam",
      scope_id: examId,
    }],
  } }));
  await page.route("**/api/v1/exams**", (route) => route.fulfill({ json: {
    items: [{
      id: examId,
      institution_id: institutionId,
      title: "Biology final",
      course: "BIO 201",
      start_at: "2026-11-12T10:00:00Z",
      end_at: "2026-11-12T12:00:00Z",
      status: "published",
      revision: 1,
      policy_version: 1,
      policy: null,
    }],
    offset: 0,
    limit: 20,
  } }));
  await page.route(`**/api/v1/alerts/exams/${examId}/stream`, (route) =>
    route.fulfill({ status: 200, contentType: "text/event-stream", body: "" }),
  );
  await page.route(`**/api/v1/alerts/exams/${examId}*`, (route) => route.fulfill({ json: [{
    id: alertId,
    institution_id: institutionId,
    exam_id: examId,
    attempt_id: "d9f956bd-cfb7-4796-a18b-c780a0ea4860",
    student_id: "d2fd207e-a0c6-42c6-a825-54631760b18f",
    severity: "HIGH",
    alert_type: "CONTINUITY_GAP",
    title: "Connection lost",
    message: "The attempt disconnected.",
    status: "UNACKNOWLEDGED",
    requires_action: true,
    created_at: "2026-11-11T08:30:00Z",
  }] }));
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "synthetic-csrf" } }));
  await page.route(`**/api/v1/alerts/${alertId}/acknowledge`, async (route) => {
    expect(route.request().method()).toBe("POST");
    expect(route.request().headers()["x-csrf-token"]).toBe("synthetic-csrf");
    expect(route.request().postDataJSON()).toEqual({ dismiss: false });
    await route.fulfill({ json: {
      id: alertId,
      institution_id: institutionId,
      exam_id: examId,
      attempt_id: "d9f956bd-cfb7-4796-a18b-c780a0ea4860",
      student_id: "d2fd207e-a0c6-42c6-a825-54631760b18f",
      severity: "HIGH",
      alert_type: "CONTINUITY_GAP",
      title: "Connection lost",
      message: "The attempt disconnected.",
      status: "ACKNOWLEDGED",
      requires_action: true,
      created_at: "2026-11-11T08:30:00Z",
    } });
  });
}

test("invigilator reviews and acknowledges an assigned exam alert through the cookie API", async ({ page }) => {
  await authenticateInvigilator(page);
  await page.goto("/app/dashboard");
  await expect(page.getByRole("link", { name: "Alerts" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin Panel" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Reports" })).toHaveCount(0);
  await page.getByRole("link", { name: "Alerts" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Exam alerts" })).toBeVisible();

  const examSelect = page.getByRole("combobox", { name: "Assigned exam" });
  await expect(examSelect).toBeEnabled();
  await examSelect.selectOption(examId);
  await expect(page.getByText("The attempt disconnected.")).toBeVisible();
  await expect(page.getByText(/not findings of misconduct/i)).toBeVisible();
  await page.getByRole("button", { name: "Acknowledge" }).click();
  await expect(page.getByText("Acknowledged", { exact: true })).toBeVisible();
  expect(await page.evaluate(() => localStorage.length)).toBe(0);

  for (const width of [390, 768, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  }
});
