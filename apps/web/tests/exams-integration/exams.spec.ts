import { expect, test, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";

async function login(page: Page, kind: "ADMIN" | "INVIGILATOR" | "STUDENT") {
  const session = process.env[`NP_EXAMS_${kind}_SESSION`];
  if (!session)
    throw new Error("Trusted synthetic fixture required; never skip");
  await page.context().addCookies([
    {
      name: "np_session",
      value: session,
      domain: "127.0.0.1",
      path: "/",
      httpOnly: true,
      secure: false,
      sameSite: "Lax",
    },
  ]);
}

test("actual API exam create, schedule edit, enrollment, policy history and publication", async ({
  page,
}, info) => {
  await login(page, "ADMIN");
  const externalFontRequests: string[] = [];
  page.on("request", (request) => {
    const host = new URL(request.url()).hostname;
    if (host === "fonts.googleapis.com" || host === "fonts.gstatic.com")
      externalFontRequests.push(host);
  });
  await page.goto("/app/sessions");
  await expect(
    page.getByRole("heading", { name: "Exam & Policy Management" }),
  ).toBeVisible();
  const title = `Synthetic Browser Exam ${randomUUID().slice(0, 8)}`;
  await page.getByRole("button", { name: "New exam", exact: true }).click();
  await page.getByLabel("Exam title", { exact: true }).fill(title);
  await page.getByLabel("Course", { exact: true }).fill("SYN101");
  await page
    .getByRole("button", { name: "Save schedule", exact: true })
    .click();
  const detail = page.getByRole("region", { name: "Exam details" });
  await expect(
    detail.getByRole("heading", { name: `${title} — draft` }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Edit schedule", exact: true })
    .click();
  await page.getByLabel("Course", { exact: true }).fill("SYN102");
  await page
    .getByRole("button", { name: "Save schedule", exact: true })
    .click();
  await expect(
    page.getByText("SYN102 · draft · policy v1", { exact: true }),
  ).toBeVisible();
  const studentId = process.env.NP_EXAMS_STUDENT_ID;
  const staffId = process.env.NP_EXAMS_INVIGILATOR_ID;
  if (!studentId || !staffId)
    throw new Error("Synthetic participant IDs required");
  await page.getByLabel("Student internal ID", { exact: true }).fill(studentId);
  await page
    .getByRole("button", { name: "Enroll student", exact: true })
    .click();
  await expect(
    detail.getByRole("button", {
      name: `Remove student ${studentId}`,
      exact: true,
    }),
  ).toBeVisible();
  await page.getByLabel("Staff internal ID", { exact: true }).fill(staffId);
  await page
    .getByRole("button", { name: "Assign invigilator", exact: true })
    .click();
  await expect(
    detail.getByRole("button", {
      name: `Remove invigilator ${staffId}`,
      exact: true,
    }),
  ).toBeVisible();
  await detail
    .getByLabel("Coverage notice")
    .fill("Synthetic changed notice; no AI analysis performed.");
  await page
    .getByRole("button", { name: "Save new policy version", exact: true })
    .click();
  await expect(detail.getByText(/Policy v2 ·/)).toBeVisible();
  await page.getByRole("button", { name: "Publish exam", exact: true }).click();
  await expect(
    detail.getByRole("heading", { name: `${title} — published` }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Enroll student", exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Refresh exams", exact: true }),
  ).toBeEnabled();
  await page.locator("main").evaluate((element) => {
    if (element.parentElement) element.parentElement.scrollTop = 0;
  });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: `../../docs/visual-current/sprint-05-${info.project.name}.png`,
    fullPage: true,
  });
  expect(externalFontRequests).toEqual([]);
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Close exam", exact: true }).click();
  await expect(
    detail.getByRole("heading", { name: `${title} — closed` }),
  ).toBeVisible();
});

test("assigned invigilator has read-only actual API view and foreign exam denial", async ({
  page,
}) => {
  await login(page, "INVIGILATOR");
  await page.goto("/app/sessions");
  await page
    .getByRole("button", { name: "Open Synthetic Assigned Exam", exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Exam details" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "New exam", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Publish exam", exact: true }),
  ).toHaveCount(0);
  const foreign = process.env.NP_EXAMS_FOREIGN_ID;
  if (!foreign) throw new Error("Foreign synthetic exam fixture required");
  expect((await page.request.get(`/api/v1/exams/${foreign}`)).status()).toBe(
    403,
  );
});

test("student denied exam administration UI and raw API publication", async ({
  page,
}) => {
  await login(page, "STUDENT");
  await page.goto("/app/sessions");
  await expect(page).toHaveURL(/\/app\/access$/);
  expect((await page.request.get("/api/v1/exams")).status()).toBe(403);
  const csrf = await page.request.get("/api/v1/auth/csrf");
  const token = (await csrf.json()).csrf_token;
  const eid = process.env.NP_EXAMS_ASSIGNED_ID;
  if (!eid) throw new Error("Synthetic exam fixture required");
  expect(
    (
      await page.request.post(`/api/v1/exams/${eid}/publish`, {
        data: { expected_revision: 1 },
        headers: { Origin: "http://127.0.0.1:4175", "X-CSRF-Token": token },
      })
    ).status(),
  ).toBe(403);
});
