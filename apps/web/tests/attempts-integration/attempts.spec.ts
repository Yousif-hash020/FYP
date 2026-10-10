import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import path from "node:path";

async function session(context: BrowserContext, value: string | undefined) {
  if (!value) throw new Error("Trusted synthetic server session is required");
  await context.addCookies([
    {
      name: "np_session",
      value,
      url: "http://127.0.0.1:4175",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
}
async function state(page: Page, value: string) {
  await expect(
    page
      .getByRole("region", { name: "Attempt detail" })
      .getByRole("heading", { level: 2 }),
  ).toContainText(`— ${value}`);
  await expect(
    page.getByRole("button", { name: "Refresh attempts", exact: true }),
  ).toBeEnabled();
}

test("student current-policy check-in, same-attempt recovery and no media capture", async ({
  page,
  context,
}, info) => {
  const mobile = info.project.name.includes("mobile");
  await session(
    context,
    mobile
      ? process.env.NP_ATTEMPTS_MOBILE_STUDENT_SESSION
      : process.env.NP_ATTEMPTS_STUDENT_SESSION,
  );
  let captureRequests = 0;
  await context.exposeFunction("unexpectedCapture", () => {
    captureRequests += 1;
  });
  await context.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      await (
        window as unknown as { unexpectedCapture(): Promise<void> }
      ).unexpectedCapture();
      throw new Error("Capture prohibited in Sprint 06");
    };
    navigator.mediaDevices.getDisplayMedia = async () => {
      await (
        window as unknown as { unexpectedCapture(): Promise<void> }
      ).unexpectedCapture();
      throw new Error("Capture prohibited in Sprint 06");
    };
  });
  await page.goto("/app/attempts");
  await expect(
    page.getByRole("heading", { name: "Attempt & check-in" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Join / resume", exact: true })
    .click();
  await state(page, "CREATED");
  await page.getByLabel("Disclosed check-in path").selectOption("supervised");
  await page
    .getByRole("button", { name: "Begin check-in", exact: true })
    .click();
  await state(page, "CHECK_IN");
  await expect(
    page.getByRole("button", { name: "Mark workflow ready", exact: true }),
  ).toBeDisabled();
  await page.getByRole("checkbox").check();
  await page
    .getByRole("button", { name: "Acknowledge policy", exact: true })
    .click();
  const staffContext = await context.browser()!.newContext();
  try {
    await session(staffContext, process.env.NP_ATTEMPTS_INVIGILATOR_SESSION);
    const staffPage = await staffContext.newPage();
    await staffPage.goto("http://127.0.0.1:4175/app/attempts");
    await staffPage
      .getByLabel("Assigned exam oversight")
      .selectOption(process.env.NP_ATTEMPTS_EXAM_ID!);
    await staffPage
      .getByRole("button")
      .filter({ hasText: /Synthetic Browser Attempt Exam · CHECK_IN/ })
      .click();
    await staffPage
      .getByRole("button", {
        name: "Approve supervised alternative",
        exact: true,
      })
      .click();
    await expect(
      staffPage.getByRole("region", { name: "Attempt detail" }),
    ).toContainText("supervised approval: approved");
  } finally {
    await staffContext.close();
  }
  await page
    .getByRole("button", { name: "Refresh attempts", exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Attempt detail" }),
  ).toContainText("supervised approval: approved");
  await expect(
    page.getByRole("button", { name: "Mark workflow ready", exact: true }),
  ).toBeEnabled();
  await page
    .getByRole("button", { name: "Mark workflow ready", exact: true })
    .click();
  await state(page, "READY");
  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  await state(page, "ACTIVE");
  const initial = await page
    .getByRole("region", { name: "Attempt detail" })
    .innerText();
  const id = initial.match(/Attempt ID: ([0-9a-f-]{36})/)?.[1];
  expect(id).toBeTruthy();
  await page
    .getByRole("button", { name: "Report disconnection", exact: true })
    .click();
  await state(page, "DISCONNECTED");
  await page
    .getByRole("button", { name: "Rejoin same attempt", exact: true })
    .click();
  await state(page, "ACTIVE");
  await expect(
    page.getByRole("region", { name: "Attempt detail" }),
  ).toContainText(`Attempt ID: ${id}`);
  await expect(page.getByRole("note")).toContainText("NOT_ANALYZED");
  await expect.poll(() => captureRequests).toBe(0);
  await page.evaluate(() => document.fonts.ready);
  await page
    .locator("main")
    .evaluate((element) => element.parentElement!.scrollTo(0, 0));
  expect(
    await page
      .locator("main")
      .evaluate((element) => element.scrollWidth <= element.clientWidth),
  ).toBe(true);
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
  await page.screenshot({
    animations: "disabled",
    path: path.resolve(
      `../../docs/visual-current/sprint-06-attempts-${mobile ? "mobile" : "desktop"}.png`,
    ),
  });
  await page
    .getByRole("button", { name: "Submit attempt", exact: true })
    .click();
  await state(page, "SUBMITTED");
  await expect(
    page.getByRole("button", { name: "Start attempt", exact: true }),
  ).toHaveCount(0);
});

test("assigned invigilator gets scoped attempt oversight but cannot act as student", async ({
  page,
  context,
}) => {
  await session(context, process.env.NP_ATTEMPTS_INVIGILATOR_SESSION);
  await page.goto("/app/attempts");
  await page
    .getByLabel("Assigned exam oversight")
    .selectOption(process.env.NP_ATTEMPTS_EXAM_ID!);
  const records = page
    .getByRole("button")
    .filter({ hasText: /Synthetic Browser Attempt Exam · SUBMITTED/ });
  await expect(records.first()).toBeVisible();
  await records.first().click();
  await state(page, "SUBMITTED");
  await expect(
    page.getByRole("button", { name: "Start attempt", exact: true }),
  ).toHaveCount(0);
  const id = (
    await page.getByRole("region", { name: "Attempt detail" }).innerText()
  ).match(/Attempt ID: ([0-9a-f-]{36})/)?.[1];
  const csrf = await context.request.get("/api/v1/auth/csrf");
  const blocked = await context.request.post(
    `/api/v1/attempts/${id}/student-actions/start`,
    {
      headers: {
        Origin: "http://127.0.0.1:4175",
        "X-CSRF-Token": (await csrf.json()).csrf_token,
      },
      data: {
        command_id: crypto.randomUUID(),
        expected_revision: 1,
        device_id: crypto.randomUUID(),
        lease_generation: 1,
      },
    },
  );
  expect(blocked.status()).toBe(403);
});

test("reviewer cannot access attempt workflow or raw participation API", async ({
  page,
  context,
}) => {
  await session(context, process.env.NP_ATTEMPTS_REVIEWER_SESSION);
  await page.goto("/app/attempts");
  await expect(page).toHaveURL(/\/app\/access/);
  expect((await context.request.get("/api/v1/attempts")).status()).toBe(403);
  expect(
    (await context.request.get("/api/v1/attempts/eligible-exams")).status(),
  ).toBe(403);
});
